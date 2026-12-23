from src.data.loader import synthetic_ohlc
from src.engines.diffeq_engine import DiffEqProvider
def test_32_signals():
 b=DiffEqProvider().get_bundle(synthetic_ohlc(300)); assert len(b.signals)==32
 assert all(s.direction in (-1,0,1) and 0<=s.confidence<=1 for s in b.signals.values())
