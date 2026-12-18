"""
mt5_core.py — MT5-faithful indicators
สัญญา 3 ข้อ (บังคับใช้ด้วย test):
  1. CAUSAL   : f(x[0:T])[t] == f(x[0:t])[t] เสมอ
  2. NaN-HONEST: warm-up เป็น NaN ไม่ใช่ 0/50
  3. PURE     : ไม่มี global state, ไม่เรียก engine ใด ๆ
"""
from __future__ import annotations
import numpy as np
import pandas as pd

__all__ = ['sma','ema','rma','lwma','rsi','macd','bollinger_bands','stochastic',
           'adx','atr','cci','mfi','obv','awesome_oscillator','accelerator',
           'williams_r','dema','tema','momentum','trix','parabolic_sar','zigzag']


# ------------------------------------------------------------------
# Moving averages
# ------------------------------------------------------------------
def sma(x, period):
    return pd.Series(x).rolling(period).mean()

def ema(x, period):
    return pd.Series(x).ewm(span=period, adjust=False).mean()

def _rma_np(a: np.ndarray, n: int, start: int = 0) -> np.ndarray:
    """Wilder smoothing: seed = mean(a[start:start+n]) แล้ว recursive
       out[i] = out[i-1] + (a[i]-out[i-1])/n"""
    m = len(a)
    out = np.full(m, np.nan)
    if m < start + n:
        return out
    seed = np.nanmean(a[start:start + n])
    if not np.isfinite(seed):
        return out
    out[start + n - 1] = seed
    for i in range(start + n, m):
        prev = out[i - 1]
        out[i] = prev + (a[i] - prev) / n
    return out

def rma(x, period, start=0):
    s = pd.Series(x)
    return pd.Series(_rma_np(s.to_numpy(float), period, start), index=s.index)

def lwma(x, period):
    s = pd.Series(x)
    w = np.arange(1, period + 1, dtype=float)
    return s.rolling(period).apply(lambda v: np.dot(v, w) / w.sum(), raw=True)

_MA = {'SMA': sma, 'EMA': ema, 'SMMA': rma, 'RMA': rma, 'LWMA': lwma}
def ma_on(method, x, period):
    key = str(method).upper()
    if key not in _MA:
        raise ValueError(f"ไม่รู้จัก MA method: {method}")
    return _MA[key](x, period)


# ------------------------------------------------------------------
# RSI — Wilder (ตรง MT5 iRSI) ; ตลาดนิ่ง -> 100 ตามซอร์ส MT5
# ------------------------------------------------------------------
def rsi(df, period=14, price_col='close'):
    c = df[price_col].to_numpy(float)
    n = len(c)
    out = np.full(n, np.nan)
    if n <= period:
        return pd.Series(out, index=df.index)

    d = np.diff(c)
    g = np.where(d > 0, d, 0.0)
    l = np.where(d < 0, -d, 0.0)
    ag, al = g[:period].mean(), l[:period].mean()
    out[period] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    for i in range(period, n - 1):
        ag = (ag * (period - 1) + g[i]) / period
        al = (al * (period - 1) + l[i]) / period
        out[i + 1] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    return pd.Series(out, index=df.index)


# ------------------------------------------------------------------
# MACD — signal_ma='sma' ตรง MT5 built-in / 'ema' = classic Appel
# ------------------------------------------------------------------
def macd(df, fast_period=12, slow_period=26, signal_period=9,
         price_col='close', signal_ma='sma'):
    p = df[price_col]
    line = ema(p, fast_period) - ema(p, slow_period)
    sig = ma_on(signal_ma, line, signal_period)
    return pd.DataFrame({'MACD': line.values, 'Signal': np.asarray(sig),
                         'Hist': line.values - np.asarray(sig)}, index=df.index)


# ------------------------------------------------------------------
# Bollinger — ddof=0 (population) ตาม MT5
# ------------------------------------------------------------------
def bollinger_bands(df, period=20, deviations=2.0, price_col='close'):
    p = df[price_col]
    mid = p.rolling(period).mean()
    sd = p.rolling(period).std(ddof=0)
    return pd.DataFrame({'Middle': mid, 'Upper': mid + deviations * sd,
                         'Lower': mid - deviations * sd}, index=df.index)


