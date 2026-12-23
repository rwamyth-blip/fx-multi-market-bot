import json,os
def load(p="data/watchlist.json"): return json.load(open(p)) if os.path.exists(p) else ["EURUSD","AAPL","BTC-USD"]
