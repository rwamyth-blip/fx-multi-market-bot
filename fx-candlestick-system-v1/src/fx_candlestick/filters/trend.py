from ..scoring.confluence import ema
def trend_ok(rows,idx,direction,period=20):
    closes=[float(r["close"]) for r in rows]; e=ema(closes,period)
    return closes[idx]>e[idx] if direction>0 else closes[idx]<e[idx] if direction<0 else True
