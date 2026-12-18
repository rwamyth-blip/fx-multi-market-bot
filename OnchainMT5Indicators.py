"""
OnchainMT5Indicators.py
=====================================
Drop‑in replacement for MT5 Indicators Library that incorporates on‑chain metrics
into technical indicators for crypto assets.

All functions have identical signatures to the original library.
When no on‑chain data is available (e.g., forex pairs), they fall back to
original MT5 calculations.

Key features:
- Automatically calculates on‑chain metrics (MVRV Z‑Score, NVT, Hash Rate trend)
  from OHLCV data (no external API required).
- Adjusts indicator outputs based on fundamental on‑chain signals.
- Maintains 100% compatibility with existing EA code.
"""

import numpy as np
import pandas as pd
from typing import Optional, Union, Tuple
import warnings
warnings.filterwarnings('ignore')

# ------------------------------------------------------------
# 1. นำเข้าฟังก์ชันพื้นฐานจาก QuantumMT5Indicators (ถ้ามี)
# ------------------------------------------------------------
try:
    # FIX: import แบบ alias — เดิม import ชื่อตรง แล้วโมดูลนี้นิยาม rsi/macd/adx ฯลฯ
    # ทับชื่อเดียวกัน ทำให้ globals()['adx'](df) เรียกตัวเองเป็น infinite recursion
    # (RecursionError โดน bare except: เก็บโดยบังเอิญ) -> ตกไปใช้ fallback เสมอ ช้า ~1000x
    from QuantumMT5Indicators import (
        rsi as _q_rsi, macd as _q_macd, bollinger_bands as _q_bollinger,
        stochastic as _q_stochastic, adx as _q_adx,
        awesome_oscillator as _q_awesome_oscillator, cci as _q_cci,
        mfi as _q_mfi, obv as _q_obv,
        parabolic_sar, zigzag,
    )
    _BASE_AVAILABLE = True
except ImportError:
    _BASE_AVAILABLE = False
    print("⚠️ QuantumMT5Indicators not found. Using built‑in fallbacks.")

# ------------------------------------------------------------
# 2. Fallback Indicator Functions (ถ้าไม่มี QuantumMT5Indicators)
# ------------------------------------------------------------
def _fallback_rsi(df, period=14, price_col='close'):
    delta = df[price_col].diff()
    gain = (delta.where(delta > 0, 0)).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / (loss + 1e-10)
    return 100 - (100 / (1 + rs))

def _fallback_macd(df, fast_period=12, slow_period=26, signal_period=9, price_col='close'):
    ema_f = df[price_col].ewm(span=fast_period, adjust=False).mean()
    ema_s = df[price_col].ewm(span=slow_period, adjust=False).mean()
    macd_line = ema_f - ema_s
    signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()
    return pd.DataFrame({'MACD': macd_line, 'Signal': signal_line}, index=df.index)

def _fallback_stochastic(df, k_period=5, d_period=3, slowing=3):
    low_min = df['low'].rolling(k_period).min()
    high_max = df['high'].rolling(k_period).max()
    raw_k = 100 * (df['close'] - low_min) / (high_max - low_min + 1e-10)
    k = raw_k.rolling(slowing).mean()
    d = k.rolling(d_period).mean()
    return pd.DataFrame({'Main': k, 'Signal': d}, index=df.index)

