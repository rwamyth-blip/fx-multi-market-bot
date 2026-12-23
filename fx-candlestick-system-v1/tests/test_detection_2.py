from fx_candlestick.detection.features import add_candle_features
from fx_candlestick.detection.classical import CandlestickPatterns, PATTERNS
from fx_candlestick.scoring.reliability import PATTERN_DEFINITIONS

def names(candles):
    rows = add_candle_features([dict(zip(("open","high","low","close"), c), volume=1000) for c in candles])
    return {s["pattern"] for s in CandlestickPatterns().detect(rows)}

def test_registry_complete():
    assert len(PATTERNS) == 42 and len(set(PATTERNS)) == 42
    assert set(PATTERNS) == set(PATTERN_DEFINITIONS)

def test_doji_family():
    assert "doji" in names([(100,101,99,100.05)])
    assert "dragonfly_doji" in names([(100,100.05,98,100.02)])
    assert "gravestone_doji" in names([(100,102,99.95,100.02)])

def test_engulfing_and_harami():
    assert "bullish_engulfing" in names([(102,102.2,99.8,100),(99.9,102.5,99.7,102.2)])
    assert "bearish_harami" in names([(100,103.2,99.8,103),(102.5,102.7,101.8,102.0)])

def test_morning_star():
    c = [(110,110.3,104.7,105),(103.5,104.2,103.2,103.8),(104,108.5,103.8,108)]
    assert "morning_star" in names(c)

def test_three_white_soldiers():
    c = [(100,102.2,99.9,102),(101,103.2,100.9,103),(102,104.2,101.9,104)]
    assert "three_white_soldiers" in names(c)

def test_hammer_after_downtrend():
    c = [(110,110.2,108.8,109),(109,109.2,106.8,107),(107,107.2,104.8,105),
         (105,105.2,102.8,103),(102.8,103.4,100.5,103.2)]
    assert "hammer" in names(c)
