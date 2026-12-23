import argparse
from src.data.loader import load_ohlc,synthetic_ohlc
from src.engines.diffeq_engine import DiffEqProvider
from src.validation.walk_forward import audit_signals
if __name__=="__main__":
 ap=argparse.ArgumentParser(); ap.add_argument("--csv"); ap.add_argument("--synthetic",action="store_true"); a=ap.parse_args()
 df=load_ohlc(a.csv) if a.csv else synthetic_ohlc()
 print(audit_signals(df,DiffEqProvider()).to_string(index=False))