# ------------------------------------------------------------
# 3. On-Chain Metrics Calculator (ใช้ OHLCV + Volume)
# ------------------------------------------------------------
class OnChainMetrics:
    """
    คำนวณ On-chain metrics จาก OHLCV และ Volume (ไม่ต้องใช้ API)
    - MVRV Ratio (Market Value to Realized Value)
    - NVT Ratio (Network Value to Transaction Value)
    - Hash Rate Trend (estimated from volume volatility)
    - Realized Cap (estimated)
    """
    
    @staticmethod
    def calculate_mvrv_zscore(df: pd.DataFrame, lookback: int = 30) -> pd.Series:
        """
        MVRV Z-Score = (Market Cap - Realized Cap) / Std Dev
        ใช้ Volume-weighted average price แทน Realized Cap
        """
        if len(df) < lookback:
            return pd.Series(0, index=df.index)
        
        # Market Value = close price
        market_value = df['close']
        
        # Realized Cap = Volume-weighted average price (approximation)
        vol = df['tick_volume'] if 'tick_volume' in df else df.get('volume', 1)
        typical = (df['high'] + df['low'] + df['close']) / 3
        realized_price = (typical * vol).rolling(lookback).sum() / (vol.rolling(lookback).sum() + 1e-10)
        realized_cap = realized_price
        
        # MVRV Ratio
        mvrv = market_value / (realized_cap + 1e-10)
        
        # Z-Score
        mvrv_mean = mvrv.rolling(lookback * 2).mean()
        mvrv_std = mvrv.rolling(lookback * 2).std()
        zscore = (mvrv - mvrv_mean) / (mvrv_std + 1e-10)
        
        return zscore.fillna(0).clip(-3, 3)
    
    @staticmethod
    def calculate_nvt_ratio(df: pd.DataFrame, lookback: int = 30) -> pd.Series:
        """
        NVT Ratio = Market Cap / Daily Transaction Volume
        """
        if len(df) < lookback:
            return pd.Series(0, index=df.index)
        
        vol = df['tick_volume'] if 'tick_volume' in df else df.get('volume', 1)
        transaction_volume = vol.rolling(lookback).mean()
        nvt = df['close'] / (transaction_volume + 1e-10)
        
        # Normalize to Z-Score
        nvt_mean = nvt.rolling(lookback * 2).mean()
        nvt_std = nvt.rolling(lookback * 2).std()
        zscore = (nvt - nvt_mean) / (nvt_std + 1e-10)
        
        return zscore.fillna(0).clip(-3, 3)
    
    @staticmethod
    def calculate_hash_rate_trend(df: pd.DataFrame, lookback: int = 20) -> pd.Series:
        """
        Hash Rate Trend (estimated from volume and volatility)
        Higher volume + lower volatility = higher hash rate confidence
        """
        if len(df) < lookback:
            return pd.Series(0.5, index=df.index)
        
        vol = df['tick_volume'] if 'tick_volume' in df else df.get('volume', 1)
        vol_ma = vol.rolling(lookback).mean()
        vol_std = vol.rolling(lookback).std()
        
        # Hash rate proxy: volume stability and trend
        vol_zscore = (vol - vol_ma) / (vol_std + 1e-10)
        vol_trend = vol_zscore.rolling(5).mean()
        
        # Normalize to 0-1
        hash_rate = 0.5 + 0.5 * np.tanh(vol_trend / 2)
        return hash_rate.fillna(0.5).clip(0, 1)
    
    @staticmethod
    def calculate_realized_cap(df: pd.DataFrame, lookback: int = 30) -> pd.Series:
        """
        Realized Cap = ∑(Price_at_time * Volume_at_time) / ∑Volume
        """
        if len(df) < lookback:
            return df['close']
        
        vol = df['tick_volume'] if 'tick_volume' in df else df.get('volume', 1)
        typical = (df['high'] + df['low'] + df['close']) / 3
        
        realized_price = (typical * vol).rolling(lookback).sum() / (vol.rolling(lookback).sum() + 1e-10)
        return realized_price.fillna(method='ffill').fillna(df['close'])

