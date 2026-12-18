# ai_signal_client.py
# AI Signal Client — คำนวณ indicators + เรียก AI endpoint
# Version: 1.0

import json
import time
import urllib.request
import urllib.error
from typing import Optional, Dict, Any

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
AI_ENDPOINT = "http://localhost:8080/signal"   # ← เปลี่ยนเป็น https://api.vihokai.com/analyze ตอน production
AI_TIMEOUT = 5.0
AI_CONFIDENCE_THRESHOLD = 0.25
AI_ENABLED = True
AI_DEBUG = True


# ------------------------------------------------------------
# Cache
# ------------------------------------------------------------
_cache: Dict[str, Dict[str, Any]] = {}
_cache_ttl = 30


def _cache_key(pair: str, direction: str, timeframe: str, price: float) -> str:
    return f"{pair}:{direction}:{timeframe}:{round(price, 5)}"


def _get_cached(key: str) -> Optional[Dict[str, Any]]:
    if key in _cache:
        entry = _cache[key]
        if time.time() - entry["_t"] < _cache_ttl:
            return entry
        del _cache[key]
    return None


def _set_cache(key: str, value: Dict[str, Any]):
    value["_t"] = time.time()
    _cache[key] = value


# ------------------------------------------------------------
# Core API — เรียก AI
# ------------------------------------------------------------
def get_ai_signal(
    pair: str,
    direction: str,
    indicators: Dict[str, float],
    timeframe: str = "M1",
) -> Dict[str, Any]:
    """
    เรียก AI endpoint และคืนค่า:
    {
        "action": "BUY" | "SELL" | "NEUTRAL",
        "confidence": 0.0-1.0,
        "ruleScore": ...,
        "aiScore": ...,
        "votes": [...],
        "ok": True/False,
        "error": None or str
    }
    """
    if not AI_ENABLED:
        return {"action": "NEUTRAL", "confidence": 0.0, "ok": False, "error": "AI disabled"}

    key = _cache_key(pair, direction, timeframe, indicators.get("price", 0.0))
    cached = _get_cached(key)
    if cached is not None:
        if AI_DEBUG:
            print(f"   🤖 AI[cached]: {cached['action']} (conf={cached['confidence']:.2f})")
        return cached

    payload = {
        "pair": pair,
        "direction": direction,
        "timeframe": timeframe,
        "indicators": indicators,
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        AI_ENDPOINT,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=AI_TIMEOUT) as resp:
            body = resp.read().decode("utf-8")
            result = json.loads(body)
            result["ok"] = True
            result["error"] = None
            result["latency_ms"] = round((time.time() - t0) * 1000, 1)
            _set_cache(key, result)

            if AI_DEBUG:
                print(
                    f"   🤖 AI[{result['action']}] "
                    f"conf={result['confidence']:.2f} "
                    f"rule={result.get('ruleScore', 0):.2f} "
                    f"ai={result.get('aiScore', 0):.2f} "
                    f"({result['latency_ms']}ms)"
                )
            return result

    except urllib.error.HTTPError as e:
        err = f"HTTP {e.code}: {e.reason}"
    except urllib.error.URLError as e:
        err = f"URLError: {e.reason}"
    except Exception as e:
        err = f"{type(e).__name__}: {e}"

    if AI_DEBUG:
        print(f"   ⚠️ AI call failed: {err}")

    return {
        "action": "NEUTRAL",
        "confidence": 0.0,
        "ok": False,
        "error": err,
    }


def is_ai_reject(ai_result: Dict[str, Any], min_confidence: float = AI_CONFIDENCE_THRESHOLD) -> bool:
    """True ถ้า AI ไม่ confirm signal"""
    if not ai_result.get("ok"):
        return False
    if ai_result["action"] == "NEUTRAL":
        return True
    return ai_result["confidence"] < min_confidence


