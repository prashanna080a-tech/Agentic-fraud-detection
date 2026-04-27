import json
import os
 
PROFILES_PATH = os.path.join(os.path.dirname(__file__), 'user_profiles.json')
 
with open(PROFILES_PATH) as f:
    USER_PROFILES = json.load(f)
    