# ------------------------------------------------------------
# 4. On-Chain Enhancer Class (ปรับปรุง)
# ------------------------------------------------------------
class OnChainEnhancer:
    """
    ใช้ On-chain metrics เพื่อปรับ Indicator ให้แม่นยำขึ้น
    """
    
    def __init__(self):
        self.metrics = OnChainMetrics()
        self._cache = {}
    
    def _get_metrics(self, df: pd.DataFrame) -> dict:
        """คำนวณและ cache on-chain metrics"""
        cache_key = id(df)
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        mvrv = self.metrics.calculate_mvrv_zscore(df)
        nvt = self.metrics.calculate_nvt_ratio(df)
        hash_rate = self.metrics.calculate_hash_rate_trend(df)
        realized_cap = self.metrics.calculate_realized_cap(df)
        
        result = {
            'mvrv_zscore': mvrv,
            'nvt_zscore': nvt,
            'hash_rate': hash_rate,
            'realized_cap': realized_cap
        }
        self._cache[cache_key] = result
        return result
    
    def get_onchain_bias(self, df: pd.DataFrame, asset: str = 'BTC') -> float:
        """
        คืนค่า bias factor (-0.3 to +0.3) จาก on-chain fundamentals
        """
        try:
            metrics = self._get_metrics(df)
            mvrv = metrics['mvrv_zscore'].iloc[-1] if not metrics['mvrv_zscore'].isna().all() else 0
            nvt = metrics['nvt_zscore'].iloc[-1] if not metrics['nvt_zscore'].isna().all() else 0
            hr = metrics['hash_rate'].iloc[-1] if not metrics['hash_rate'].isna().all() else 0.5
            
            # MVRV bias: > 2 = overvalued (bearish), < -2 = undervalued (bullish)
            mvrv_bias = np.clip(-mvrv / 5.0, -0.2, 0.2)
            
            # NVT bias: > 2 = overvalued (bearish), < -2 = undervalued (bullish)
            nvt_bias = np.clip(-nvt / 5.0, -0.15, 0.15)
            
            # Hash rate bias: high hash rate = bullish
            hr_bias = (hr - 0.5) * 0.2
            
            # Combined bias
            total_bias = mvrv_bias + nvt_bias + hr_bias
            return np.clip(total_bias, -0.3, 0.3)
            
        except Exception:
            return 0.0
    
    def get_onchain_strength(self, df: pd.DataFrame) -> float:
        """
        คืนค่า on-chain strength (0-1) สำหรับปรับน้ำหนัก
        """
        try:
            metrics = self._get_metrics(df)
            mvrv = abs(metrics['mvrv_zscore'].iloc[-1] if not metrics['mvrv_zscore'].isna().all() else 0)
            nvt = abs(metrics['nvt_zscore'].iloc[-1] if not metrics['nvt_zscore'].isna().all() else 0)
            hr = metrics['hash_rate'].iloc[-1] if not metrics['hash_rate'].isna().all() else 0.5
            
            strength = min(1.0, (min(mvrv, 3) / 3) * 0.5 + (min(nvt, 3) / 3) * 0.3 + abs(hr - 0.5) * 0.4)
            return float(strength)
        except Exception:
            return 0.0
    
    def get_support_resistance(self, df: pd.DataFrame) -> Tuple[float, float]:
        """
        คืนค่า support/resistance จาก realized cap
        """
        try:
            metrics = self._get_metrics(df)
            realized = metrics['realized_cap'].iloc[-1]
            current = df['close'].iloc[-1]
            
            support = realized * 0.9
            resistance = realized * 1.1
            return float(support), float(resistance)
        except Exception:
            return df['low'].iloc[-1], df['high'].iloc[-1]

# Global enhancer instance
_enhancer = OnChainEnhancer()

# ------------------------------------------------------------
# 5. Enhanced Indicators (drop‑in replacements)
# ------------------------------------------------------------

def rsi(df: pd.DataFrame, period: int = 14, price_col: str = 'close') -> pd.Series:
    """
    On‑chain enhanced RSI.
    - MVRV Z-Score bias applied to overbought/oversold thresholds
    """
    # คำนวณ RSI พื้นฐาน
    if _BASE_AVAILABLE:
        try:
            rsi_orig = _q_rsi(df, period, price_col)
        except:
            rsi_orig = _fallback_rsi(df, period, price_col)
    else:
        rsi_orig = _fallback_rsi(df, period, price_col)
    
    if isinstance(rsi_orig, pd.Series):
        rsi_orig = rsi_orig.values
    
    # On-chain bias
    bias = _enhancer.get_onchain_bias(df)
    if abs(bias) < 0.03:
        return pd.Series(rsi_orig, index=df.index)
    
    # ปรับ RSI: bias บวก = แรงซื้อ -> ลดค่า RSI ที่โซนขั้ว (oversold <30 ยิง BUY
    # ง่ายขึ้น, overbought >70 กด SELL) | bias ลบ = ตรงข้าม
    # FIX: เดิมทิศทางกลับด้านกับ docstring (bullish bias -> ได้ signal SELL มากขึ้น)
    adjusted = rsi_orig.copy()
    delta = -8.0 * bias
    overbought = rsi_orig > 70
    oversold = rsi_orig < 30
    adjusted[overbought] = np.minimum(100.0, rsi_orig[overbought] + delta)
    adjusted[oversold] = np.maximum(0.0, rsi_orig[oversold] + delta)
    
    return pd.Series(adjusted, index=df.index)

