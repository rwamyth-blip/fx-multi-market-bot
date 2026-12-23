import numpy as np
from scipy import stats
def deflated_sharpe(sr,n_trials,n_obs):
 # simplified Bailey & Lopez de Prado approximation without scipy fallback
 try:
  from math import sqrt,log
  e=np.euler_gamma; z=(1-e)*stats.norm.ppf(1-1/n_trials)+e*stats.norm.ppf(1-1/(n_trials*np.e))
  return float(stats.norm.cdf((sr-z/sqrt(n_obs))*sqrt(n_obs-1)))
 except Exception: return 0.0
def pbo(is_perf,oos_perf): return float(np.mean(np.asarray(oos_perf)<np.median(oos_perf)))
