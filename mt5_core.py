"""
mt5_core.py — Layer 1: Pure MT5-indicator core (NO quantum anywhere)
====================================================================
สถาปัตยกรรม 2 ชั้น สำหรับ Bluesigma / MPN:

  Layer 1 (ไฟล์นี้)     : สูตร MT5 บริสุทธิ์ — deterministic, causal (ใช้ข้อมูลถึง
                          bar t เท่านั้น), ไม่มี import ของ quantum engine เด็ดขาด
                          (มี guard ตรวจใน test suite)
  Layer 2 (quantum_gate): อ่านค่า Layer 1 แล้ว "gate" เท่านั้น (สลับ/หน่วง/ยืนยัน
                          สัญญาณ) — ห้ามแตะค่า indicator โดยตรง
  Shim (QuantumMT5Indicators.py): แค่ re-export Layer 1 + Layer 2 เพื่อคง API เดิม

Design rules (ผูกกับ test suite):
  CAUSALITY : เติม bar ใหม่ท้าย df ต้องไม่เปลี่ยนค่าเก่า (prefix-stability)
  IDENTITY  : กรณีพิเศษ/ขอบเขตต้องได้ค่าตามคณิตศาสตร์ (เช่น RSI ตลาดขาขึ้น = 100)
  PARITY    : ค่า numeric == สูตรอ้างอิงที่เขียนใหม่แบบเต็มความแม่นยำ
  INVARIANT : ช่วงค่า/shape/index ถูกต้อง และ **ยอมรับ volume ทั้ง 'volume'
              และ 'tick_volume'** (แก้บั๊ก KeyError: 'tick_volume' เดิม)

ห้ามแก้สูตรในไฟล์นี้เพื่อ "ปรับผลเทรด" — ปรับที่ Layer 2 เท่านั้น
"""
from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = [
    'sma', 'ema', 'smma', 'lwma', 'ma_on_array', 'highest', 'lowest',
    'rsi', 'macd', 'bollinger_bands', 'stochastic', 'adx',
    'awesome_oscillator', 'cci', 'mfi', 'obv', 'pvt', 'parabolic_sar',
    'zigzag', 'momentum', 'trix', 'accelerator', 'ad', 'dema', 'tema',
    'williams_r', 'pick_volume_col',
]


# -------------------------------------------------------------------
# Volume column helper (รากของบั๊ก KeyError: 'tick_volume')
# -------------------------------------------------------------------
def pick_volume_col(df: pd.DataFrame, preferred: str = 'tick_volume') -> str:
    """คืนชื่อคอลัมน์ volume ที่มีอยู่จริงใน df

    MPN_EA.fetch_data() rename 'tick_volume' -> 'volume' ก่อนส่งให้ analyzers
    ทุกฟังก์ชัน volume-based ใน Layer 1 จึงต้องผ่าน helper นี้เสมอ
    """
    if preferred in df.columns:
        return preferred
    for alt in ('tick_volume', 'volume'):
        if alt in df.columns:
            return alt
    # ไม่มี volume เลย -> ใช้ ones (เทียบเท่าสูตร price-only)
    return ''


def _volume_series(df: pd.DataFrame, volume_col: str = '') -> pd.Series:
    col = volume_col or pick_volume_col(df)
    if col and col in df.columns:
        return df[col].astype(float)
    return pd.Series(1.0, index=df.index)


# -------------------------------------------------------------------
# MA primitives (ตรง MT5: SMA/EMA/SMMA/LWMA)
# -------------------------------------------------------------------
def sma(arr, period: int) -> np.ndarray:
    if period <= 0:
        return np.asarray(arr, dtype=float)
    s = pd.Series(np.asarray(arr, dtype=float))
    return s.rolling(window=period).mean().values


def ema(arr, period: int, smoothing: float = 2.0) -> np.ndarray:
    if period <= 0:
        return np.asarray(arr, dtype=float)
    s = pd.Series(np.asarray(arr, dtype=float))
    return s.ewm(span=period, adjust=False).mean().values


def smma(arr, period: int) -> np.ndarray:
    """Smoothed MA (Wilder)."""
    if period <= 0:
        return np.asarray(arr, dtype=float)
    s = pd.Series(np.asarray(arr, dtype=float))
    return s.ewm(alpha=1.0 / period, adjust=False).mean().values


def lwma(arr, period: int) -> np.ndarray:
    """Linear Weighted MA ตรง MT5 (น้ำหนัก 1..period)."""
    if period <= 0:
        return np.asarray(arr, dtype=float)
    a = np.asarray(arr, dtype=float)
    s = pd.Series(a)
    denom = period * (period + 1) / 2.0
    w = np.arange(1, period + 1, dtype=float)

    def _w(x):
        return np.sum(x * w) / denom
    return s.rolling(window=period).apply(_w, raw=True).values