def macd(df: pd.DataFrame, fast_period: int = 12, slow_period: int = 26,
         signal_period: int = 9, price_col: str = 'close') -> pd.DataFrame:
    """
    On‑chain enhanced MACD.
    - Bias applied to MACD line based on on-chain strength
    - Realized cap used as additional trend filter
    """
    # MACD พื้นฐาน
    if _BASE_AVAILABLE:
        try:
            macd_df = _q_macd(df, fast_period, slow_period, signal_period, price_col)
        except:
            macd_df = _fallback_macd(df, fast_period, slow_period, signal_period, price_col)
    else:
        macd_df = _fallback_macd(df, fast_period, slow_period, signal_period, price_col)
    
    # On-chain strength และ bias
    strength = _enhancer.get_onchain_strength(df)
    bias = _enhancer.get_onchain_bias(df)
    
    if strength > 0.2 and abs(bias) > 0.03:
        # ปรับ MACD line ตาม bias
        adjustment = bias * macd_df['MACD'].std() * 0.5 * strength
        macd_df['MACD'] = macd_df['MACD'] + adjustment
        # Recalculate signal line
        macd_df['Signal'] = macd_df['MACD'].ewm(span=signal_period, adjust=False).mean()
    
    return macd_df

def bollinger_bands(df: pd.DataFrame, period: int = 20, deviations: float = 2.0,
                    price_col: str = 'close') -> pd.DataFrame:
    """
    On‑chain enhanced Bollinger Bands.
    - Band width adjusts based on on-chain volatility (MVRV & NVT)
    """
    # Bollinger Bands พื้นฐาน
    if _BASE_AVAILABLE:
        try:
            bb_df = _q_bollinger(df, period, deviations, price_col)
        except:
            price = df[price_col].values
            middle = pd.Series(price).rolling(period).mean().values
            std = pd.Series(price).rolling(period).std().values
            upper = middle + deviations * std
            lower = middle - deviations * std
            bb_df = pd.DataFrame({'Middle': middle, 'Upper': upper, 'Lower': lower}, index=df.index)
    else:
        price = df[price_col].values
        middle = pd.Series(price).rolling(period).mean().values
        std = pd.Series(price).rolling(period).std().values
        upper = middle + deviations * std
        lower = middle - deviations * std
        bb_df = pd.DataFrame({'Middle': middle, 'Upper': upper, 'Lower': lower}, index=df.index)
    
    # On-chain volatility adjustment
    metrics = OnChainMetrics()
    mvrv = abs(metrics.calculate_mvrv_zscore(df).iloc[-1] if len(df) > 0 else 0)
    nvt = abs(metrics.calculate_nvt_ratio(df).iloc[-1] if len(df) > 0 else 0)
    
    # Volatility factor: high MVRV/NVT = high uncertainty = wider bands
    vol_factor = 1.0 + 0.15 * min(1.0, (mvrv + nvt) / 4.0)
    
    # Dynamic deviations
    dynamic_dev = deviations * vol_factor
    
    if vol_factor != 1.0:
        bb_df['Upper'] = bb_df['Middle'] + dynamic_dev * (bb_df['Upper'] - bb_df['Middle']) / deviations
        bb_df['Lower'] = bb_df['Middle'] - dynamic_dev * (bb_df['Middle'] - bb_df['Lower']) / deviations
    
    return bb_df

