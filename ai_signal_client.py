"""
ai_signal_client.py — Indicator computation + AI HTTP client for MPN_EA
=======================================================================
หน้าที่:
1. compute_indicators_from_df(df, config) — คำนวณ indicators จาก DataFrame
   (ใช้ใน MPN_EA.py line ~760 เพื่อส่งให้ AI)
2. ค่าคงที่ endpoint (EA ใช้ ai_bridge เป็นตัวยิงจริง — endpoint อยู่ที่นั่น)

โครงสร้าง response ที่รองรับ:
  Worker vihokai-siri /analyze → {action, confidence(0-1), ai_action,
  ai_confidence, ai_mode, rule_score, ai_score, votes[], row_id, logged}
  local_ai_server.py /analyze → mock response {action, confidence, ...}
"""

# ------------------------------------------------------------
# Constants (จุดเดียวที่เก็บ endpoint — ยิงจริงผ่าน ai_bridge)
# ------------------------------------------------------------
AI_ENDPOINT_LOCAL = "http://127.0.0.1:8080/analyze"
AI_ENDPOINT_PROD = "https://vihokai-siri.rwamyth.workers.dev/analyze"
AI_TIMEOUT = 30.0  # 3-model vote ใช้เวลา ~8-15s


# ------------------------------------------------------------
# Indicator computation
# ------------------------------------------------------------
def compute_indicators_from_df(df, config=None):
    """
    คำนวณ indicators จาก DataFrame (คอลัมน์ open/high/low/close/volume)

    คืน dict ที่ Worker /analyze อ่านได้:
      rsi, macd, macdSignal, ema50, ema200, atr, price
    """
    import numpy as np
    import pandas as pd

    if df is None or len(df) < 30:
        return {}

    try:
        close = pd.to_numeric(df["close"], errors="coerce").astype(float)
        high = pd.to_numeric(df["high"], errors="coerce").astype(float)
        low = pd.to_numeric(df["low"], errors="coerce").astype(float)
    except (KeyError, TypeError):
        return {}

    close = close.dropna()
    if len(close) < 30:
        return {}

    out = {}

    # RSI(14) — Wilder smoothing
    try:
        delta = close.diff().dropna()
        gain = delta.clip(lower=0.0)
        loss = (-delta).clip(lower=0.0)
        avg_gain = gain.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().iloc[-1]
        avg_loss = loss.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().iloc[-1]
        if avg_loss <= 0:
            out["rsi"] = 100.0
        else:
            rs = avg_gain / avg_loss
            out["rsi"] = float(100.0 - 100.0 / (1.0 + rs))
    except Exception:
        out["rsi"] = 50.0

    # MACD(12,26,9)
    try:
        ema_fast = close.ewm(span=12, adjust=False).mean()
        ema_slow = close.ewm(span=26, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        out["macd"] = float(macd_line.iloc[-1])
        out["macdSignal"] = float(signal_line.iloc[-1])
    except Exception:
        out["macd"] = 0.0
        out["macdSignal"] = 0.0

    # EMA 50 / 200
    try:
        out["ema50"] = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
        out["ema200"] = float(close.ewm(span=200, adjust=False).mean().iloc[-1])
    except Exception:
        out["ema50"] = float(close.iloc[-1])
        out["ema200"] = float(close.iloc[-1])

    # ATR(14)
    try:
        tr = pd.concat(
            [
                high - low,
                (high - close.shift()).abs(),
                (low - close.shift()).abs(),
            ],
            axis=1,
        ).max(axis=1)
        out["atr"] = float(tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().iloc[-1])
    except Exception:
        out["atr"] = 0.0

    # Price ล่าสุด
    try:
        out["price"] = float(close.iloc[-1])
    except Exception:
        pass

    # กัน NaN/Inf หลุดเข้า JSON
    import math

    for k, v in list(out.items()):
        if not isinstance(v, (int, float)) or math.isnan(v) or math.isinf(v):
            out[k] = 0.0

    return out


# ------------------------------------------------------------
# Self-test (python ai_signal_client.py)
# ------------------------------------------------------------
if __name__ == "__main__":
    import numpy as np
    import pandas as pd

    np.random.seed(42)
    price = 2680 + np.cumsum(np.random.randn(300) * 0.5)
    df = pd.DataFrame(
        {
            "open": price,
            "high": price + np.abs(np.random.randn(300) * 0.3),
            "low": price - np.abs(np.random.randn(300) * 0.3),
            "close": price + np.random.randn(300) * 0.2,
            "volume": np.random.randint(100, 1000, 300),
        }
    )

    ind = compute_indicators_from_df(df)
    assert set(ind.keys()) >= {"rsi", "macd", "macdSignal", "ema50", "ema200", "atr", "price"}, ind
    assert 0 <= ind["rsi"] <= 100, ind
    assert ind["atr"] > 0, ind
    print("compute_indicators_from_df OK")
    for k, v in ind.items():
        print(f"  {k:<12} {v:.6f}")
    print("All checks passed")
