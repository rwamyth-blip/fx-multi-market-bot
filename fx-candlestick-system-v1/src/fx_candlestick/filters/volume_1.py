def volume_ok(rows,idx,mult=1.5,period=20):
    vols=[float(r.get("volume",0)) for r in rows]
    if idx==0 or vols[idx]==0: return True
    avg=sum(vols[max(0,idx-period):idx])/max(1,min(period,idx))
    return vols[idx]>=mult*avg if avg else True
