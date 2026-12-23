import numpy as np
from src.core.types import Decision
class Scorer:
 def __init__(self,buy_threshold=0.25,sell_threshold=-0.25):
  self.buy_threshold=buy_threshold; self.sell_threshold=sell_threshold
 def decide(self,bundle):
  if not bundle.signals: return Decision("HOLD",0.0,0.0,reasons={"reason":"no_signals"})
  total=sum(s.direction*s.weight for s in bundle.signals.values()); w=sum(s.weight for s in bundle.signals.values())
  score=total/w if w else 0.0; sigs=[s.direction for s in bundle.signals.values()]
  consensus=1-np.var(sigs)/4 if len(sigs)>1 else 1.0
  avg=np.mean([s.confidence for s in bundle.signals.values()])
  conf=float(max(0,min(100,avg*consensus*100)))
  action="BUY" if score>self.buy_threshold else "SELL" if score<self.sell_threshold else "HOLD"
  return Decision(action,float(score),conf,reasons={"regime":bundle.regime,"n_signals":len(bundle.signals),"consensus":float(consensus)})
