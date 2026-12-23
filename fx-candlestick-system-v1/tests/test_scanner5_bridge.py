"""Integration tests: root candlestick_scanner5.py <-> fx_candlestick v1."""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]  # FX Multi-Market Bot folder
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import candlestick_scanner5 as cs


def _sample_df():
    path = Path(__file__).resolve().parents[1] / "data" / "samples" / "EURUSD_sample.csv"
    return pd.read_csv(path).rename(columns=str.capitalize)


def test_v1_engine_available():
    assert cs.FX_CANDLESTICK_V1_AVAILABLE


def test_v1_detection_runs_and_maps_to_legacy_columns():
    df = _sample_df()
    columns = cs._v1_detect_columns(df, point=0.0001)
    assert columns
    assert all(col in cs.PATTERN_DEFINITIONS for col in columns)
    assert any(arr.any() for arr in columns.values())


def test_scan_merges_v1_and_keeps_legacy_columns():
    scanned = cs.scan_candlestick_patterns(_sample_df(), add_details=True)
    for col in ("Pattern_Signal", "Pattern_Trend", "Pattern_Reliability",
                "Pattern_Score", "Pattern_Reliability_Score"):
        assert col in scanned.columns
    assert scanned["Pattern_Score"].max() > 0


def test_ea_signal_contract():
    sig = cs.get_ea_candlestick_signal(_sample_df(), symbol="EURUSD", magic=654321)
    assert {"signal", "confidence", "decision", "pattern", "reliability"}.issubset(sig)
    assert sig["signal"] in (-1, 0, 1)
    assert 0 <= sig["confidence"] <= 100
    assert sig["symbol"] == "EURUSD"
    assert sig["magic"] == 654321
    assert sig["engine"] == "fx_candlestick_v1"


def test_publish_and_load_roundtrip(tmp_path):
    sig = cs.get_ea_candlestick_signal(_sample_df(), symbol="EURUSD", magic=1)
    path = cs.publish_ea_signal(sig, directory=tmp_path)
    assert path and Path(path).exists()
    loaded = cs.load_ea_signal("EURUSD", 1, directory=tmp_path, max_age_sec=180)
    assert loaded is not None
    assert loaded["signal"] == sig["signal"]
    assert cs.load_ea_signal("EURUSD", 1, directory=tmp_path, max_age_sec=-1) is None
    assert cs.load_ea_signal("MISSING", 1, directory=tmp_path) is None
