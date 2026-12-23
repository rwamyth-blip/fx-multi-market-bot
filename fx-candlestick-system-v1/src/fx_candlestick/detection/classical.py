"""
[ohlcpattern] Classical candlestick patterns - 42 patterns implemented.

Input rows must come from detection.features.add_candle_features()
(fields: open/high/low/close/volume, body, range, body_ratio,
upper_shadow, lower_shadow, usr, lsr, atr, body_atr, bullish).

All thresholds are ATR/body-ratio based (single volatility standard),
not fixed points, so the same logic works on FX / stocks / crypto.

detect() returns: [{"index": i, "pattern": name, "direction": +1|-1|0}]
Multiple patterns may fire on the same candle (e.g. doji + dragonfly_doji);
scoring/reliability.py decides weight, filters decide whether to trade.
"""

PATTERNS = [
    "doji", "hammer", "inverted_hammer", "hanging_man", "shooting_star",
    "bullish_engulfing", "bearish_engulfing", "morning_star", "evening_star",
    "piercing", "dark_cloud", "bullish_harami", "bearish_harami",
    "tweezer_top", "tweezer_bottom", "three_white_soldiers", "three_black_crows",
    "marubozu_bull", "marubozu_bear", "spinning_top", "dragonfly_doji",
    "gravestone_doji", "long_legged_doji", "bullish_kicker", "bearish_kicker",
    "rising_three", "falling_three", "three_inside_up", "three_inside_down",
    "three_outside_up", "three_outside_down", "abandoned_baby_bull",
    "abandoned_baby_bear", "belt_hold_bull", "belt_hold_bear",
    "breakaway_bull", "breakaway_bear", "concealing_baby_swallow",
    "counterattack_bull", "counterattack_bear", "doji_star_bull", "doji_star_bear",
]

# ---------- helpers ----------
def _bull(r): return r["close"] > r["open"]
def _bear(r): return r["close"] < r["open"]
def _mid(r): return (r["open"] + r["close"]) / 2
def _top(r): return max(r["open"], r["close"])
def _bot(r): return min(r["open"], r["close"])
def _long(r): return r["body_atr"] >= 0.5          # long body vs ATR
def _small(r): return r["body_ratio"] <= 0.35
def _doji(r): return r["body_ratio"] < 0.10
def _gap_up(a, b): return _bot(b) > _top(a)        # b gaps above a (body gap)
def _gap_down(a, b): return _top(b) < _bot(a)
def _trend_down(rows, i, n=3):
    return i >= n and rows[i - n]["close"] > rows[i - 1]["close"]
def _trend_up(rows, i, n=3):
    return i >= n and rows[i - n]["close"] < rows[i - 1]["close"]