# ------------------------------------------------------------------
# Stochastic — MT5 = 100*SUM(C-LL)/SUM(HH-LL)  (ratio of sums)
# ------------------------------------------------------------------
def stochastic(df, k_period=5, d_period=3, slowing=3, ma_method='SMA'):
    hh = df['high'].rolling(k_period).max()
    ll = df['low'].rolling(k_period).min()
    num = (df['close'] - ll).rolling(slowing).sum()
    den = (hh - ll).rolling(slowing).sum().replace(0.0, np.nan)
    main = 100.0 * num / den
    return pd.DataFrame({'Main': main, 'Signal': ma_on(ma_method, main, d_period)},
                        index=df.index)


# ------------------------------------------------------------------
# ATR / ADX
# ------------------------------------------------------------------
def _true_range(df):
    h, l, c = df['high'], df['low'], df['close'].shift(1)
    return pd.concat([h - l, (h - c).abs(), (l - c).abs()], axis=1).max(axis=1)

def atr(df, period=14):
    tr = _true_range(df)
    return rma(tr, period, start=1)

def adx(df, period=14):
    h = df['high'].to_numpy(float); l = df['low'].to_numpy(float)
    c = df['close'].to_numpy(float); n = len(c)

    pdm = np.zeros(n); ndm = np.zeros(n); tr = np.zeros(n)
    up = h[1:] - h[:-1]
    dn = l[:-1] - l[1:]
    pdm[1:] = np.where((up > dn) & (up > 0), up, 0.0)
    ndm[1:] = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr[1:] = np.maximum.reduce([h[1:] - l[1:],
                                np.abs(h[1:] - c[:-1]),
                                np.abs(l[1:] - c[:-1])])

    ps = _rma_np(pdm, period, 1)
    ns = _rma_np(ndm, period, 1)
    ts = _rma_np(tr,  period, 1)
    with np.errstate(invalid='ignore', divide='ignore'):
        pdi = 100.0 * ps / ts
        ndi = 100.0 * ns / ts
        dx = 100.0 * np.abs(pdi - ndi) / (pdi + ndi)

    adxv = np.full(n, np.nan)
    first = period                      # dx มีค่าตั้งแต่ index=period
    if n >= first + period:
        adxv[first + period - 1] = np.nanmean(dx[first:first + period])
        for i in range(first + period, n):
            v = dx[i]
            adxv[i] = adxv[i - 1] if not np.isfinite(v) else \
                      adxv[i - 1] + (v - adxv[i - 1]) / period
    return pd.DataFrame({'ADX': adxv, '+DI': pdi, '-DI': ndi}, index=df.index)


# ------------------------------------------------------------------
# CCI / MFI / OBV / AO / AC / %R / DEMA / TEMA / Momentum / TRIX
# ------------------------------------------------------------------
def cci(df, period=14, price_col='typical'):
    p = ((df['high'] + df['low'] + df['close']) / 3.0) if price_col == 'typical' \
        else df[price_col]
    m = p.rolling(period).mean()
    mad = p.rolling(period).apply(lambda v: np.mean(np.abs(v - v.mean())), raw=True)
    return (p - m) / (0.015 * mad.replace(0.0, np.nan))

def mfi(df, period=14, volume_col='volume'):
    tp = (df['high'] + df['low'] + df['close']) / 3.0
    rmf = tp * df[volume_col]
    d = tp.diff()
    pos = rmf.where(d > 0, 0.0).rolling(period).sum()
    neg = rmf.where(d < 0, 0.0).rolling(period).sum()
    out = np.where(neg.to_numpy() == 0.0, 100.0,
                   100.0 - 100.0 / (1.0 + pos.to_numpy() / neg.replace(0, np.nan).to_numpy()))
    out = pd.Series(out, index=df.index)
    out[tp.rolling(period).count() < period] = np.nan
    return out

def obv(df, volume_col='volume'):
    sgn = np.sign(df['close'].diff().fillna(0.0))
    return (sgn * df[volume_col]).cumsum()

def awesome_oscillator(df, fast_period=5, slow_period=34):
    med = (df['high'] + df['low']) / 2.0
    return med.rolling(fast_period).mean() - med.rolling(slow_period).mean()

