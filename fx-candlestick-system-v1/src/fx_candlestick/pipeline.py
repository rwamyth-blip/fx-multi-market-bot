from .data.feeds import MarketDataLoader
from .data.ingestion import validate_ohlcv
from .detection.features import add_candle_features
from .detection.classical import CandlestickPatterns
from .detection.sequence import find_sequences
from .scoring.reliability import score_pattern
from .scoring.confluence import AIPatternScorer
from .filters.trend import trend_ok
from .filters.volatility import volatility_ok
from .filters.volume import volume_ok
from .backtest.ranking_tester import PatternRankingTester
from .validation.null_calibration import null_calibration
def run_pipeline(csv_path,use_filters=False):
    rows=MarketDataLoader().load_csv(csv_path)
    errs=validate_ohlcv(rows)
    if errs: raise ValueError(errs[:5])
    rows=add_candle_features(rows)
    signals=CandlestickPatterns().detect(rows)+find_sequences(rows)
    scorer=AIPatternScorer(); kept=[]
    for s in signals:
        i=s["index"]; s["reliability"]=score_pattern(s["pattern"]); s["confluence"]=scorer.score(rows,i,s["direction"])
        if use_filters and s["direction"] and not (trend_ok(rows,i,s["direction"]) and volatility_ok(rows[i]) and volume_ok(rows,i)): continue
        kept.append(s)
    return {"signals":kept,"backtest":PatternRankingTester().run(rows,kept),"validation":null_calibration(rows,kept,trials=200)}
