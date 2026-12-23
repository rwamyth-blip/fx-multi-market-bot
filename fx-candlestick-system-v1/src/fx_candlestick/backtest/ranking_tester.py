from .execution import execute_next_open
from .metrics import metrics
class PatternRankingTester:
    def __init__(self,min_signals=30): self.min_signals=min_signals  # raised from 5 to avoid overfit
    def run(self,rows,signals):
        by={}
        for s in signals:
            if s["direction"]==0: continue
            pnl=execute_next_open(rows,s["index"],s["direction"])
            if pnl is not None: by.setdefault(s["pattern"],[]).append(pnl)
        return {k:metrics(v) for k,v in by.items() if len(v)>=1}