class CandlestickPatterns:
    """42-pattern classical detector. Thresholds tunable via constructor."""
    def __init__(self, tweezer_tol_atr=0.05, doji_ratio=0.10, long_body_atr=0.5, small_ratio=0.35):
        self.tweezer_tol_atr=tweezer_tol_atr; self.doji_ratio=doji_ratio
        self.long_body_atr=long_body_atr; self.small_ratio=small_ratio

    def detect(self, rows):
        _doji=lambda r: r["body_ratio"] < self.doji_ratio
        _long=lambda r: r["body_atr"] >= self.long_body_atr
        _small=lambda r: r["body_ratio"] <= self.small_ratio
        sig = []
        def add(i, name, direction):
            sig.append({"index": i, "pattern": name, "direction": direction})

        for i, r in enumerate(rows):
            p = rows[i - 1] if i >= 1 else None
            p2 = rows[i - 2] if i >= 2 else None
            p3 = rows[i - 3] if i >= 3 else None
            p4 = rows[i - 4] if i >= 4 else None

            # ===== 1-candle =====
            if _doji(r):
                add(i, "doji", 0)
                if r["lsr"] > 0.6 and r["usr"] < 0.1:
                    add(i, "dragonfly_doji", 1)
                elif r["usr"] > 0.6 and r["lsr"] < 0.1:
                    add(i, "gravestone_doji", -1)
                elif r["usr"] > 0.35 and r["lsr"] > 0.35:
                    add(i, "long_legged_doji", 0)
            elif _small(r) and r["usr"] > 0.25 and r["lsr"] > 0.25:
                add(i, "spinning_top", 0)

            # hammer family: small body at top, long lower shadow
            if _small(r) and r["lsr"] >= 0.55 and r["usr"] <= 0.15 and not _doji(r):
                if _trend_down(rows, i):
                    add(i, "hammer", 1)
                elif _trend_up(rows, i):
                    add(i, "hanging_man", -1)
                else:
                    add(i, "hammer", 1)
            # inverted hammer / shooting star: small body at bottom, long upper shadow
            if _small(r) and r["usr"] >= 0.55 and r["lsr"] <= 0.15 and not _doji(r):
                if _trend_up(rows, i):
                    add(i, "shooting_star", -1)
                elif _trend_down(rows, i):
                    add(i, "inverted_hammer", 1)
                else:
                    add(i, "shooting_star", -1)

            if r["body_ratio"] > 0.90:
                add(i, "marubozu_bull" if _bull(r) else "marubozu_bear",
                    1 if _bull(r) else -1)
            # belt hold: opens at extreme, long body, tiny shadow on open side
            if _long(r) and _bull(r) and r["lsr"] < 0.05 and r["usr"] >= 0.05:
                add(i, "belt_hold_bull", 1)
            if _long(r) and _bear(r) and r["usr"] < 0.05 and r["lsr"] >= 0.05:
                add(i, "belt_hold_bear", -1)

            if p is None:
                continue

            # ===== 2-candle =====
            bull_eng = _bear(p) and _bull(r) and r["close"] >= p["open"] and r["open"] <= p["close"]
            bear_eng = _bull(p) and _bear(r) and r["close"] <= p["open"] and r["open"] >= p["close"]
            if bull_eng: add(i, "bullish_engulfing", 1)
            if bear_eng: add(i, "bearish_engulfing", -1)

            if _bear(p) and _long(p) and _bull(r) and r["open"] < p["low"] and _mid(p) < r["close"] < p["open"]:
                add(i, "piercing", 1)
            if _bull(p) and _long(p) and _bear(r) and r["open"] > p["high"] and p["open"] < r["close"] < _mid(p):
                add(i, "dark_cloud", -1)

            if _bear(p) and _long(p) and _top(r) < p["open"] and _bot(r) > p["close"] and r["body"] < p["body"]:
                add(i, "bullish_harami", 1)
            if _bull(p) and _long(p) and _top(r) < p["close"] and _bot(r) > p["open"] and r["body"] < p["body"]:
                add(i, "bearish_harami", -1)

            tol = self.tweezer_tol_atr * r["atr"] if r["atr"] else 0
            if _bull(p) and abs(p["high"] - r["high"]) <= tol and _bear(r):
                add(i, "tweezer_top", -1)
            if _bear(p) and abs(p["low"] - r["low"]) <= tol and _bull(r):
                add(i, "tweezer_bottom", 1)

            if _bear(p) and _bull(r) and r["open"] >= p["open"] and _long(r) and _long(p):
                add(i, "bullish_kicker", 1)
            if _bull(p) and _bear(r) and r["open"] <= p["open"] and _long(r) and _long(p):
                add(i, "bearish_kicker", -1)

            if _bear(p) and _long(p) and _bull(r) and abs(r["close"] - p["close"]) <= tol:
                add(i, "counterattack_bull", 1)
            if _bull(p) and _long(p) and _bear(r) and abs(r["close"] - p["close"]) <= tol:
                add(i, "counterattack_bear", -1)

            if _bear(p) and _long(p) and _doji(r) and _gap_down(p, r):
                add(i, "doji_star_bull", 1)
            if _bull(p) and _long(p) and _doji(r) and _gap_up(p, r):
                add(i, "doji_star_bear", -1)

            if p2 is None:
                continue

            # ===== 3-candle =====
            if _bear(p2) and _long(p2) and _small(p) and _gap_down(p2, p) \
               and _bull(r) and _long(r) and r["close"] > _mid(p2):
                add(i, "morning_star", 1)
            if _bull(p2) and _long(p2) and _small(p) and _gap_up(p2, p) \
               and _bear(r) and _long(r) and r["close"] < _mid(p2):
                add(i, "evening_star", -1)

            if _bear(p2) and _long(p2) and _doji(p) and p["high"] < p2["low"] \
               and _bull(r) and r["low"] > p["high"]:
                add(i, "abandoned_baby_bull", 1)
            if _bull(p2) and _long(p2) and _doji(p) and p["low"] > p2["high"] \
               and _bear(r) and r["high"] < p["low"]:
                add(i, "abandoned_baby_bear", -1)

            if all(_bull(x) and _long(x) for x in (p2, p, r)) \
               and p2["close"] < p["close"] < r["close"] \
               and _bot(p2) < _bot(p) < _top(p2) and _bot(p) < _bot(r) < _top(p):
                add(i, "three_white_soldiers", 1)
            if all(_bear(x) and _long(x) for x in (p2, p, r)) \
               and p2["close"] > p["close"] > r["close"] \
               and _bot(p2) < _top(p) < _top(p2) and _bot(p) < _top(r) < _top(p):
                add(i, "three_black_crows", -1)

            # three inside: harami + confirmation close beyond first body
            if _bear(p2) and _long(p2) and _top(p) < p2["open"] and _bot(p) > p2["close"] \
               and _bull(r) and r["close"] > p2["open"]:
                add(i, "three_inside_up", 1)
            if _bull(p2) and _long(p2) and _top(p) < p2["close"] and _bot(p) > p2["open"] \
               and _bear(r) and r["close"] < p2["open"]:
                add(i, "three_inside_down", -1)

            # three outside: engulfing + confirmation
            if _bear(p2) and _bull(p) and p["close"] >= p2["open"] and p["open"] <= p2["close"] \
               and _bull(r) and r["close"] > p["close"]:
                add(i, "three_outside_up", 1)
            if _bull(p2) and _bear(p) and p["close"] <= p2["open"] and p["open"] >= p2["close"] \
               and _bear(r) and r["close"] < p["close"]:
                add(i, "three_outside_down", -1)

            if p3 is None:
                continue

            # ===== 4-candle: concealing baby swallow =====
            # bear marubozu, bear marubozu gap-down, bear candle engulfing shadow, bear engulfing all
            if _bear(p3) and _bear(p2) and _gap_down(p3, p2) and _bear(p) \
               and p["high"] > p2["high"] and _bear(r) and r["open"] > p["high"] and r["close"] < p["low"]:
                add(i, "concealing_baby_swallow", 1)

            if p4 is None:
                continue

            # ===== 5-candle =====
            # rising/falling three: long, 3 small counter candles inside range, long breakout
            mids = (p3, p2, p)
            if _bull(p4) and _long(p4) and all(_small(x) for x in mids) \
               and all(p4["low"] <= x["low"] and x["high"] <= r["high"] for x in mids) \
               and _bull(r) and _long(r) and r["close"] > p4["close"]:
                add(i, "rising_three", 1)
            if _bear(p4) and _long(p4) and all(_small(x) for x in mids) \
               and all(r["low"] <= x["low"] and x["high"] <= p4["high"] for x in mids) \
               and _bear(r) and _long(r) and r["close"] < p4["close"]:
                add(i, "falling_three", -1)

            # breakaway: long, gap, 2 small continuing, long reversal back into gap
            if _bear(p4) and _long(p4) and _gap_down(p4, p3) and _bear(p3) \
               and _small(p2) and _small(p) and _bull(r) and _long(r) \
               and r["close"] > _bot(p3):
                add(i, "breakaway_bull", 1)
            if _bull(p4) and _long(p4) and _gap_up(p4, p3) and _bull(p3) \
               and _small(p2) and _small(p) and _bear(r) and _long(r) \
               and r["close"] < _top(p3):
                add(i, "breakaway_bear", -1)

        return sig
