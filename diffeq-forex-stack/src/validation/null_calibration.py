"""Null calibration: is a signal's Sharpe real or luck?
Null = circularly shift signal directions vs future returns (preserves
autocorrelation / trade frequency, breaks timing alignment).
p = P(null Sharpe >= observed Sharpe). BH-FDR across 32 signals.
Powered by Vihok AI
"""
import numpy as np, pandas as pd
from src.validation.metrics import sharpe, profit_factor

def collect(df, provider, horizon=5, step=1, start=200):
    """Return directions matrix (bars x signals), future returns, names."""
    names=list(provider.engine.signal_weights); dirs=[]; fut=[]
    close=df["close"].values.astype(float)
    for i in range(start, len(df)-horizon, step):
        raw=provider.engine.get_all_signals(df.iloc[:i])
        dirs.append([raw[n][0] for n in names])
        fut.append(close[i+horizon]/close[i]-1)
    return np.array(dirs,float), np.array(fut), names

def bh_fdr(p):
    p=np.asarray(p,float); n=len(p); order=np.argsort(p); q=np.empty(n)
    ranked=p[order]*n/(np.arange(n)+1)
    ranked=np.minimum.accumulate(ranked[::-1])[::-1]
    q[order]=np.clip(ranked,0,1); return q

def calibrate(df, provider, horizon=5, n_perm=500, seed=42, step=1):
    D,fut,names=collect(df,provider,horizon,step)
    rng=np.random.default_rng(seed); rows=[]
    for j,name in enumerate(names):
        d=D[:,j]; mask=d!=0; rets=d[mask]*fut[mask]
        obs=sharpe(rets)
        null=[]
        for _ in range(n_perm):
            shift=rng.integers(20,len(d)-20) if len(d)>60 else rng.integers(1,len(d))
            ds=np.roll(d,shift); m=ds!=0
            null.append(sharpe(ds[m]*fut[m]))
        null=np.array(null)
        p=float((np.sum(null>=obs)+1)/(n_perm+1))
        rows.append({"name":name,"n_trades":int(mask.sum()),
            "winrate":float(np.mean(rets>0)) if len(rets) else 0,
            "sharpe":obs,"profit_factor":profit_factor(rets),
            "null_sharpe_mean":float(null.mean()),"null_sharpe_95":float(np.percentile(null,95)),
            "p_value":p})
    out=pd.DataFrame(rows); out["q_value_fdr"]=bh_fdr(out["p_value"].values)
    out["pass_p05"]=out["p_value"]<0.05; out["pass_fdr10"]=out["q_value_fdr"]<0.10
    return out.sort_values("p_value").reset_index(drop=True)

def threshold_sweep(df, provider, thresholds=(0.05,0.1,0.15,0.2,0.25,0.3,0.4,0.5), horizon=5):
    """Sweep scorer buy/sell threshold on equal-weight score, next-horizon return."""
    D,fut,names=collect(df,provider,horizon)
    score=D.mean(axis=1); rows=[]
    for t in thresholds:
        pos=np.where(score>t,1,np.where(score<-t,-1,0)); m=pos!=0; rets=pos[m]*fut[m]
        rows.append({"threshold":t,"n_trades":int(m.sum()),
            "winrate":float(np.mean(rets>0)) if len(rets) else 0,
            "sharpe":sharpe(rets),"profit_factor":profit_factor(rets),
            "expectancy_bps":float(np.mean(rets)*1e4) if len(rets) else 0})
    return pd.DataFrame(rows)
