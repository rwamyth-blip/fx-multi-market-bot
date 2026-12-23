class Guardrails:
 def __init__(self,max_daily_loss=0.03,max_spread=0.0003): self.max_daily_loss=max_daily_loss; self.max_spread=max_spread
 def allow(self,daily_pnl=0.0,spread=0.0): return daily_pnl>-self.max_daily_loss and spread<=self.max_spread
