import numpy as np
from src.validation.metrics import sharpe,profit_factor,winrate,max_drawdown
class PaperBroker:
 def __init__(self,spread=0.0001): self.spread=spread; self.pos=0; self.entry=0; self.rets=[]; self.trades=0
 def on_bar(self,row,decision):
  price=float(row["close"]); target=1 if decision.action=="BUY" else -1 if decision.action=="SELL" else 0
  if self.pos!=0 and target!=self.pos:
   self.rets.append(self.pos*(price/self.entry-1)-self.spread); self.pos=0
  if target!=0 and self.pos==0:
   self.pos=target; self.entry=price; self.trades+=1
 def report(self):
  r=np.array(self.rets); eq=np.cumprod(1+r) if len(r) else np.array([1.0])
  return {"trades":self.trades,"closed":len(r),"winrate":winrate(r),"profit_factor":profit_factor(r),"sharpe":sharpe(r),"max_dd":max_drawdown(eq),"total_return":float(eq[-1]-1)}
