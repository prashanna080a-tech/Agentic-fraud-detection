import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
import time
import json
import random
from datetime import datetime, timedelta
sys.path.append("E:\\fraud-detection")

from flask import Flask, request, jsonify, render_template_string
from orchestrator import orchestrate
from transaction_generator import (
    sita_fraud_scenario,
    sita_normal_scenario,
    borderline_scenario,
    you_pokhara_to_gorkha,
)

app = Flask(__name__)

# ── In-memory store ───────────────────────────────────────────────────────────
transactions  = []
agent_metrics = {"velocity": [], "geo": [], "behavior": [], "graph": [], "lstm": []}
hourly_stats  = {str(h): {"block": 0, "otp": 0, "pass": 0} for h in range(24)}
start_time    = datetime.now()

DASHBOARD = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FraudShield — Active Monitoring</title>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Syne:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
  :root {
    --bg:        #080B10;
    --bg2:       #0D1117;
    --bg3:       #111820;
    --border:    #1C2A3A;
    --border2:   #243040;
    --accent:    #00E5FF;
    --accent2:   #0088FF;
    --danger:    #FF3B5C;
    --warn:      #FFB800;
    --success:   #00E676;
    --text:      #E8F4FF;
    --text2:     #7A99B8;
    --text3:     #3D5A73;
    --mono:      'JetBrains Mono', monospace;
    --sans:      'Syne', sans-serif;
    --glow:      0 0 20px rgba(0,229,255,0.15);
    --glow-r:    0 0 20px rgba(255,59,92,0.2);
    --glow-g:    0 0 20px rgba(0,230,118,0.2);
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: var(--sans); min-height: 100vh; overflow-x: hidden; }

  /* Animated grid background */
  body::before {
    content: '';
    position: fixed; top: 0; left: 0; right: 0; bottom: 0;
    background-image:
      linear-gradient(rgba(0,229,255,0.03) 1px, transparent 1px),
      linear-gradient(90deg, rgba(0,229,255,0.03) 1px, transparent 1px);
    background-size: 40px 40px;
    pointer-events: none; z-index: 0;
  }

  .layout { display: grid; grid-template-columns: 220px 1fr; min-height: 100vh; position: relative; z-index: 1; }

  /* Sidebar */
  .sidebar { background: var(--bg2); border-right: 1px solid var(--border); padding: 0; display: flex; flex-direction: column; }
  .logo { padding: 24px 20px; border-bottom: 1px solid var(--border); }
  .logo-mark { font-family: var(--sans); font-size: 18px; font-weight: 800; color: var(--accent); letter-spacing: -0.5px; }
  .logo-sub { font-family: var(--mono); font-size: 10px; color: var(--text3); margin-top: 2px; }

  .nav { padding: 16px 0; flex: 1; }
  .nav-section { padding: 8px 20px 4px; font-family: var(--mono); font-size: 9px; color: var(--text3); text-transform: uppercase; letter-spacing: .1em; }
  .nav-item { display: flex; align-items: center; gap: 10px; padding: 9px 20px; cursor: pointer; font-size: 13px; color: var(--text2); transition: all .15s; border-left: 2px solid transparent; }
  .nav-item:hover { color: var(--text); background: rgba(0,229,255,0.05); }
  .nav-item.active { color: var(--accent); border-left-color: var(--accent); background: rgba(0,229,255,0.08); }
  .nav-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--text3); }
  .nav-item.active .nav-dot { background: var(--accent); box-shadow: 0 0 8px var(--accent); }

  .system-status { padding: 16px 20px; border-top: 1px solid var(--border); }
  .status-row { display: flex; align-items: center; gap: 8px; font-family: var(--mono); font-size: 11px; color: var(--text2); margin-bottom: 6px; }
  .pulse { width: 8px; height: 8px; border-radius: 50%; background: var(--success); animation: pulse 2s infinite; }
  @keyframes pulse { 0%,100%{opacity:1;box-shadow:0 0 0 0 rgba(0,230,118,.4)} 50%{opacity:.8;box-shadow:0 0 0 6px rgba(0,230,118,0)} }

  /* Main content */
  .main { display: flex; flex-direction: column; overflow: hidden; }

  .topbar { background: var(--bg2); border-bottom: 1px solid var(--border); padding: 0 28px; height: 56px; display: flex; align-items: center; justify-content: space-between; flex-shrink: 0; }
  .topbar-title { font-size: 15px; font-weight: 700; color: var(--text); }
  .topbar-right { display: flex; align-items: center; gap: 16px; }
  .clock { font-family: var(--mono); font-size: 12px; color: var(--accent); }
  .uptime { font-family: var(--mono); font-size: 11px; color: var(--text3); }

  .content { padding: 24px 28px; overflow-y: auto; flex: 1; }

  /* KPI Cards */
  .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }
  .kpi { background: var(--bg2); border: 1px solid var(--border); border-radius: 12px; padding: 20px; position: relative; overflow: hidden; }
  .kpi::after { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px; }
  .kpi.total::after { background: linear-gradient(90deg, var(--accent2), var(--accent)); }
  .kpi.blocked::after { background: linear-gradient(90deg, #8B0000, var(--danger)); }
  .kpi.otp::after { background: linear-gradient(90deg, #664400, var(--warn)); }
  .kpi.passed::after { background: linear-gradient(90deg, #004422, var(--success)); }
  .kpi-label { font-family: var(--mono); font-size: 10px; color: var(--text3); text-transform: uppercase; letter-spacing: .08em; margin-bottom: 8px; }
  .kpi-value { font-size: 32px; font-weight: 800; line-height: 1; }
  .kpi.total .kpi-value { color: var(--accent); }
  .kpi.blocked .kpi-value { color: var(--danger); }
  .kpi.otp .kpi-value { color: var(--warn); }
  .kpi.passed .kpi-value { color: var(--success); }
  .kpi-sub { font-family: var(--mono); font-size: 10px; color: var(--text3); margin-top: 6px; }
  .kpi-trend { position: absolute; top: 20px; right: 20px; font-family: var(--mono); font-size: 11px; }

  /* Charts row */
  .charts-row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; margin-bottom: 24px; }
  .chart-card { background: var(--bg2); border: 1px solid var(--border); border-radius: 12px; padding: 20px; }
  .chart-title { font-family: var(--mono); font-size: 11px; color: var(--text3); text-transform: uppercase; letter-spacing: .08em; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center; }
  .chart-badge { font-size: 10px; padding: 2px 8px; border-radius: 20px; background: rgba(0,229,255,0.1); color: var(--accent); border: 1px solid rgba(0,229,255,0.2); }
  canvas { max-height: 160px; }

  /* Agent scores */
  .agents-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 24px; }
  .agent-card { background: var(--bg2); border: 1px solid var(--border); border-radius: 12px; padding: 20px; }
  .agent-bars { display: flex; flex-direction: column; gap: 10px; margin-top: 12px; }
  .agent-bar-row { display: flex; align-items: center; gap: 10px; }
  .agent-bar-label { font-family: var(--mono); font-size: 11px; color: var(--text2); width: 70px; flex-shrink: 0; }
  .agent-bar-track { flex: 1; height: 6px; background: var(--bg3); border-radius: 3px; overflow: hidden; }
  .agent-bar-fill { height: 100%; border-radius: 3px; transition: width .5s ease; }
  .agent-bar-val { font-family: var(--mono); font-size: 11px; color: var(--text2); width: 35px; text-align: right; flex-shrink: 0; }

  /* Test buttons */
  .test-row { display: flex; gap: 10px; margin-bottom: 24px; flex-wrap: wrap; }
  .btn { padding: 10px 20px; border: none; border-radius: 8px; cursor: pointer; font-family: var(--sans); font-size: 13px; font-weight: 600; transition: all .15s; display: flex; align-items: center; gap: 8px; }
  .btn:hover { transform: translateY(-1px); }
  .btn:active { transform: translateY(0); }
  .btn-fraud  { background: rgba(255,59,92,0.15); color: var(--danger); border: 1px solid rgba(255,59,92,0.3); }
  .btn-normal { background: rgba(0,230,118,0.15); color: var(--success); border: 1px solid rgba(0,230,118,0.3); }
  .btn-border { background: rgba(255,184,0,0.15); color: var(--warn); border: 1px solid rgba(255,184,0,0.3); }
  .btn-travel { background: rgba(0,136,255,0.15); color: var(--accent2); border: 1px solid rgba(0,136,255,0.3); }
  .btn-fraud:hover  { background: rgba(255,59,92,0.25); box-shadow: var(--glow-r); }
  .btn-normal:hover { background: rgba(0,230,118,0.25); box-shadow: var(--glow-g); }
  .btn-border:hover { background: rgba(255,184,0,0.2); }
  .btn-travel:hover { background: rgba(0,136,255,0.25); box-shadow: var(--glow); }

  /* Feed table */
  .feed-card { background: var(--bg2); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
  .feed-header { padding: 16px 20px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; }
  .feed-title { font-family: var(--mono); font-size: 11px; color: var(--text3); text-transform: uppercase; letter-spacing: .08em; }
  .feed-live { display: flex; align-items: center; gap: 6px; font-family: var(--mono); font-size: 10px; color: var(--success); }
  .feed-live-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--success); animation: pulse 1.5s infinite; }
  table { width: 100%; border-collapse: collapse; }
  th { padding: 10px 20px; text-align: left; font-family: var(--mono); font-size: 10px; color: var(--text3); text-transform: uppercase; letter-spacing: .06em; border-bottom: 1px solid var(--border); background: var(--bg3); }
  td { padding: 12px 20px; font-family: var(--mono); font-size: 12px; color: var(--text2); border-bottom: 1px solid rgba(28,42,58,0.5); }
  tr:last-child td { border-bottom: none; }
  tr { transition: background .1s; }
  tr:hover td { background: rgba(0,229,255,0.03); }
  .badge { display: inline-flex; align-items: center; gap: 5px; padding: 3px 10px; border-radius: 20px; font-size: 11px; font-weight: 600; }
  .badge-block { background: rgba(255,59,92,0.15); color: var(--danger); border: 1px solid rgba(255,59,92,0.3); }
  .badge-otp   { background: rgba(255,184,0,0.15); color: var(--warn); border: 1px solid rgba(255,184,0,0.3); }
  .badge-pass  { background: rgba(0,230,118,0.15); color: var(--success); border: 1px solid rgba(0,230,118,0.3); }
  .score-bar { display: flex; align-items: center; gap: 8px; }
  .score-mini { width: 60px; height: 4px; background: var(--bg3); border-radius: 2px; overflow: hidden; }
  .score-mini-fill { height: 100%; border-radius: 2px; }
  .empty-row { text-align: center; padding: 40px; color: var(--text3); font-family: var(--mono); font-size: 12px; }

  /* Loading overlay */
  .loading { position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(8,11,16,0.85); display: none; align-items: center; justify-content: center; z-index: 100; flex-direction: column; gap: 16px; }
  .loading.show { display: flex; }
  .spinner { width: 40px; height: 40px; border: 2px solid var(--border2); border-top-color: var(--accent); border-radius: 50%; animation: spin .8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .loading-text { font-family: var(--mono); font-size: 13px; color: var(--accent); }

  /* Scrollbar */
  ::-webkit-scrollbar { width: 6px; }
  ::-webkit-scrollbar-track { background: var(--bg); }
  ::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 3px; }

  /* Precision metrics */
  .metrics-row { display: grid; grid-template-columns: repeat(3,1fr); gap: 16px; margin-bottom: 24px; }
  .metric-card { background: var(--bg2); border: 1px solid var(--border); border-radius: 12px; padding: 16px 20px; }
  .metric-title { font-family: var(--mono); font-size: 10px; color: var(--text3); text-transform: uppercase; letter-spacing:.08em; margin-bottom:10px; }
  .metric-big { font-size: 26px; font-weight: 800; color: var(--accent); }
  .metric-label { font-family: var(--mono); font-size: 10px; color: var(--text3); margin-top: 4px; }

  .new-row { animation: fadeIn .4s ease; }
  @keyframes fadeIn { from{opacity:0;transform:translateY(-8px)} to{opacity:1;transform:translateY(0)} }
</style>
</head>
<body>

<div class="loading" id="loading">
  <div class="spinner"></div>
  <div class="loading-text" id="loading-text">Processing transaction...</div>
</div>

<div class="layout">
  <!-- Sidebar -->
  <aside class="sidebar">
    <div class="logo">
      <div class="logo-mark">🛡 FraudShield</div>
      <div class="logo-sub">AGENTIC DETECTION v2.0</div>
    </div>
    <nav class="nav">
      <div class="nav-section">Monitoring</div>
      <div class="nav-item active"><div class="nav-dot"></div> Overview</div>
      <div class="nav-item"><div class="nav-dot"></div> Live Feed</div>
      <div class="nav-item"><div class="nav-dot"></div> Alerts</div>
      <div class="nav-section" style="margin-top:12px;">Agents</div>
      <div class="nav-item"><div class="nav-dot"></div> Velocity Agent</div>
      <div class="nav-item"><div class="nav-dot"></div> Geo Agent</div>
      <div class="nav-item"><div class="nav-dot"></div> Behavior Agent</div>
      <div class="nav-item"><div class="nav-dot"></div> Graph Agent</div>
      <div class="nav-item"><div class="nav-dot"></div> LSTM Agent</div>
      <div class="nav-section" style="margin-top:12px;">System</div>
      <div class="nav-item"><div class="nav-dot"></div> Orchestrator</div>
      <div class="nav-item"><div class="nav-dot"></div> Settings</div>
    </nav>
    <div class="system-status">
      <div class="status-row"><div class="pulse"></div> System Online</div>
      <div class="status-row" style="margin-top:4px;">
        <div style="width:8px;height:8px;border-radius:50%;background:var(--success);"></div>
        Redis Connected
      </div>
      <div class="status-row" style="margin-top:4px;">
        <div style="width:8px;height:8px;border-radius:50%;background:var(--success);"></div>
        Neo4j Connected
      </div>
      <div class="status-row" style="margin-top:4px;">
        <div style="width:8px;height:8px;border-radius:50%;background:var(--success);"></div>
        Kafka Streaming
      </div>
    </div>
  </aside>

  <!-- Main -->
  <div class="main">
    <div class="topbar">
      <div class="topbar-title">Active Monitoring Dashboard</div>
      <div class="topbar-right">
        <div class="uptime" id="uptime">Uptime: 0m</div>
        <div class="clock" id="clock">--:--:--</div>
      </div>
    </div>

    <div class="content">

      <!-- KPI Cards -->
      <div class="kpi-grid">
        <div class="kpi total">
          <div class="kpi-label">Transactions Scanned</div>
          <div class="kpi-value" id="kpi-total">0</div>
          <div class="kpi-sub">All time</div>
        </div>
        <div class="kpi blocked">
          <div class="kpi-label">Fraud Blocked</div>
          <div class="kpi-value" id="kpi-blocked">0</div>
          <div class="kpi-sub" id="kpi-blocked-pct">0% of total</div>
          <div class="kpi-trend" style="color:var(--danger);" id="trend-block">—</div>
        </div>
        <div class="kpi otp">
          <div class="kpi-label">OTP Challenged</div>
          <div class="kpi-value" id="kpi-otp">0</div>
          <div class="kpi-sub" id="kpi-otp-pct">0% of total</div>
        </div>
        <div class="kpi passed">
          <div class="kpi-label">Approved</div>
          <div class="kpi-value" id="kpi-passed">0</div>
          <div class="kpi-sub" id="kpi-passed-pct">0% of total</div>
        </div>
      </div>

      <!-- Precision Metrics -->
      <div class="metrics-row">
        <div class="metric-card">
          <div class="metric-title">Avg Latency</div>
          <div class="metric-big" id="avg-latency">—</div>
          <div class="metric-label">milliseconds end-to-end</div>
        </div>
        <div class="metric-card">
          <div class="metric-title">Avg Fraud Score</div>
          <div class="metric-big" id="avg-score">—</div>
          <div class="metric-label">combined agent score</div>
        </div>
        <div class="metric-card">
          <div class="metric-title">Peak Latency</div>
          <div class="metric-big" id="peak-latency">—</div>
          <div class="metric-label">worst case observed</div>
        </div>
      </div>

      <!-- Charts -->
      <div class="charts-row">
        <div class="chart-card">
          <div class="chart-title">Decision Trend <span class="chart-badge">LIVE</span></div>
          <canvas id="decisionChart"></canvas>
        </div>
        <div class="chart-card">
          <div class="chart-title">Score Distribution</div>
          <canvas id="scoreChart"></canvas>
        </div>
        <div class="chart-card">
          <div class="chart-title">Latency (ms)</div>
          <canvas id="latencyChart"></canvas>
        </div>
      </div>

      <!-- Agent scores + test buttons -->
      <div class="agents-row">
        <div class="agent-card">
          <div class="chart-title">Agent Score Averages</div>
          <div class="agent-bars" id="agent-bars">
            <div class="agent-bar-row">
              <div class="agent-bar-label">Velocity</div>
              <div class="agent-bar-track"><div class="agent-bar-fill" id="bar-velocity" style="width:0%;background:#378ADD;"></div></div>
              <div class="agent-bar-val" id="val-velocity">—</div>
            </div>
            <div class="agent-bar-row">
              <div class="agent-bar-label">Geo</div>
              <div class="agent-bar-track"><div class="agent-bar-fill" id="bar-geo" style="width:0%;background:#7F77DD;"></div></div>
              <div class="agent-bar-val" id="val-geo">—</div>
            </div>
            <div class="agent-bar-row">
              <div class="agent-bar-label">Behavior</div>
              <div class="agent-bar-track"><div class="agent-bar-fill" id="bar-behavior" style="width:0%;background:#00E5FF;"></div></div>
              <div class="agent-bar-val" id="val-behavior">—</div>
            </div>
            <div class="agent-bar-row">
              <div class="agent-bar-label">Graph</div>
              <div class="agent-bar-track"><div class="agent-bar-fill" id="bar-graph" style="width:0%;background:#FF3B5C;"></div></div>
              <div class="agent-bar-val" id="val-graph">—</div>
            </div>
            <div class="agent-bar-row">
              <div class="agent-bar-label">LSTM</div>
              <div class="agent-bar-track"><div class="agent-bar-fill" id="bar-lstm" style="width:0%;background:#FFB800;"></div></div>
              <div class="agent-bar-val" id="val-lstm">—</div>
            </div>
          </div>
        </div>

        <div class="agent-card">
          <div class="chart-title">Test Transactions</div>
          <div style="display:flex;flex-direction:column;gap:10px;margin-top:12px;">
            <button class="btn btn-fraud"  onclick="test('fraud')">🔴 Fraud — NRs 85,000 remittance at 2AM</button>
            <button class="btn btn-normal" onclick="test('normal')">🟢 Normal — Grocery POS daytime</button>
            <button class="btn btn-border" onclick="test('borderline')">🟡 Borderline — Evening QR payment</button>
            <button class="btn btn-travel" onclick="test('travel')">🔵 Travel — Pokhara → Gorkha</button>
          </div>
          <div style="margin-top:16px;padding:12px;background:var(--bg3);border-radius:8px;border:1px solid var(--border);">
            <div style="font-family:var(--mono);font-size:10px;color:var(--text3);margin-bottom:6px;">LAST DECISION</div>
            <div id="last-decision" style="font-family:var(--mono);font-size:13px;color:var(--text2);">No transactions yet</div>
          </div>
        </div>
      </div>

      <!-- Live feed -->
      <div class="feed-card">
        <div class="feed-header">
          <div class="feed-title">Fraud Detection Feed</div>
          <div class="feed-live"><div class="feed-live-dot"></div> LIVE</div>
        </div>
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>User</th>
              <th>Amount (NRs)</th>
              <th>Merchant</th>
              <th>Type</th>
              <th>Score</th>
              <th>Decision</th>
              <th>Latency</th>
            </tr>
          </thead>
          <tbody id="feed-body">
            <tr><td colspan="8" class="empty-row">No transactions yet — click a test button above</td></tr>
          </tbody>
        </table>
      </div>

    </div>
  </div>
</div>

<script>
// ── Charts setup ──────────────────────────────────────────────────────────────
const chartDefaults = {
  responsive: true, maintainAspectRatio: false,
  plugins: { legend: { display: false } },
  scales: {
    x: { ticks: { color: '#3D5A73', font: { family: 'JetBrains Mono', size: 10 } }, grid: { color: 'rgba(28,42,58,0.5)' } },
    y: { ticks: { color: '#3D5A73', font: { family: 'JetBrains Mono', size: 10 } }, grid: { color: 'rgba(28,42,58,0.5)' } }
  }
};

const decisionChart = new Chart(document.getElementById('decisionChart'), {
  type: 'bar',
  data: { labels: [], datasets: [
    { label: 'BLOCK', data: [], backgroundColor: 'rgba(255,59,92,0.7)', borderRadius: 4 },
    { label: 'OTP',   data: [], backgroundColor: 'rgba(255,184,0,0.7)', borderRadius: 4 },
    { label: 'PASS',  data: [], backgroundColor: 'rgba(0,230,118,0.7)', borderRadius: 4 },
  ]},
  options: { ...chartDefaults, plugins: { legend: { display: true, labels: { color: '#7A99B8', font: { family: 'JetBrains Mono', size: 10 }, boxWidth: 10 } } } }
});

const scoreChart = new Chart(document.getElementById('scoreChart'), {
  type: 'line',
  data: { labels: [], datasets: [{
    data: [], borderColor: '#00E5FF', backgroundColor: 'rgba(0,229,255,0.05)',
    borderWidth: 2, pointRadius: 3, pointBackgroundColor: '#00E5FF', tension: 0.4, fill: true
  }]},
  options: { ...chartDefaults, scales: { ...chartDefaults.scales, y: { ...chartDefaults.scales.y, min: 0, max: 1 } } }
});

const latencyChart = new Chart(document.getElementById('latencyChart'), {
  type: 'line',
  data: { labels: [], datasets: [{
    data: [], borderColor: '#FFB800', backgroundColor: 'rgba(255,184,0,0.05)',
    borderWidth: 2, pointRadius: 3, pointBackgroundColor: '#FFB800', tension: 0.4, fill: true
  }]},
  options: chartDefaults
});

// ── State ─────────────────────────────────────────────────────────────────────
let allTxns = [], txnIndex = 0;
const decisionCounts = { block: [], otp: [], pass: [] };
const labels = [];

// ── Clock & uptime ────────────────────────────────────────────────────────────
const pageStart = Date.now();
setInterval(() => {
  const now = new Date();
  document.getElementById('clock').textContent =
    now.toLocaleTimeString('en-US', { hour12: false, timeZone: 'Asia/Kathmandu' }) + ' NPT';
  const mins = Math.floor((Date.now() - pageStart) / 60000);
  document.getElementById('uptime').textContent = `Uptime: ${mins}m`;
}, 1000);

// ── Test transaction ──────────────────────────────────────────────────────────
async function test(type) {
  document.getElementById('loading').classList.add('show');
  document.getElementById('loading-text').textContent = `Running ${type} scenario through 5 agents...`;
  try {
    const res  = await fetch('/test/' + type);
    const data = await res.json();
    addTransaction(data, type);
  } catch(e) {
    console.error(e);
  }
  document.getElementById('loading').classList.remove('show');
}

function addTransaction(data, type) {
  allTxns.push(data);
  txnIndex++;

  const total   = allTxns.length;
  const blocked = allTxns.filter(t => t.decision === 'BLOCK').length;
  const otp     = allTxns.filter(t => t.decision === 'OTP').length;
  const passed  = allTxns.filter(t => t.decision === 'PASS').length;

  // KPIs
  document.getElementById('kpi-total').textContent   = total;
  document.getElementById('kpi-blocked').textContent  = blocked;
  document.getElementById('kpi-otp').textContent      = otp;
  document.getElementById('kpi-passed').textContent   = passed;
  document.getElementById('kpi-blocked-pct').textContent = `${Math.round(blocked/total*100)}% of total`;
  document.getElementById('kpi-otp-pct').textContent     = `${Math.round(otp/total*100)}% of total`;
  document.getElementById('kpi-passed-pct').textContent  = `${Math.round(passed/total*100)}% of total`;

  // Metrics
  const latencies = allTxns.map(t => t.latency_ms);
  const scores    = allTxns.map(t => t.combined_score);
  document.getElementById('avg-latency').textContent  = Math.round(latencies.reduce((a,b)=>a+b,0)/latencies.length) + 'ms';
  document.getElementById('peak-latency').textContent = Math.round(Math.max(...latencies)) + 'ms';
  document.getElementById('avg-score').textContent    = (scores.reduce((a,b)=>a+b,0)/scores.length).toFixed(2);

  // Agent bars
  const agents = ['velocity','geo','behavior','graph','lstm'];
  agents.forEach(a => {
    const avg = allTxns.reduce((s,t) => s + (t.agent_scores[a] || 0), 0) / total;
    document.getElementById('bar-' + a).style.width = (avg * 100) + '%';
    document.getElementById('val-' + a).textContent = avg.toFixed(2);
  });

  // Charts
  const label = '#' + txnIndex;
  labels.push(label);
  if (labels.length > 10) labels.shift();

  decisionChart.data.labels = [...labels];
  decisionChart.data.datasets[0].data.push(data.decision === 'BLOCK' ? 1 : 0);
  decisionChart.data.datasets[1].data.push(data.decision === 'OTP'   ? 1 : 0);
  decisionChart.data.datasets[2].data.push(data.decision === 'PASS'  ? 1 : 0);
  if (decisionChart.data.datasets[0].data.length > 10) {
    decisionChart.data.datasets.forEach(d => d.data.shift());
  }
  decisionChart.update();

  scoreChart.data.labels = [...labels];
  scoreChart.data.datasets[0].data.push(data.combined_score);
  if (scoreChart.data.datasets[0].data.length > 10) scoreChart.data.datasets[0].data.shift();
  scoreChart.update();

  latencyChart.data.labels = [...labels];
  latencyChart.data.datasets[0].data.push(data.latency_ms);
  if (latencyChart.data.datasets[0].data.length > 10) latencyChart.data.datasets[0].data.shift();
  latencyChart.update();

  // Last decision
  const decEmoji = data.decision === 'BLOCK' ? '🚫' : data.decision === 'OTP' ? '⚠️' : '✅';
  document.getElementById('last-decision').innerHTML =
    `${decEmoji} <span style="color:${data.decision==='BLOCK'?'#FF3B5C':data.decision==='OTP'?'#FFB800':'#00E676'}">${data.decision}</span> — score ${data.combined_score} — ${data.latency_ms}ms`;

  // Feed table
  const body = document.getElementById('feed-body');
  if (body.querySelector('.empty-row')) body.innerHTML = '';

  const scoreColor = data.combined_score > 0.75 ? '#FF3B5C' : data.combined_score > 0.35 ? '#FFB800' : '#00E676';
  const badgeClass = data.decision === 'BLOCK' ? 'badge-block' : data.decision === 'OTP' ? 'badge-otp' : 'badge-pass';
  const badgeEmoji = data.decision === 'BLOCK' ? '🚫' : data.decision === 'OTP' ? '⚠️' : '✅';

  const row = document.createElement('tr');
  row.className = 'new-row';
  row.innerHTML = `
    <td>${new Date().toLocaleTimeString('en-US',{hour12:false})}</td>
    <td style="color:var(--text);">${data.user_id || '—'}</td>
    <td style="color:var(--text);">${(data.amount||0).toLocaleString()}</td>
    <td>${data.merchant || '—'}</td>
    <td style="text-transform:uppercase;font-size:10px;">${data.txn_type || '—'}</td>
    <td>
      <div class="score-bar">
        <div class="score-mini"><div class="score-mini-fill" style="width:${data.combined_score*100}%;background:${scoreColor};"></div></div>
        <span style="color:${scoreColor};">${data.combined_score}</span>
      </div>
    </td>
    <td><span class="badge ${badgeClass}">${badgeEmoji} ${data.decision}</span></td>
    <td style="color:${data.latency_ms > 500 ? 'var(--warn)' : 'var(--text2)'};">${data.latency_ms}ms</td>
  `;
  body.insertBefore(row, body.firstChild);
  if (body.children.length > 20) body.removeChild(body.lastChild);
}
</script>
</body>
</html>
"""

# ── Routes ────────────────────────────────────────────────────────────────────
@app.route('/')
def dashboard():
    return render_template_string(DASHBOARD)

@app.route('/test/<scenario>')
def test_scenario(scenario):
    scenarios = {
        "fraud":      (sita_fraud_scenario,    "remittance"),
        "normal":     (sita_normal_scenario,   "POS"),
        "borderline": (borderline_scenario,    "QR"),
        "travel":     (you_pokhara_to_gorkha,  "POS"),
    }
    if scenario not in scenarios:
        return jsonify({"error": "Unknown scenario"}), 400

    fn, txn_type = scenarios[scenario]
    txn = fn()
    txn["transaction_type"] = txn_type

    txn["device_location"]  = list(txn["device_location"])
    txn["account_location"] = list(txn["account_location"])
    if txn.get("last_transaction_location"):
        txn["last_transaction_location"] = list(txn["last_transaction_location"])

    result = orchestrate(txn)
    result["user_id"]   = txn.get("user_id")
    result["amount"]    = txn.get("amount")
    result["merchant"]  = txn.get("merchant")
    result["txn_type"]  = txn_type

    transactions.append(result)
    return jsonify(result)

@app.route('/transaction', methods=['POST'])
def process_transaction():
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data"}), 400
    data['device_location']  = tuple(data['device_location'])
    data['account_location'] = tuple(data['account_location'])
    result = orchestrate(data)
    transactions.append(result)
    return jsonify(result)

if __name__ == '__main__':
    print("\n  FraudShield Dashboard starting...")
    print("   Open: http://localhost:5000\n")
    app.run(debug=True, use_reloader=False, port=5000)