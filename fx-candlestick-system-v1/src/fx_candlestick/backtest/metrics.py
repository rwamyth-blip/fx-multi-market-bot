import math
def metrics(pnls):
    if not pnls: return {"n":0,"win_rate":0,"pnl":0,"sharpe":0,"max_dd":0}
    wins=sum(p>0 for p in pnls); mean=sum(pnls)/len(pnls)
    sd=math.sqrt(sum((p-mean)**2 for p in pnls)/len(pnls)) or 1e-12
    eq=peak=dd=0
    for p in pnls: eq+=p; peak=max(peak,eq); dd=min(dd,eq-peak)
    return {"n":len(pnls),"win_rate":wins/len(pnls),"pnl":sum(pnls),"sharpe":mean/sd*math.sqrt(252),"max_dd":dd}
