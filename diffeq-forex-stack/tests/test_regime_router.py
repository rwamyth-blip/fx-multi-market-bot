from src.aggregation.regime_router import RegimeRouter
from src.engines.diffeq_engine import DiffEqProvider
from src.data.loader import synthetic_ohlc
def test_router():
 b=DiffEqProvider().get_bundle(synthetic_ohlc(300)); b.regime="trend"
 assert len(RegimeRouter().filter(b).signals)<=6
