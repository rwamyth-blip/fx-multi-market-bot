import random
from ..backtest.execution import execute_next_open
from ..backtest.metrics import metrics
def null_calibration(rows,signals,trials=500,seed=42):
    rng=random.Random(seed); real=[execute_next_open(rows,s["index"],s["direction"]) for s in signals if s["direction"]]
    real=[x for x in real if x is not None]
    if not real: return {"real":metrics([]),"p_value":1.0}
    better=0
    for _ in range(trials):
        rand=[execute_next_open(rows,rng.randrange(len(rows)-6),rng.choice([-1,1])) for _ in real]
        if sum(x for x in rand if x is not None)>=sum(real): better+=1
    return {"real":metrics(real),"p_value":(better+1)/(trials+1)}