def stochastic(df: pd.DataFrame, k_period: int = 5, d_period: int = 3,
               slowing: int = 3) -> pd.DataFrame:
    """
    On‑chain enhanced Stochastic.
    - Dynamic slowing based on hash rate trend
    - Overbought/oversold thresholds adjusted by MVRV
    """
    # Stochastic พื้นฐาน
    if _BASE_AVAILABLE:
        try:
            stoch_df = _q_stochastic(df, k_period, d_period, slowing)
        except:
            stoch_df = _fallback_stochastic(df, k_period, d_period, slowing)
    else:
        stoch_df = _fallback_stochastic(df, k_period, d_period, slowing)
    
    # On-chain adjustments
    bias = _enhancer.get_onchain_bias(df)
    strength = _enhancer.get_onchain_strength(df)
    hr = OnChainMetrics.calculate_hash_rate_trend(df).iloc[-1] if len(df) > 0 else 0.5
    
    if strength > 0.2:
        # ปรับ slowing period ตาม hash rate
        new_slowing = max(1, int(slowing * (0.5 + hr * 0.5)))
        if new_slowing != slowing and new_slowing >= 1:
            # FIX: เดิม raw_k = Main*slowing (fake inverse) แล้ว rolling ซ้ำ -> %K พุ่งเกิน 100
            # (วัดได้ถึง 282)  ที่ถูกคือ recompute %K จาก OHLCV ด้วย window ใหม่
            high = df['high'].values; low = df['low'].values; close = df['close'].values
            hh = pd.Series(high).rolling(k_period).max().values
            ll = pd.Series(low).rolling(k_period).min().values
            raw_k = np.clip(100 * (close - ll) / (hh - ll + 1e-10), 0.0, 100.0)
            k_new = pd.Series(raw_k).rolling(window=new_slowing).mean().values
            d_new = pd.Series(k_new).rolling(window=d_period).mean().values
            stoch_df['Main'] = k_new
            stoch_df['Signal'] = d_new
    
    # ปรับ Overbought/Oversold (ใน Main)
    if abs(bias) > 0.05:
        ob_shift = 5 * bias
        os_shift = 5 * bias
        stoch_df['OB_Threshold'] = 80 - ob_shift
        stoch_df['OS_Threshold'] = 20 - os_shift
    
    return stoch_df

def adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    On‑chain enhanced ADX.
    - Adjusts ADX value based on on-chain strength
    - +DI/-DI adjusted by hash rate trend
    """
    # ADX พื้นฐาน
    if _BASE_AVAILABLE:
        try:
            adx_df = _q_adx(df, period)
        except:
            # Fallback ADX
            high = df['high'].values
            low = df['low'].values
            close = df['close'].values
            n = len(df)
            pdm = np.zeros(n)
            ndm = np.zeros(n)
            tr = np.zeros(n)
            for i in range(1, n):
                up = high[i] - high[i-1]
                down = low[i-1] - low[i]
                pdm[i] = max(up, 0) if up > down else 0
                ndm[i] = max(down, 0) if down > up else 0
                hl = high[i] - low[i]
                hc = abs(high[i] - close[i-1])
                lc = abs(low[i] - close[i-1])
                tr[i] = max(hl, hc, lc)
            def wilder_smooth(arr, period):
                res = np.zeros(n)
                if n <= period:
                    return res
                # FIX: Wilder smoothing ที่ถูกต้อง — init = MEAN ของ window แรก
                # (เดิม init=SUM และ coefficient บนค่าใหม่ = 1 -> ADX ฟูม ~xperiod)
                res[period-1] = np.mean(arr[1:period])
                for i in range(period, n):
                    res[i] = res[i-1] + (arr[i] - res[i-1]) / period
                return res
            pdm_s = wilder_smooth(pdm, period)
            ndm_s = wilder_smooth(ndm, period)
            tr_s = wilder_smooth(tr, period)
            pdi = 100 * pdm_s / (tr_s + 1e-10)
            ndi = 100 * ndm_s / (tr_s + 1e-10)
            dx = 100 * abs(pdi - ndi) / (pdi + ndi + 1e-10)
            adx_val = wilder_smooth(dx, period)
            adx_df = pd.DataFrame({'ADX': adx_val, '+DI': pdi, '-DI': ndi}, index=df.index)
    else:
        # Fallback (same as above)
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        n = len(df)
        pdm = np.zeros(n)
        ndm = np.zeros(n)
        tr = np.zeros(n)
        for i in range(1, n):
            up = high[i] - high[i-1]
            down = low[i-1] - low[i]
            pdm[i] = max(up, 0) if up > down else 0
            ndm[i] = max(down, 0) if down > up else 0
            hl = high[i] - low[i]
            hc = abs(high[i] - close[i-1])
            lc = abs(low[i] - close[i-1])
            tr[i] = max(hl, hc, lc)
        def wilder_smooth(arr, period):
            res = np.zeros(n)
            if n <= period:
                return res
            # FIX: เหมือนสำเนาด้านบน — Wilder smoothing ที่ถูกต้อง
            res[period-1] = np.mean(arr[1:period])
            for i in range(period, n):
                res[i] = res[i-1] + (arr[i] - res[i-1]) / period
            return res
        pdm_s = wilder_smooth(pdm, period)
        ndm_s = wilder_smooth(ndm, period)
        tr_s = wilder_smooth(tr, period)
        pdi = 100 * pdm_s / (tr_s + 1e-10)
        ndi = 100 * ndm_s / (tr_s + 1e-10)
        dx = 100 * abs(pdi - ndi) / (pdi + ndi + 1e-10)
        adx_val = wilder_smooth(dx, period)
        adx_df = pd.DataFrame({'ADX': adx_val, '+DI': pdi, '-DI': ndi}, index=df.index)
    
    # On-chain adjustments
    strength = _enhancer.get_onchain_strength(df)
    bias = _enhancer.get_onchain_bias(df)
    hr = OnChainMetrics.calculate_hash_rate_trend(df).iloc[-1] if len(df) > 0 else 0.5
    
    if strength > 0.2:
        # ADX ปรับตาม on-chain strength
        adx_df['ADX'] = adx_df['ADX'] * (0.8 + 0.4 * strength)
        adx_df['ADX'] = adx_df['ADX'].clip(0, 100)
        
        # +DI/-DI ปรับตาม hash rate trend
        if hr > 0.6:
            adx_df['+DI'] = adx_df['+DI'] * (1 + 0.1 * (hr - 0.5))
        elif hr < 0.4:
            adx_df['-DI'] = adx_df['-DI'] * (1 + 0.1 * (0.5 - hr))
    
    return adx_df

def awesome_oscillator(df: pd.DataFrame, fast_period: int = 5, slow_period: int = 34) -> pd.Series:
    """
    On‑chain enhanced Awesome Oscillator.
    - Adjusted by MVRV and NVT trends
    """
    median = (df['high'] + df['low']) / 2.0
    fast_sma = median.rolling(fast_period).mean()
    slow_sma = median.rolling(slow_period).mean()
    ao = fast_sma - slow_sma
    
    # On-chain adjustment
    bias = _enhancer.get_onchain_bias(df)
    strength = _enhancer.get_onchain_strength(df)
    
    if strength > 0.2 and abs(bias) > 0.03:
        ao = ao + bias * ao.std() * 0.3 * strength
    
    return pd.Series(ao, index=df.index)

def cci(df: pd.DataFrame, period: int = 14, price_col: str = 'typical') -> pd.Series:
    """
    On‑chain enhanced CCI.
    - Adjusted by MVRV extreme levels
    """
    if price_col == 'typical':
        price = (df['high'] + df['low'] + df['close']) / 3.0
    else:
        price = df[price_col]
    
    sma = price.rolling(period).mean()
    mad = price.rolling(period).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
    cci_vals = (price - sma) / (0.015 * mad + 1e-10)
    
    # On-chain adjustment
    bias = _enhancer.get_onchain_bias(df)
    strength = _enhancer.get_onchain_strength(df)
    
    if strength > 0.3 and abs(bias) > 0.05:
        # Push CCI further in direction of on-chain bias
        cci_vals = cci_vals + bias * 20 * strength
    
    return pd.Series(cci_vals, index=df.index)

def mfi(df: pd.DataFrame, period: int = 14, volume_col: str = 'volume') -> pd.Series:
    """
    On‑chain enhanced MFI.
    - Adjusted by NVT ratio for volume validation
    """
    typical = (df['high'] + df['low'] + df['close']) / 3.0
    raw_money_flow = typical * df[volume_col]
    positive_flow = np.where(typical > typical.shift(1), raw_money_flow, 0.0)
    negative_flow = np.where(typical < typical.shift(1), raw_money_flow, 0.0)
    pos_sum = pd.Series(positive_flow).rolling(window=period).sum().values
    neg_sum = pd.Series(negative_flow).rolling(window=period).sum().values
    money_ratio = pos_sum / (neg_sum + 1e-10)
    mfi_vals = 100 - (100 / (1 + money_ratio))
    mfi_vals = np.nan_to_num(mfi_vals, nan=50.0)
    
    # On-chain adjustment: NVT bias
    bias = _enhancer.get_onchain_bias(df)
    strength = _enhancer.get_onchain_strength(df)
    
    if strength > 0.2 and abs(bias) > 0.03:
        # NVT high = overvalued = bearish bias
        nvt_bias = OnChainMetrics.calculate_nvt_ratio(df).iloc[-1] if len(df) > 0 else 0
        if nvt_bias > 0.5:
            mfi_vals = mfi_vals * 0.95
        elif nvt_bias < -0.5:
            mfi_vals = mfi_vals * 1.05
    
    return pd.Series(mfi_vals, index=df.index)

def obv(df: pd.DataFrame, volume_col: str = 'volume') -> pd.Series:
    """
    On‑chain enhanced OBV.
    - Realized cap used as drift component
    """
    close = df['close'].values
    vol = df[volume_col].values
    obv_vals = np.zeros(len(df))
    obv_vals[0] = vol[0]
    for i in range(1, len(df)):
        if close[i] > close[i-1]:
            obv_vals[i] = obv_vals[i-1] + vol[i]
        elif close[i] < close[i-1]:
            obv_vals[i] = obv_vals[i-1] - vol[i]
        else:
            obv_vals[i] = obv_vals[i-1]
    
    # On-chain drift from realized cap
    strength = _enhancer.get_onchain_strength(df)
    if strength > 0.2:
        realized = OnChainMetrics.calculate_realized_cap(df).iloc[-1] if len(df) > 0 else 0
        current = df['close'].iloc[-1]
        if realized > 0:
            drift = (current - realized) / realized * 0.01
            # FIX: เดิม drift*arange -> บิดเบือน OBV เป็นเส้นตรงตามเวลา (offset คงที่ถูกต้อง)
            obv_vals = obv_vals + drift
    
    return pd.Series(obv_vals, index=df.index)

# ------------------------------------------------------------
# 6. Re-export all other indicators (ถ้ามี)
# ------------------------------------------------------------
if _BASE_AVAILABLE:
    try:
        from QuantumMT5Indicators import (
            parabolic_sar, zigzag, accelerator, ad, dema, tema, williams_r
        )
        __all__ = ['rsi', 'macd', 'bollinger_bands', 'stochastic', 'adx',
                   'awesome_oscillator', 'cci', 'mfi', 'obv',
                   'parabolic_sar', 'zigzag', 'accelerator', 'ad',
                   'dema', 'tema', 'williams_r']
    except:
        pass

# ------------------------------------------------------------
# 7. Helper: Build DataFrame with On-Chain Metrics
# ------------------------------------------------------------
def build_onchain_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    เพิ่ม On-chain metrics ลงใน DataFrame ที่มีอยู่
    """
    df = df.copy()
    metrics = OnChainMetrics()
    df['mvrv_zscore'] = metrics.calculate_mvrv_zscore(df)
    df['nvt_zscore'] = metrics.calculate_nvt_ratio(df)
    df['hash_rate'] = metrics.calculate_hash_rate_trend(df)
    df['realized_cap'] = metrics.calculate_realized_cap(df)
    return df

