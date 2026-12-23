import argparse,json,os
from src.data.loader import load_ohlc,synthetic_ohlc
from src.engines.diffeq_engine import DiffEqProvider
from src.engines.regime_detector import RegimeDetector
from src.aggregation.regime_router import RegimeRouter
from src.aggregation.quality_filter import QualityFilter
from src.aggregation.scorer import Scorer
from src.execution.paper_broker import PaperBroker
def run(df):
 provider,detector,router,qf,scorer,broker=DiffEqProvider(),RegimeDetector(),RegimeRouter(),QualityFilter(),Scorer(),PaperBroker()
 for i in range(200,len(df)):
  w=df.iloc[:i]; b=provider.get_bundle(w); b.regime=detector.detect(w); b=qf.filter(router.filter(b))
  broker.on_bar(df.iloc[i],scorer.decide(b))
 return broker.report()
if __name__=="__main__":
 ap=argparse.ArgumentParser(); ap.add_argument("--csv"); ap.add_argument("--synthetic",action="store_true"); a=ap.parse_args()
 df=load_ohlc(a.csv) if a.csv else synthetic_ohlc()
 res=run(df); print(json.dumps(res,indent=2)); os.makedirs("reports",exist_ok=True)
 json.dump(res,open("reports/backtest_summary.json","w"),indent=2)
