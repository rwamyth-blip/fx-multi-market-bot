import numpy as np
class RegimeDetector:
 def detect(self,df):
  price=df["close"].values[-200:]; ret=np.diff(np.log(price+1e-10))
  if len(ret)<50: return "unknown"
  trend=abs(np.mean(ret))/(np.std(ret)+1e-10)
  vol_ratio=np.std(ret[-20:])/(np.std(ret)+1e-10)
  ac=np.corrcoef(ret[1:],ret[:-1])[0,1] if len(ret)>2 and np.std(ret)>0 else 0
  if vol_ratio>1.8: return "volatile"
  if trend>0.15 and ac>0.05: return "trend"
  if ac<-0.1: return "mean_reversion"
  return "chaos"
