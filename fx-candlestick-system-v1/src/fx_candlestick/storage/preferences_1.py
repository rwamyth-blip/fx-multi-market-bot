import json,os
def load(p="data/preferences.json"): return json.load(open(p)) if os.path.exists(p) else {"min_signals":30,"commission":0.0002}
