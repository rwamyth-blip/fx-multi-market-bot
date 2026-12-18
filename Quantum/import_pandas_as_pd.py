import pandas as pd
from quantum_forex_engine import QuantumForexEngine
from quantum_infogain import (run_infogain_study, redundancy_matrix,
                              mrmr_select, walk_forward_infogain)

df = pd.read_csv('XAUUSD_M15.csv', parse_dates=['time']).set_index('time')
df.columns = [c.lower() for c in df.columns]
eng = QuantumForexEngine()

study, panel, labeled = run_infogain_study(df, eng, stride=5, horizon=12)
red = redundancy_matrix(panel, study['signal'].tolist())
print("\nสัญญาณที่ควรเก็บ (relevance สูง redundancy ต่ำ):",
      mrmr_select(study, red, top_k=5))
print(walk_forward_infogain(df, eng, n_splits=3).to_string(index=False))