def ma_on_array(method: str, arr, period: int) -> np.ndarray:
    method = method.upper()
    if method == 'SMA':
        return sma(arr, period)
    if method == 'EMA':
        return ema(arr, period)
    if method == 'SMMA':
        return smma(arr, period)
    if method == 'LWMA':
        return lwma(arr, period)
    raise ValueError(f"Unknown MA method: {method}")


def highest(array: np.ndarray, period: int, i: int) -> float:
    start = max(0, i - period + 1)
    return float(np.max(array[start:i + 1]))


def lowest(array: np.ndarray, period: int, i: int) -> float:
    start = max(0, i - period + 1)
    return float(np.min(array[start:i + 1]))


# -------------------------------------------------------------------
# Price indicators
# -------------------------------------------------------------------
def rsi(df: pd.DataFrame, period: int = 14, price_col: str = 'close') -> pd.Series:
    """RSI สูตร Wilder ตรง MT5 (warm-up = NaN, ต่างจากเดิมที่ fillna(50))."""
    delta = df[price_col].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False,
                        min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False,
                        min_periods=period).mean()
    rs = avg_gain / (avg_loss + 1e-10)
    out = 100 - (100 / (1 + rs))
    out[(gain == 0) & (loss == 0)] = 50.0  # ตลาดนิ่งสนิท = 50
    out = out.where(np.isfinite(out))
    return pd.Series(out, index=df.index, name='rsi')


def macd(df: pd.DataFrame, fast_period: int = 12, slow_period: int = 26,
         signal_period: int = 9, price_col: str = 'close') -> pd.DataFrame:
    """MACD มาตรฐาน: signal = EMA ของ MACD line (ตรง MT5)."""
    price = df[price_col].astype(float)
    macd_line = pd.Series(
        ema(price.values, fast_period) - ema(price.values, slow_period),
        index=df.index)
    signal_line = pd.Series(
        ema(macd_line.values, signal_period), index=df.index)
    return pd.DataFrame({'MACD': macd_line, 'Signal': signal_line},
                        index=df.index)


def bollinger_bands(df: pd.DataFrame, period: int = 20, deviations: float = 2.0,
                    price_col: str = 'close') -> pd.DataFrame:
    price = df[price_col].astype(float)
    middle = pd.Series(sma(price.values, period), index=df.index)
    std = price.rolling(window=period).std(ddof=0)
    upper = middle + deviations * std
    lower = middle - deviations * std
    return pd.DataFrame({'Middle': middle, 'Upper': upper, 'Lower': lower},
                        index=df.index)


def stochastic(df: pd.DataFrame, k_period: int = 5, d_period: int = 3,
               slowing: int = 3) -> pd.DataFrame:
    """Stochastic ตรง MT5: %K = SMA(slowing) ของ raw %K, %D = SMA(d) ของ %K."""
    high = df['high'].astype(float)
    low = df['low'].astype(float)
    close = df['close'].astype(float)
    hh = high.rolling(window=k_period).max()
    ll = low.rolling(window=k_period).min()
    rng = (hh - ll).replace(0.0, np.nan)
    raw_k = (100.0 * (close - ll) / rng).fillna(50.0)
    k = raw_k.rolling(window=slowing).mean()
    d = k.rolling(window=d_period).mean()
    return pd.DataFrame({'Main': k, 'Signal': d}, index=df.index)


def adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """ADX สูตร Wilder ตรง MT5: init = mean ของ window แรก (ไม่ใช่ sum)."""
    high = df['high'].astype(float).values
    low = df['low'].astype(float).values
    close = df['close'].astype(float).values
    n = len(df)
    pdm = np.zeros(n)
    ndm = np.zeros(n)
    tr = np.zeros(n)
    for i in range(1, n):
        up = high[i] - high[i - 1]
        down = low[i - 1] - low[i]
        pdm[i] = max(up, 0.0) if up > down else 0.0
        ndm[i] = max(down, 0.0) if down > up else 0.0
        hl = high[i] - low[i]
        hc = abs(high[i] - close[i - 1])
        lc = abs(low[i] - close[i - 1])
        tr[i] = max(hl, hc, lc)
    idx = df.index

    def _wilder(arr: np.ndarray) -> np.ndarray:
        res = np.full(n, np.nan)
        if n <= period:
            return res
        res[period - 1] = np.mean(arr[1:period])
        for i in range(period, n):
            res[i] = res[i - 1] + (arr[i] - res[i - 1]) / period
        return res

    pdm_s = _wilder(pdm)
    ndm_s = _wilder(ndm)
    tr_s = _wilder(tr)
    pdi = 100 * pdm_s / (tr_s + 1e-10)
    ndi = 100 * ndm_s / (tr_s + 1e-10)
    dx = 100 * np.abs(pdi - ndi) / (pdi + ndi + 1e-10)
    adx_val = np.full(n, np.nan)
    if n > 2 * period - 1:
        start = 2 * period - 1
        adx_val[start - 1] = np.nanmean(dx[period - 1:start])
        for i in range(start, n):
            adx_val[i] = (adx_val[i - 1] * (period - 1) + dx[i]) / period
    return pd.DataFrame({'ADX': adx_val, '+DI': pdi, '-DI': ndi}, index=idx)


