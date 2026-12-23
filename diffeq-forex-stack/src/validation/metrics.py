import numpy as np
def sharpe(r):
 r=np.asarray(r,float); return float(np.mean(r)/(np.std(r)+1e-12)*np.sqrt(252)) if len(r)>1 else 0.0
def profit_factor(r):
 r=np.asarray(r,float); g=r[r>0].sum(); l=-r[r<0].sum(); return float(g/l) if l>0 else float("inf") if g>0 else 0.0
def winrate(r):
 r=np.asarray(r,float); return float(np.mean(r>0)) if len(r) else 0.0
def max_drawdown(equity):
 e=np.asarray(equity,float); peak=np.maximum.accumulate(e); return float(np.max((peak-e)/(peak+1e-12))) if len(e) else 0.0