def accelerator(df, fast_period=5, slow_period=34):
    ao = awesome_oscillator(df, fast_period, slow_period)
    return ao - ao.rolling(fast_period).mean()

def williams_r(df, period=14):
    hh = df['high'].rolling(period).max()
    ll = df['low'].rolling(period).min()
    return -100.0 * (hh - df['close']) / (hh - ll).replace(0.0, np.nan)

def dema(df, period=14, price_col='close'):
    e1 = ema(df[price_col], period); e2 = ema(e1, period)
    return 2 * e1 - e2

def tema(df, period=14, price_col='close'):
    e1 = ema(df[price_col], period); e2 = ema(e1, period); e3 = ema(e2, period)
    return 3 * e1 - 3 * e2 + e3

def momentum(df, period=14, price_col='close'):
    """MT5 iMomentum = 100 * C[t] / C[t-n]  (ratio ไม่ใช่ผลต่าง)"""
    p = df[price_col]
    return 100.0 * p / p.shift(period)

def trix(df, period=15, price_col='close'):
    """MT5 iTriX ไม่คูณ 100"""
    e = df[price_col]
    for _ in range(3):
        e = e.ewm(span=period, adjust=False).mean()
    return e.diff() / e.shift(1)


# ------------------------------------------------------------------
# Parabolic SAR — Wilder ต้นฉบับ (invariant: SAR ไม่อยู่ในตัวแท่ง)
# ------------------------------------------------------------------
def parabolic_sar(df, step=0.02, maximum=0.2):
    h = df['high'].to_numpy(float); l = df['low'].to_numpy(float)
    n = len(h)
    out = np.full(n, np.nan)
    if n < 3:
        return pd.Series(out, index=df.index)

    long = h[1] >= h[0]
    sar = l[0] if long else h[0]
    ep  = h[1] if long else l[1]
    af  = step
    out[1] = sar

    for i in range(2, n):
        sar = sar + af * (ep - sar)
        if long:
            sar = min(sar, l[i - 1], l[i - 2])
            if l[i] < sar:                       # reverse -> short
                long, sar, ep, af = False, ep, l[i], step
            elif h[i] > ep:
                ep, af = h[i], min(af + step, maximum)
        else:
            sar = max(sar, h[i - 1], h[i - 2])
            if h[i] > sar:                       # reverse -> long
                long, sar, ep, af = True, ep, h[i], step
            elif l[i] < ep:
                ep, af = l[i], min(af + step, maximum)
        out[i] = sar
    return pd.Series(out, index=df.index)


# ------------------------------------------------------------------
# ZigZag — ต้องส่ง point ของ symbol (แก้ hardcode 1e-5)
# ------------------------------------------------------------------
def zigzag(df, depth=12, deviation=5, backstep=3, point=None):
    h = df['high'].to_numpy(float); l = df['low'].to_numpy(float)
    n = len(h)
    if point is None:                    # auto จากระดับราคา
        point = 10.0 ** (np.floor(np.log10(max(np.nanmedian(np.abs(h)), 1e-9))) - 4)
    dev = deviation * point

    out = np.full(n, np.nan)
    piv = []                             # (idx, price, +1 high / -1 low)
    for i in range(depth, n):
        w = slice(i - depth + 1, i + 1)
        if h[i] >= np.max(h[w]):
            piv.append((i, h[i], 1))
        if l[i] <= np.min(l[w]):
            piv.append((i, l[i], -1))

    last_kind, last_idx, last_price = 0, -1, np.nan
    for idx, price, kind in piv:
        if last_kind == 0:
            last_kind, last_idx, last_price = kind, idx, price
            out[idx] = price
            continue
        if kind == last_kind:                       # ต่อเนื่องทิศเดิม -> เอาสุดโต่งกว่า
            better = price > last_price if kind == 1 else price < last_price
            if better and (idx - last_idx) <= max(backstep, depth):
                out[last_idx] = np.nan
                out[idx] = price
                last_idx, last_price = idx, price
        else:                                        # กลับทิศ -> ต้องผ่าน deviation
            if abs(price - last_price) >= dev and (idx - last_idx) >= backstep:
                out[idx] = price
                last_kind, last_idx, last_price = kind, idx, price
    return pd.Series(out, index=df.index)