# [Sequential-Candle-Patterns] 15-token color sequence engine
def tokenize(rows):
    return "".join("G" if r["bullish"] else "R" if r["close"]<r["open"] else "D" for r in rows)
def find_sequences(rows,patterns=("GGR","RRG","GRG","RGR")):
    t=tokenize(rows); out=[]
    for p in patterns:
        start=0
        while (i:=t.find(p,start))>=0:
            out.append({"index":i+len(p)-1,"pattern":f"seq_{p}","direction":1 if p.endswith("G") else -1}); start=i+1
    return out
