def ema(vals,n):
    k=2/(n+1); e=vals[0]; out=[]
    for v in vals: e=v*k+e*(1-k); out.append(e)
    return out
def rsi(vals,n=14):
    if len(vals)<=n: return [50.0]*len(vals)
    gains=[max(vals[i]-vals[i-1],0) for i in range(1,len(vals))]; losses=[max(vals[i-1]-vals[i],0) for i in range(1,len(vals))]
    out=[50.0]*len(vals)
    for i in range(n,len(vals)):
        g=sum(gains[i-n:i])/n; l=sum(losses[i-n:i])/n or 1e-12; out[i]=100-100/(1+g/l)
    return out
class AIPatternScorer:
    def score(self,rows,idx,direction):
        closes=[float(r["close"]) for r in rows]; e=ema(closes,20); r=rsi(closes)
        s=50
        if direction>0 and closes[idx]>e[idx]: s+=20
        if direction<0 and closes[idx]<e[idx]: s+=20
        if direction>0 and r[idx]<70: s+=15
        if direction<0 and r[idx]>30: s+=15
        vols=[float(x.get("volume",0)) for x in rows]
        if vols[idx]> (sum(vols[max(0,idx-20):idx])/max(1,min(20,idx)) or 1): s+=15
        return min(100,max(0,s))
