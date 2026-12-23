from src.data.loader import synthetic_ohlc
from src.integration.ea_bridge import EABridge


def test_bridge_returns_ea_shape():
    out = EABridge().decide(synthetic_ohlc(300))
    assert out["signal"] in (-1, 0, 1)
    assert out["decision"] in ("BUY", "SELL", "HOLD")
    assert 0.0 <= out["confidence"] <= 100.0
    assert "regime" in out and "total_score" in out


def test_bridge_holds_on_short_data():
    out = EABridge().decide(synthetic_ohlc(10))
    assert out["signal"] == 0
    assert out["decision"] == "HOLD"