def awesome_oscillator(df: pd.DataFrame, fast_period: int = 5,
                       slow_period: int = 34) -> pd.Series:
    median = ((df['high'] + df['low']) / 2.0).values
    ao = sma(median, fast_period) - sma(median, slow_period)
    return pd.Series(ao, index=df.index, name='ao')


def cci(df: pd.DataFrame, period: int = 14, price_col: str = 'typical') -> pd.Series:
    if price_col == 'typical':
        price = (df['high'] + df['low'] + df['close']) / 3.0
    else:
        price = df[price_col].astype(float)
    p = price.values
    n = len(p)
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        w = p[i - period + 1:i + 1]
        sma_p = w.mean()
        mad = np.mean(np.abs(w - sma_p))
        out[i] = 0.0 if mad == 0 else (p[i] - sma_p) / (0.015 * mad)
    return pd.Series(out, index=df.index, name='cci')


def mfi(df: pd.DataFrame, period: int = 14, volume_col: str = '') -> pd.Series:
    """MFI — ผ่าน pick_volume_col จึงกินทั้ง 'volume' และ 'tick_volume'."""
    typical = (df['high'] + df['low'] + df['close']) / 3.0
    vol = _volume_series(df, volume_col)
    raw = typical * vol
    up = typical > typical.shift(1)
    down = typical < typical.shift(1)
    pos = raw.where(up, 0.0)
    neg = raw.where(down, 0.0)
    pos_sum = pos.rolling(window=period).sum()
    neg_sum = neg.rolling(window=period).sum()
    out = 100 - (100 / (1 + pos_sum / (neg_sum + 1e-10)))
    out = out.where((pos_sum + neg_sum) > 0).fillna(50.0)
    return pd.Series(out, index=df.index, name='mfi')


def obv(df: pd.DataFrame, volume_col: str = '') -> pd.Series:
    """OBV บริสุทธิ์ (ไม่มี drift/annealing อีกต่อไป)."""
    close = df['close'].astype(float).values
    vol = _volume_series(df, volume_col).values
    sign = np.sign(np.diff(close, prepend=np.nan))
    sign[0] = 0.0
    vals = np.cumsum(sign * vol)
    return pd.Series(vals, index=df.index, name='obv')


def pvt(df: pd.DataFrame, volume_col: str = '') -> pd.Series:
    """Price Volume Trend — เพิ่มให้ .PVT ได้สูตรจริง (เดิม alias ของ OBV)."""
    close = df['close'].astype(float)
    vol = _volume_series(df, volume_col)
    delta = close.diff().fillna(0.0)
    prev = close.shift(1).replace(0.0, np.nan).fillna(close)
    frac = (delta / prev).fillna(0.0)
    vals = (frac * vol).cumsum()
    return pd.Series(vals, index=df.index, name='pvt')


def parabolic_sar(df: pd.DataFrame, step: float = 0.02,
                  maximum: float = 0.2) -> pd.Series:
    """PSAR มาตรฐาน (Wilder)."""
    high = df['high'].astype(float).values
    low = df['low'].astype(float).values
    n = len(df)
    sar = np.full(n, np.nan)
    if n < 2:
        return pd.Series(sar, index=df.index)
    long_trend = low[1] > low[0]
    sar[0] = low[0] if long_trend else high[0]
    ep = low[0] if long_trend else high[0]
    af = step
    for i in range(1, n):
        sar[i] = sar[i - 1] + af * (ep - sar[i - 1])
        if long_trend:
            sar[i] = min(sar[i], low[i - 1], low[i - 2] if i >= 2 else low[i - 1])
            if low[i] < sar[i]:
                long_trend = False
                sar[i] = ep
                ep = low[i]
                af = step
            else:
                if high[i] > ep:
                    ep = high[i]
                    af = min(maximum, af + step)
        else:
            sar[i] = max(sar[i], high[i - 1], high[i - 2] if i >= 2 else high[i - 1])
            if high[i] > sar[i]:
                long_trend = True
                sar[i] = ep
                ep = high[i]
                af = step
            else:
                if low[i] < ep:
                    ep = low[i]
                    af = min(maximum, af + step)
    return pd.Series(sar, index=df.index, name='sar')


