import argparse,json
from ..pipeline import run_pipeline
def main():
    p=argparse.ArgumentParser(prog="fx-candlestick"); sub=p.add_subparsers(dest="cmd",required=True)
    for name in ["scan","backtest","validate","watchlist","dashboard"]:
        sp=sub.add_parser(name); sp.add_argument("csv",nargs="?",default="data/samples/EURUSD_sample.csv"); sp.add_argument("--filters",action="store_true")
    a=p.parse_args()
    if a.cmd=="dashboard":
        from .dashboard import main as dash; return dash()
    print(json.dumps(run_pipeline(a.csv,use_filters=a.filters),indent=2,default=str))
if __name__=="__main__": main()
