def execute_next_open(rows,idx,direction,hold=5,commission=0.0002,slippage=0.0001):
    if idx+1>=len(rows): return None
    entry=float(rows[idx+1]["open"])*(1+slippage*direction)
    exit_i=min(idx+1+hold,len(rows)-1); exit_p=float(rows[exit_i]["close"])
    return direction*(exit_p-entry)/entry-2*commission
