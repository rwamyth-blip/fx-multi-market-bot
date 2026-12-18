"""ทดสอบ de_adapter กับข้อมูลจริง (yfinance) ก่อนต่อเข้า FX5.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from de_adapter import (DECoreEngine, CostGate, GlobalScanner,
                        availability_report, _ensure_atr, _session_from_time)

print("=== availability ===")
print(availability_report())

# ---------- สร้างข้อมูลทดสอบ ----------
rng = np.random.default_rng(42)
n = 600
# OU process จริง (mean reverting) -> DE engine ควรยิง
theta, mu, sig = 0.15, 100.0, 1.0
x = np.empty(n); x[0] = mu
for i in range(1, n):
    x[i] = x[i-1] + theta * (mu - x[i-1]) + sig * rng.normal()
close = np.maximum(x, 1.0)
idx = pd.date_range('2024-01-01', periods=n, freq='15min')
df = pd.DataFrame({
    'open': np.concatenate([[close[0]], close[:-1]]),
    'high': close * (1 + np.abs(rng.normal(0, 0.001, n))),
    'low': close * (1 - np.abs(rng.normal(0, 0.001, n))),
    'close': close,
    'tick_volume': rng.integers(100, 1000, n).astype(float),
}, index=idx)
df['atr'] = (df['high'] - df['low']).ewm(alpha=1/14, adjust=False).mean()

print("\n=== DECoreEngine (OU data) ===")
eng = DECoreEngine()
r = eng.compute_weighted_score(df)
print("decision=%s score=%.4f conf=%.1f" % (r['decision'], r['total_score'], r['confidence']))
print("parts:", {k: (round(v, 4) if isinstance(v, float) else v)
                 for k, v in r['parts'].items()})
print("reason:", r['reason'])

print("\n=== DECoreEngine (random walk -> ควร HOLD) ===")
rw = np.cumsum(rng.normal(0, 1, n)) + 100
df_rw = df.copy()
df_rw['close'] = rw
df_rw['high'] = rw * 1.001
df_rw['low'] = rw * 0.999
r2 = eng.compute_weighted_score(df_rw)
print("decision=%s score=%.4f conf=%.1f reason=%s"
      % (r2['decision'], r2['total_score'], r2['confidence'], r2['reason']))

print("\n=== _ensure_atr ===")
d2 = _ensure_atr(df)
print("has ATR:", 'ATR' in d2.columns, "| ATR[-1]=%.5f" % d2['ATR'].iloc[-1])

print("\n=== _session_from_time ===")
s = _session_from_time(idx)
import collections
print(collections.Counter(s))

print("\n=== CostGate (forex) ===")
cg = CostGate({'asset_type': 'forex'})
cost_R = cg.estimate_cost_R(df, sl_mult=1.5, session='london')
print("cost_R = %.4f" % cost_R)
ok, info = cg.allow(df, sl_mult=1.5, session='london', n_events=1000)
print("allow=%s info=%s" % (ok, {k: (round(v, 4) if isinstance(v, float) else v)
                                 for k, v in info.items()}))

print("\n=== CostGate (equity) ===")
cge = CostGate({'asset_type': 'stock'})
print("cost_R = %.4f" % cge.estimate_cost_R(df, sl_mult=1.5))
ok2, info2 = cge.allow(df, sl_mult=1.5, n_events=1000)
print("allow=%s info=%s" % (ok2, {k: (round(v, 4) if isinstance(v, float) else v)
                                  for k, v in info2.items()}))

print("\n=== GlobalScanner ===")
gs = GlobalScanner()
r3 = gs.signal_for(df)
print("decision=%s score=%.4f conf=%.1f reason=%s"
      % (r3['decision'], r3['total_score'], r3['confidence'], r3['reason']))

print("\n=== cost_vs_stop_width (ดูว่าต้นทุนกินกำไรแค่ไหน) ===")
from de_adapter import cost_vs_stop_width
tbl = cost_vs_stop_width(_ensure_atr(df), cg.cost, rr=2.0)
print(tbl.to_string(index=False))
