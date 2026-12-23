def atr_size(balance,risk_pct,atr,price=1.0):
 return 0.0 if atr<=0 else balance*risk_pct/(atr*100000)
class PositionSizer:
 def __init__(self,risk=0.01): self.risk=risk
 def size(self,balance,atr): return atr_size(balance,self.risk,atr)