# ------------------------------------------------------------
# ⭐ compute_indicators_from_df — คำนวณ indicators จาก DataFrame
# ------------------------------------------------------------
def compute_indicators_from_df(df, config=None) -> Dict[str, float]:
    """
    คำนวณ indicators จาก DataFrame ที่ MPN_EA ส่งมา
    รองรับทั้ง:
      - column 'close'/'high'/'low' + 'tick_volume' หรือ 'volume'
      - index เป็น DatetimeIndex หรือไม่ก็ได้

    Returns:
        {
            "rsi": float,
            "macd": float,
            "macdSignal": float,
            "ema50": float,
            "ema200": float,
            "atr": float,
            "price": float,
        }
    """
    import pandas as pd
    import numpy as np

    if df is None or len(df) < 20:
        # fallback ค่ากลาง ๆ ถ้าข้อมูลไม่พอ
        return {
            "rsi": 50.0, "macd": 0.0, "macdSignal": 0.0,
            "ema50": 0.0, "ema200": 0.0, "atr": 0.0, "price": 0.0,
        }

    close = df["close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)

    # ---- RSI(14) ----
    try:
        delta = close.diff()
        gain = delta.where(delta > 0, 0.0).rolling(14, min_periods=1).mean()
        loss = (-delta.where(delta < 0, 0.0)).rolling(14, min_periods=1).mean()
        rs = gain / loss.replace(0, 1e-9)
        rsi = 100 - (100 / (1 + rs))
        rsi_val = float(rsi.iloc[-1]) if not pd.isna(rsi.iloc[-1]) else 50.0
    except Exception:
        rsi_val = 50.0

    # ---- MACD(12,26,9) ----
    try:
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()
        macd_val = float(macd_line.iloc[-1]) if not pd.isna(macd_line.iloc[-1]) else 0.0
        macd_sig_val = float(signal_line.iloc[-1]) if not pd.isna(signal_line.iloc[-1]) else 0.0
    except Exception:
        macd_val, macd_sig_val = 0.0, 0.0

    # ---- EMA50, EMA200 ----
    try:
        ema50 = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
    except Exception:
        ema50 = float(close.iloc[-1])

    try:
        if len(close) >= 200:
            ema200 = float(close.ewm(span=200, adjust=False).mean().iloc[-1])
        else:
            ema200 = ema50  # fallback
    except Exception:
        ema200 = ema50

    # ---- ATR(14) ----
    try:
        tr1 = high - low
        tr2 = (high - close.shift()).abs()
        tr3 = (low - close.shift()).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr_val = float(tr.rolling(14, min_periods=1).mean().iloc[-1])
    except Exception:
        atr_val = float((high - low).median())

    # ---- Price ----
    price_val = float(close.iloc[-1])

    # ป้องกัน NaN
    def _safe(v):
        return 0.0 if (v is None or pd.isna(v) or np.isinf(v)) else float(v)

    return {
        "rsi": round(_safe(rsi_val), 2),
        "macd": round(_safe(macd_val), 6),
        "macdSignal": round(_safe(macd_sig_val), 6),
        "ema50": round(_safe(ema50), 5),
        "ema200": round(_safe(ema200), 5),
        "atr": round(_safe(atr_val), 6),
        "price": round(_safe(price_val), 5),
    }


# ------------------------------------------------------------
# Self-test
# ------------------------------------------------------------
if __name__ == "__main__":
    import pandas as pd
    import numpy as np
    from datetime import datetime, timedelta

    print("=" * 60)
    print("ai_signal_client.py — self test")
    print("=" * 60)

    # สร้าง DataFrame จำลอง
    np.random.seed(42)
    n = 300
    price = 2680 + np.cumsum(np.random.randn(n) * 0.5)
    df = pd.DataFrame({
        "open":   price,
        "high":   price + np.abs(np.random.randn(n) * 0.3),
        "low":    price - np.abs(np.random.randn(n) * 0.3),
        "close":  price + np.random.randn(n) * 0.2,
        "volume": np.random.randint(100, 1000, n),
    })
    df.index = [datetime.now() - timedelta(minutes=n - i) for i in range(n)]

    ind = compute_indicators_from_df(df)
    print("\nIndicators:")
    for k, v in ind.items():
        print(f"  {k:<12} = {v}")

    print("\n✅ compute_indicators_from_df OK")
    print("=" * 60)