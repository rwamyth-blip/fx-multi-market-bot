import numpy as np
def monte_carlo(rets,runs=1000,seed=42):
 rng=np.random.default_rng(seed); r=np.asarray(rets,float)
 return np.array([rng.permutation(r).cumsum()[-1] if len(r) else 0 for _ in range(runs)])
