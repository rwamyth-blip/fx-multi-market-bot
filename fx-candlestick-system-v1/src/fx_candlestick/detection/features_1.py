def add_candle_features(rows,point=0.0001,atr_period=14):
    out=[]; trs=[]
    for i,r in enumerate(rows):
        o,h,l,c=float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"])
        body=abs(c-o); rng=max(h-l,1e-12)
        tr=h-l if i==0 else max(h-l,abs(h-float(rows[i-1]["close"])),abs(l-float(rows[i-1]["close"])))
        trs.append(tr); atr=sum(trs[-atr_period:])/len(trs[-atr_period:])
        out.append({**r,"body":body,"range":rng,"body_ratio":body/rng,"upper_shadow":h-max(o,c),"lower_shadow":min(o,c)-l,"usr":(h-max(o,c))/rng,"lsr":(min(o,c)-l)/rng,"atr":atr,"body_atr":body/atr if atr else 0,"bullish":c>o,"point":point})
    return out
_add_candle_features=add_candle_features