def zigzag(df: pd.DataFrame, depth: int = 12, deviation: int = 5,
           backstep: int = 3) -> pd.Series:
    """ZigZag แบบ MT5: ค่า pivot (ราคา) ที่จุดกลับตัว, ช่วงอื่น = NaN.

    Deterministic และ causal ในความหมายว่า pivot ที่ประกาศแล้ว (เมื่อ
    deviation ถูกยืนยันด้วย bars ถัด ๆ ไป) ไม่ถูกเขียนทับ
    """
    high = df['high'].astype(float).values
    low = df['low'].astype(float).values
    n = len(df)
    out = np.full(n, np.nan)
    if n < depth + 2:
        return pd.Series(out, index=df.index)
    dev = deviation * 1e-2  # MT5 deviation เป็น "จุด" — แปลงเป็นสัดส่วนราคา
    direction = 0
    last_pivot = 0
    last_price = high[0] if True else low[0]
    for i in range(1, n):
        if direction >= 0:
            # อยู่ช่วงหาจุด high หรือยังไม่กำหนดทิศ
            if high[i] > last_price or direction == 0:
                if high[i] >= last_price:
                    last_price = high[i]
                    last_pivot = i
                    direction = 1
            if low[i] < last_price * (1 - dev) and direction == 1:
                out[last_pivot] = last_price
                direction = -1
                last_price = low[i]
                last_pivot = i
        if direction <= 0:
            if low[i] < last_price or direction == 0:
                if low[i] <= last_price:
                    last_price = low[i]
                    last_pivot = i
                    direction = -1
            if high[i] > last_price * (1 + dev) and direction == -1:
                out[last_pivot] = last_price
                direction = 1
                last_price = high[i]
                last_pivot = i
    out[last_pivot] = last_price  # pivot สุดท้าย (ยังไม่ยืนยัน)
    return pd.Series(out, index=df.index, name='zigzag')


# -------------------------------------------------------------------
# Momentum / misc
# -------------------------------------------------------------------
def momentum(df: pd.DataFrame, period: int = 14) -> pd.Series:
    return df['close'].astype(float) - df['close'].astype(float).shift(period)


def trix(df: pd.DataFrame, period: int = 15) -> pd.Series:
    e1 = df['close'].astype(float).ewm(span=period, adjust=False).mean()
    e2 = e1.ewm(span=period, adjust=False).mean()
    e3 = e2.ewm(span=period, adjust=False).mean()
    prev = e3.shift(1)
    return pd.Series((e3 - prev) / (prev.abs() + 1e-10) * 100.0,
                     index=df.index, name='trix')


def accelerator(df: pd.DataFrame, fast_period: int = 5,
                slow_period: int = 34) -> pd.Series:
    ao = awesome_oscillator(df, fast_period, slow_period).values
    ac = ao - sma(ao, fast_period)
    return pd.Series(ac, index=df.index, name='ac')


def ad(df: pd.DataFrame, volume_col: str = '') -> pd.Series:
    high = df['high'].astype(float).values
    low = df['low'].astype(float).values
    close = df['close'].astype(float).values
    vol = _volume_series(df, volume_col).values
    rng = high - low
    mfm = np.where(rng > 0, ((close - low) - (high - close)) / np.where(rng > 0, rng, 1.0), 0.0)
    vals = np.cumsum(mfm * vol)
    return pd.Series(vals, index=df.index, name='ad')


def dema(df: pd.DataFrame, period: int = 14, price_col: str = 'close') -> pd.Series:
    p = df[price_col].astype(float).values
    e1 = ema(p, period)
    e2 = ema(e1, period)
    return pd.Series(2 * e1 - e2, index=df.index, name='dema')


def tema(df: pd.DataFrame, period: int = 14, price_col: str = 'close') -> pd.Series:
    p = df[price_col].astype(float).values
    e1 = ema(p, period)
    e2 = ema(e1, period)
    e3 = ema(e2, period)
    return pd.Series(3 * e1 - 3 * e2 + e3, index=df.index, name='tema')


def williams_r(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df['high'].astype(float).rolling(period).max()
    low = df['low'].astype(float).rolling(period).min()
    rng = (high - low).replace(0.0, np.nan)
    out = -(high - df['close'].astype(float)) / rng * 100.0
    return pd.Series(out, index=df.index, name='willr')
