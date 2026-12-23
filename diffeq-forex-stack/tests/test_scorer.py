from src.aggregation.scorer import Scorer
from src.core.types import SignalBundle
def test_hold_empty(): assert Scorer().decide(SignalBundle({})).action=="HOLD"
