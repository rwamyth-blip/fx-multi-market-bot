import argparse, os
from src.data.loader import load_ohlc, synthetic_ohlc
from src.engines.diffeq_engine import DiffEqProvider
from src.validation.null_calibration import calibrate, threshold_sweep
if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--csv"); ap.add_argument("--synthetic",action="store_true")
    ap.add_argument("--horizon",type=int,default=5); ap.add_argument("--n-perm",type=int,default=500)
    a=ap.parse_args(); df=load_ohlc(a.csv) if a.csv else synthetic_ohlc(1500)
    prov=DiffEqProvider(); os.makedirs("reports",exist_ok=True)
    cal=calibrate(df,prov,horizon=a.horizon,n_perm=a.n_perm)
    cal.to_csv("reports/null_calibration.csv",index=False)
    print(cal.to_string(index=False,float_format=lambda x:f"{x:.4f}"))
    print(f"\npass p<0.05: {cal.pass_p05.sum()}/32 | pass FDR q<0.10: {cal.pass_fdr10.sum()}/32")
    print("expected false positives at p<0.05 under null: ~1.6")
    sweep=threshold_sweep(df,prov,horizon=a.horizon)
    sweep.to_csv("reports/threshold_sweep.csv",index=False)
    print("\n",sweep.to_string(index=False,float_format=lambda x:f"{x:.4f}"))