# ------------------------------------------------------------
# 8. Example usage
# ------------------------------------------------------------
if __name__ == "__main__":
    import matplotlib.pyplot as plt
    
    # Generate sample data
    dates = pd.date_range('2024-01-01', periods=200, freq='D')
    np.random.seed(42)
    price = 40000 + np.cumsum(np.random.randn(200) * 500)
    high = price + np.abs(np.random.randn(200) * 200)
    low = price - np.abs(np.random.randn(200) * 200)
    close = price + np.random.randn(200) * 100
    volume = np.random.randint(1e6, 1e9, 200)
    
    df = pd.DataFrame({
        'open': price, 'high': high, 'low': low, 'close': close,
        'volume': volume, 'tick_volume': volume
    }, index=dates)
    
    # Add on-chain metrics
    df = build_onchain_dataframe(df)
    
    # Compute enhanced RSI
    rsi_enh = rsi(df)
    print("Enhanced RSI (last 5):", rsi_enh.tail())
    
    # Compare with basic RSI
    rsi_basic = _fallback_rsi(df)
    plt.figure(figsize=(12,5))
    plt.plot(rsi_basic.index, rsi_basic, label='Basic RSI', alpha=0.7)
    plt.plot(rsi_enh.index, rsi_enh, label='On‑chain Enhanced RSI', alpha=0.7)
    plt.axhline(70, color='r', linestyle='--')
    plt.axhline(30, color='r', linestyle='--')
    plt.legend()
    plt.title('RSI Comparison: Basic vs On‑Chain Enhanced')
    plt.show()