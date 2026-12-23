def volatility_ok(row,lo=0.3,hi=0.8): return lo <= row.get("body_atr",0) <= hi or row.get("body_ratio",0)<0.1
