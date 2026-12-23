import numpy as np,pandas as pd,os
from src.validation.metrics import sharpe,profit_factor
def audit_signals(df,provider,n_splits=5,horizon=5,out="reports/signal_audit.csv"):
 rows=[]; fold=len(df)//n_splits
 # efficient: compute signals once per bar on expanding window (sampled)
 cache={}
 for i in range(60,len(df)-horizon,5):
  cache[i]=provider.engine.get_all_signals(df.iloc[:i])
 for name in provider.engine.signal_weights:
  rets=[]
  for i,raw in cache.items():
   sig,conf=raw.get(name,(0,0))
   if sig: rets.append(sig*(df["close"].iloc[i+horizon]/df["close"].iloc[i]-1))
  rets=np.array(rets)
  rows.append({"name":name,"n_trades":len(rets),"sharpe_oos":sharpe(rets),"profit_factor":profit_factor(rets),"winrate":float(np.mean(rets>0)) if len(rets) else 0.0})
 out_df=pd.DataFrame(rows).sort_values("sharpe_oos",ascending=False)
 os.makedirs(os.path.dirname(out) or ".",exist_ok=True); out_df.to_csv(out,index=False); return out_df
def walk_forward(df,run_fn,n_splits=5):
 fold=len(df)//n_splits; return [run_fn(df.iloc[: (k+1)*fold]) for k in range(1,n_splits)]
