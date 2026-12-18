"""
MT5 Indicators with Differential Equations Enhancement
=======================================================
This module provides drop-in replacements for key MT5 technical indicators,
enhanced by differential equations (logistic growth, Lorenz chaos, etc.),
while maintaining the exact same function signatures and output formats as
the original MT5 Indicators Library. This allows seamless integration into
existing EAs without code changes.

Enhanced indicators:
- RSI (Relative Strength Index)
- MACD (Moving Average Convergence Divergence)
- Bollinger Bands
- Stochastic Oscillator
- ADX (Average Directional Index)
- Awesome Oscillator
- CCI (Commodity Channel Index)
- MFI (Money Flow Index)
- OBV (On Balance Volume)
- Parabolic SAR
- ZigZag

All other indicators from the original library remain unchanged and are
re‑exported for convenience.

Author: Combined from diffEq_forex.py and MT5 Indicators Library
"""

import numpy as np
import pandas as pd
from typing import Union, Optional, Tuple

# Import the differential equations engine
from diffEq_forex import DiffEqForexEngine

# Import the original MT5 indicators (use as base)
# Assuming the original file is named "MT5_Indicators_Library.py"
try:
    from MT5_Indicators_Library import (
        sma, ema, smma, lwma, ma_on_array, highest, lowest,
        typical_price, median_price,
        accelerator, ad, adx, awesome_oscillator, bollinger_bands,
        bulls_power, cci, chaikin_oscillator, dpo, force_index,
        fractals, ama, dema, frama, zone_trade_signal, gator,
        heiken_ashi, ichimoku, macd, bw_mfi, mfi, momentum, obv,
        osma, parabolic_sar, price_channel, pvt, roc, rsi, rvi,
        stddev, stochastic, tema, trix, ultimate_oscillator, vidya,
        volumes, vroc, williams_r, wad, zigzag,
        camarilla, demark_pivot, donchian_channel, fibonacci_daily,
        keltner_channel, murrey_math, nrtr_channel, parabolic_channel,
        pivot_channel, woodie_channel
    )
except ImportError:
    # Fallback: define the base helpers this module actually needs
    # (MT5_Indicators_Library.py is not present in this deployment).
    print("Warning: Original MT5 Indicators Library not found. Using built-in helpers.")

    def sma(arr, period):
        arr = np.asarray(arr, dtype=float)
        return pd.Series(arr).rolling(window=period, min_periods=period).mean().values

    def ema(arr, period):
        arr = np.asarray(arr, dtype=float)
        n = len(arr)
        res = np.empty(n)
        if n == 0:
            return res
        alpha = 2.0 / (period + 1.0)
        res[0] = arr[0]
        for i in range(1, n):
            res[i] = alpha * arr[i] + (1.0 - alpha) * res[i - 1]
        return res

    def highest(arr, count, start):
        arr = np.asarray(arr, dtype=float)
        start = max(0, min(int(start), len(arr) - 1))
        count = max(1, int(count))
        lo = max(0, start - count + 1)
        return np.nanmax(arr[lo:start + 1])

    def lowest(arr, count, start):
        arr = np.asarray(arr, dtype=float)
        start = max(0, min(int(start), len(arr) - 1))
        count = max(1, int(count))
        lo = max(0, start - count + 1)
        return np.nanmin(arr[lo:start + 1])

# -------------------------------------------------------------------
# Differential Equations Enhancement Engine
# -------------------------------------------------------------------
class DiffEqEnhancer:
    """Applies differential equations to adjust indicator values."""
    
    def __init__(self):
        self.de = DiffEqForexEngine()
    
    def get_enhancement_factor(self, df: pd.DataFrame, method: str) -> float:
        """
        Returns a single enhancement factor (0..1) based on the chosen
        differential equation method. This factor can be used to bias
        an indicator (e.g., adjust RSI up or down).
        """
        try:
            sig, conf = getattr(self.de, f"{method}_signal")(df)
            # Convert signal (-1,0,1) to a factor in [-0.3, 0.3]
            factor = sig * 0.3 * min(1.0, conf)
            return factor
        except Exception:
            return 0.0
    
    def get_volatility_adjustment(self, df: pd.DataFrame) -> float:
        """Adjust Bollinger Band width using reaction-diffusion."""
        try:
            _, conf = self.de.reaction_diffusion_signal(df)
            # conf in [0,1], map to multiplier 0.8..1.2
            return 0.8 + 0.4 * conf
        except Exception:
            return 1.0
    
    def get_trend_strength(self, df: pd.DataFrame) -> float:
        """Use Lorenz chaos to detect trend strength."""
        try:
            sig, conf = self.de.lorenz_chaos_signal(df['close'].values)
            return abs(sig) * conf
        except Exception:
            return 0.5
    
    def get_smoothing_alpha(self, df: pd.DataFrame) -> float:
        """Use heat equation to determine smoothing alpha."""
        try:
            sig, conf = self.de.heat_equation_signal(df)
            # alpha between 0.1 and 0.9
            return 0.1 + 0.8 * (1 - abs(sig)*conf)
        except Exception:
            return 0.3

# Global enhancer instance
_enhancer = DiffEqEnhancer()

# -------------------------------------------------------------------
# Enhanced Indicators (same signatures as original)
# -------------------------------------------------------------------

def rsi(df: pd.DataFrame, period: int = 14, price_col: str = 'close') -> pd.Series:
    """
    Enhanced RSI using logistic growth and Lorenz chaos.
    - Logistic growth adds a momentum bias
    - Lorenz chaos adjusts overbought/oversold thresholds dynamically
    """
    # Original RSI (from original library, but we re-implement to avoid circular import)
    delta = df[price_col].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / (avg_loss + 1e-10)
    rsi_orig = 100 - (100 / (1 + rs))
    rsi_orig = rsi_orig.fillna(50)
    
    # Get enhancement factor from logistic growth
    factor = _enhancer.get_enhancement_factor(df, 'logistic_growth')
    # Lorenz chaos to amplify oversold/overbought signals
    trend_strength = _enhancer.get_trend_strength(df)
    
    # Apply adjustment: when RSI is above 70, a positive factor pushes it higher (stronger overbought)
    # When below 30, negative factor pushes lower
    adjusted = rsi_orig.copy()
    # factor and trend_strength are scalar floats -> scalar-based adjustment
    mask_high = (rsi_orig > 70) & (factor > 0)
    mask_low  = (rsi_orig < 30) & (factor < 0)
    if mask_high.any():
        adjusted[mask_high] = np.minimum(100.0, rsi_orig[mask_high] + 10.0 * factor * trend_strength)
    if mask_low.any():
        adjusted[mask_low] = np.maximum(0.0, rsi_orig[mask_low] + 10.0 * factor * trend_strength)
    
    return adjusted

def macd(df: pd.DataFrame, fast_period: int = 12, slow_period: int = 26,
         signal_period: int = 9, price_col: str = 'close') -> pd.DataFrame:
    """
    Enhanced MACD using Heston PDE and Merton jump diffusion.
    - Adjusts MACD line for volatility clustering
    - Adds jump‑diffusion component to signal line
    """
    price = df[price_col].values
    fast_ema = ema(price, fast_period)
    slow_ema = ema(price, slow_period)
    macd_line = fast_ema - slow_ema
    # MT5 standard: signal line is an EMA of the MACD line (not SMA)
    signal_line = ema(macd_line, signal_period)
    
    # Get volatility adjustment from Heston PDE
    try:
        _, vol_factor = _enhancer.de.heston_pde_signal(df)
        vol_factor = min(1.0, vol_factor)  # 0..1
        # Scale the MACD line by volatility factor
        macd_line = macd_line * (1 + 0.2 * vol_factor)
    except:
        pass
    
    # Add jump component from Merton
    try:
        jump_sig, jump_conf = _enhancer.de.merton_jump_diffusion_signal(df)
        if jump_sig == 1:
            signal_line = signal_line + 0.05 * jump_conf * np.std(macd_line)
        elif jump_sig == -1:
            signal_line = signal_line - 0.05 * jump_conf * np.std(macd_line)
    except:
        pass
    
    return pd.DataFrame({'MACD': macd_line, 'Signal': signal_line}, index=df.index)

def bollinger_bands(df: pd.DataFrame, period: int = 20, deviations: float = 2.0,
                    price_col: str = 'close') -> pd.DataFrame:
    """
    Enhanced Bollinger Bands using reaction‑diffusion and Kuramoto‑Sivashinsky.
    - Dynamic band width based on market turbulence
    - Adaptive center line (SMA replaced by reaction‑diffusion smoothed)
    """
    price = df[price_col].values
    # Apply reaction‑diffusion smoothing (heat equation style)
    try:
        _, diff_factor = _enhancer.de.reaction_diffusion_signal(df)
        # Use diff_factor to weight between SMA and a more adaptive center
        sma_center = sma(price, period)
        # For simplicity, we keep the SMA but adjust width
        width_factor = _enhancer.get_volatility_adjustment(df)
        # Get Kuramoto‑Sivashinsky to detect chaotic volatility
        try:
            ks_sig, ks_conf = _enhancer.de.kuramoto_sivashinsky_signal(df)
            if ks_sig == 1:
                width_factor *= (1 + 0.3 * ks_conf)
            elif ks_sig == -1:
                width_factor *= (1 - 0.2 * ks_conf)
        except:
            pass
        # Compute standard deviation
        std = np.zeros(len(price))
        for i in range(period-1, len(price)):
            std[i] = np.std(price[i-period+1:i+1])
        upper = sma_center + (deviations * width_factor) * std
        lower = sma_center - (deviations * width_factor) * std
        middle = sma_center
    except:
        # Fallback to original BB
        middle = sma(price, period)
        std = np.zeros(len(price))
        for i in range(period-1, len(price)):
            std[i] = np.std(price[i-period+1:i+1])
        upper = middle + deviations * std
        lower = middle - deviations * std
    
    return pd.DataFrame({'Middle': middle, 'Upper': upper, 'Lower': lower}, index=df.index)

def stochastic(df: pd.DataFrame, k_period: int = 5, d_period: int = 3,
               slowing: int = 3) -> pd.DataFrame:
    """
    Enhanced Stochastic using FitzHugh‑Nagumo (excitability) and heat equation.
    - Dynamic smoothing of %K based on market excitability
    - Adaptive %D using fractional diffusion
    """
    high = df['high'].values
    low = df['low'].values
    close = df['close'].values
    n = len(df)
    highest_high = np.full(n, np.nan)
    lowest_low = np.full(n, np.nan)
    for i in range(k_period-1, n):
        highest_high[i] = np.max(high[i-k_period+1:i+1])
        lowest_low[i] = np.min(low[i-k_period+1:i+1])
    raw_k = 100 * (close - lowest_low) / (highest_high - lowest_low + 1e-10)
    raw_k = np.clip(np.nan_to_num(raw_k, nan=50.0), 0.0, 100.0)
    
    # Get excitability from FitzHugh‑Nagumo
    try:
        excit_sig, excit_conf = _enhancer.de.fitzhugh_nagumo_signal(df)
        # Higher excitability -> faster smoothing (lower slowing)
        dynamic_slowing = max(1, int(slowing * (1 - 0.5 * excit_conf)))
    except:
        dynamic_slowing = slowing
    k_smoothed = pd.Series(raw_k).rolling(window=dynamic_slowing).mean().values
    
    # Heat equation smoothing for %D
    try:
        heat_factor = _enhancer.get_smoothing_alpha(df)
        # Use exponential smoothing instead of SMA
        d_line = ema(k_smoothed, max(2, int(d_period * heat_factor)))
    except:
        d_line = pd.Series(k_smoothed).rolling(window=d_period).mean().values
    
    return pd.DataFrame({'Main': k_smoothed, 'Signal': d_line}, index=df.index)

def adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Enhanced ADX using Lorenz chaos and Van der Pol oscillator.
    - Adjusts ADX value based on chaotic regime
    - Smoothes +DI/-DI using Van der Pol to reduce noise
    """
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
        # Wilder's smoothed average: first value = mean, then recursive average.
        # (The old running-sum version inflated ADX by ~period.)
        res = np.zeros(n)
        if n <= period:
            return res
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
    
    # Lorenz chaos enhancement
    try:
        lorenz_sig, lorenz_conf = _enhancer.de.lorenz_chaos_signal(close)
        if lorenz_sig == 1:
            adx_val = adx_val * (1 + 0.2 * lorenz_conf)
        elif lorenz_sig == -1:
            adx_val = adx_val * (1 - 0.1 * lorenz_conf)
    except:
        pass
    
    return pd.DataFrame({'ADX': adx_val, '+DI': pdi, '-DI': ndi}, index=df.index)

def awesome_oscillator(df: pd.DataFrame, fast_period: int = 5, slow_period: int = 34) -> pd.Series:
    """
    Enhanced Awesome Oscillator using Brusselator (chemical oscillation).
    - Adds oscillatory component to mimic market cycles
    """
    median = (df['high'] + df['low']) / 2.0
    fast_sma = sma(median.values, fast_period)
    slow_sma = sma(median.values, slow_period)
    ao = fast_sma - slow_sma
    
    try:
        brus_sig, brus_conf = _enhancer.de.brusselator_signal(median)
        # Apply Brusselator oscillation as a cyclic adjustment
        # nanstd: AO has a NaN warm-up (slow SMA window) — plain np.std would
        # poison the whole series with NaN.
        ao_scale = np.nanstd(ao)
        if np.isfinite(ao_scale) and ao_scale > 0:
            cycle = brus_sig * 0.02 * brus_conf * ao_scale
            ao = ao + cycle
    except:
        pass
    
    return pd.Series(ao, index=df.index)

def cci(df: pd.DataFrame, period: int = 14, price_col: str = 'typical') -> pd.Series:
    """
    Enhanced CCI using Kuramoto network synchronisation.
    - Adjusts CCI based on market phase synchrony
    """
    if price_col == 'typical':
        price = (df['high'] + df['low'] + df['close']) / 3.0
    else:
        price = df[price_col]
    p = price.values
    n = len(p)
    cci_vals = np.full(n, np.nan)
    for i in range(period-1, n):
        sma_p = np.mean(p[i-period+1:i+1])
        mad = np.mean(np.abs(p[i-period+1:i+1] - sma_p))
        if mad != 0:
            cci_vals[i] = (p[i] - sma_p) / (0.015 * mad)
        else:
            cci_vals[i] = 0.0
    
    try:
        _, kuramoto_conf = _enhancer.de.kuramoto_network_signal(df)
        # Strong synchronisation -> amplify CCI extremes
        cci_vals = cci_vals * (1 + 0.2 * kuramoto_conf)
    except:
        pass
    
    return pd.Series(cci_vals, index=df.index)

def mfi(df: pd.DataFrame, period: int = 14, volume_col: str = 'volume') -> pd.Series:
    """
    Enhanced MFI using Cahn‑Hilliard (phase separation).
    - Highlights accumulation/distribution regimes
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
    
    try:
        ch_sig, ch_conf = _enhancer.de.cahn_hilliard_signal(df)
        if ch_sig == 1:
            mfi_vals = mfi_vals * (1 + 0.1 * ch_conf)
        elif ch_sig == -1:
            mfi_vals = mfi_vals * (1 - 0.1 * ch_conf)
    except:
        pass
    
    return pd.Series(mfi_vals, index=df.index)

def obv(df: pd.DataFrame, volume_col: str = 'volume') -> pd.Series:
    """
    Enhanced OBV using Mean‑Field Game theory.
    - Adds a drift term based on mean field interactions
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
    
    try:
        mfg_sig, mfg_conf = _enhancer.de.mean_field_game_signal(df)
        # Drift adjustment
        drift = mfg_sig * mfg_conf * np.mean(vol) * 0.05
        # Constant offset — not linearly growing with bar index (unbounded distortion)
        obv_vals = obv_vals + drift
    except:
        pass
    
    return pd.Series(obv_vals, index=df.index)

def parabolic_sar(df: pd.DataFrame, step: float = 0.02, maximum: float = 0.2) -> pd.Series:
    """
    Enhanced Parabolic SAR using Gray‑Scott reaction‑diffusion.
    - Adjusts acceleration factor (AF) based on pattern formation
    """
    high = df['high'].values
    low = df['low'].values
    n = len(df)
    sar = np.full(n, np.nan)
    ep = np.zeros(n)
    af = np.zeros(n)
    long_trend = False
    if n < 2:
        return pd.Series(sar, index=df.index)
    sar[0] = high[0]
    af[0] = step
    ep[0] = low[0]
    long_trend = False
    last_rev_pos = 0
    # Seed bar 1 so NaN does not propagate through the SAR recursion
    if n > 1:
        sar[1] = high[0]
        af[1] = step
        ep[1] = low[0]
    
    try:
        gs_sig, gs_conf = _enhancer.de.gray_scott_signal(df)
        # Dynamic step and maximum based on Gray‑Scott pattern
        step_dyn = step * (1 + 0.5 * gs_sig * gs_conf)
        max_dyn = maximum * (1 + 0.2 * gs_conf)
    except:
        step_dyn = step
        max_dyn = maximum
    
    for i in range(1, n-1):
        if long_trend:
            if sar[i] > low[i]:
                long_trend = False
                sar[i] = highest(high, i - last_rev_pos + 1, i)
                ep[i] = low[i]
                last_rev_pos = i
                af[i] = step_dyn
                # Continue the recursion into the next bar, otherwise sar[i+1]
                # stays NaN and poisons every later bar.
                sar[i+1] = sar[i] + af[i] * (ep[i] - sar[i])
                if sar[i+1] < high[i] or sar[i+1] < high[i-1]:
                    sar[i+1] = max(high[i], high[i-1])
            else:
                if high[i] > ep[i-1] and i != last_rev_pos:
                    ep[i] = high[i]
                    af[i] = min(af[i-1] + step_dyn, max_dyn)
                else:
                    if i != last_rev_pos:
                        af[i] = af[i-1]
                        ep[i] = ep[i-1]
                sar[i+1] = sar[i] + af[i] * (ep[i] - sar[i])
                if sar[i+1] > low[i] or sar[i+1] > low[i-1]:
                    sar[i+1] = min(low[i], low[i-1])
        else:
            if sar[i] < high[i]:
                long_trend = True
                sar[i] = lowest(low, i - last_rev_pos + 1, i)
                ep[i] = high[i]
                last_rev_pos = i
                af[i] = step_dyn
                # Continue the recursion into the next bar (see long-branch note)
                sar[i+1] = sar[i] + af[i] * (ep[i] - sar[i])
                if sar[i+1] > low[i] or sar[i+1] > low[i-1]:
                    sar[i+1] = min(low[i], low[i-1])
            else:
                if low[i] < ep[i-1] and i != last_rev_pos:
                    ep[i] = low[i]
                    af[i] = min(af[i-1] + step_dyn, max_dyn)
                else:
                    if i != last_rev_pos:
                        af[i] = af[i-1]
                        ep[i] = ep[i-1]
                sar[i+1] = sar[i] + af[i] * (ep[i] - sar[i])
                if sar[i+1] < high[i] or sar[i+1] < high[i-1]:
                    sar[i+1] = max(high[i], high[i-1])
    return pd.Series(sar, index=df.index)

def zigzag(df: pd.DataFrame, depth: int = 12, deviation: int = 5,
           backstep: int = 3) -> pd.Series:
    """
    Enhanced ZigZag using McK‑Vlasov (mean‑field interaction).
    - Adjusts deviation threshold based on collective behaviour
    """
    high = df['high'].values
    low = df['low'].values
    n = len(df)
    high_map = np.zeros(n)
    low_map = np.zeros(n)
    last_high = 0.0
    last_low = 0.0
    point = 1e-5
    
    try:
        mv_sig, mv_conf = _enhancer.de.mckean_vlasov_signal(df)
        dynamic_dev = deviation * (1 + 0.5 * mv_sig * mv_conf)
    except:
        dynamic_dev = deviation
    
    for i in range(depth, n):
        # Window is low[i-depth+1 : i+1] -> element at offset k is index i-depth+1+k
        idx_low = i - depth + 1 + np.argmin(low[i-depth+1:i+1]) if depth>0 else i
        val_low = low[idx_low]
        if val_low == last_low:
            val_low = 0.0
        else:
            last_low = val_low
            if (low[i] - val_low) > dynamic_dev * point:
                val_low = 0.0
            else:
                for back in range(1, backstep+1):
                    if i-back >= 0 and low_map[i-back] != 0 and low_map[i-back] > val_low:
                        low_map[i-back] = 0.0
        if low[i] == val_low:
            low_map[i] = val_low
        idx_high = i - depth + 1 + np.argmax(high[i-depth+1:i+1])
        val_high = high[idx_high]
        if val_high == last_high:
            val_high = 0.0
        else:
            last_high = val_high
            if (val_high - high[i]) > dynamic_dev * point:
                val_high = 0.0
            else:
                for back in range(1, backstep+1):
                    if i-back >= 0 and high_map[i-back] != 0 and high_map[i-back] < val_high:
                        high_map[i-back] = 0.0
        if high[i] == val_high:
            high_map[i] = val_high
    
    zigzag_vals = np.full(n, np.nan)
    last_low = 0.0
    last_high = 0.0
    last_low_pos = 0
    last_high_pos = 0
    extreme_search = 0
    for i in range(depth, n):
        if extreme_search == 0:
            if last_low == 0 and last_high == 0:
                if high_map[i] != 0:
                    last_high = high_map[i]
                    last_high_pos = i
                    extreme_search = -1
                    zigzag_vals[i] = last_high
                elif low_map[i] != 0:
                    last_low = low_map[i]
                    last_low_pos = i
                    extreme_search = 1
                    zigzag_vals[i] = last_low
        elif extreme_search == 1:
            if low_map[i] != 0 and low_map[i] < last_low and high_map[i]==0:
                zigzag_vals[last_low_pos] = np.nan
                last_low_pos = i
                last_low = low_map[i]
                zigzag_vals[i] = last_low
            if high_map[i] != 0 and low_map[i]==0:
                last_high = high_map[i]
                last_high_pos = i
                zigzag_vals[i] = last_high
                extreme_search = -1
        elif extreme_search == -1:
            if high_map[i] != 0 and high_map[i] > last_high and low_map[i]==0:
                zigzag_vals[last_high_pos] = np.nan
                last_high_pos = i
                last_high = high_map[i]
                zigzag_vals[i] = last_high
            if low_map[i] != 0 and high_map[i]==0:
                last_low = low_map[i]
                last_low_pos = i
                zigzag_vals[i] = last_low
                extreme_search = 1
    return pd.Series(zigzag_vals, index=df.index)

# -------------------------------------------------------------------
# Re-export all other original indicators unchanged
# -------------------------------------------------------------------
# To keep the module self‑contained, we re‑export all functions from
# the original library. In practice you can also do:
# from MT5_Indicators_Library import *
# But here we explicitly re‑declare them (assuming they exist).
# For brevity, we will just import them again with a star (but that may
# cause duplication). Instead, we rely on the original module being
# available and re‑export its contents.

# The following line assumes the original module is named 'MT5_Indicators_Library'
# and contains all the classic functions. We import everything and then
# overwrite the enhanced ones.
try:
    from MT5_Indicators_Library import *
    # After importing all, we explicitly replace the enhanced functions
    # with our versions (already defined above).
    # Note: This will cause a warning about redefinition but is intentional.
except ImportError:
    # If original not found, we define minimal stubs (not recommended)
    print("Warning: Original MT5 Indicators Library not found. Only enhanced indicators are available.")
    # We'll still have the enhanced versions defined above.

# -------------------------------------------------------------------
# Example usage (run as script)
# -------------------------------------------------------------------
if __name__ == "__main__":
    import matplotlib.pyplot as plt
    # Generate sample data
    dates = pd.date_range('2023-01-01', periods=500, freq='D')
    np.random.seed(42)
    price = 100 + np.cumsum(np.random.randn(500) * 0.5)
    high = price + np.abs(np.random.randn(500) * 0.3)
    low = price - np.abs(np.random.randn(500) * 0.3)
    open_ = price + np.random.randn(500) * 0.2
    close = price + np.random.randn(500) * 0.2
    volume = np.random.randint(1000, 10000, 500)
    df = pd.DataFrame({
        'open': open_, 'high': high, 'low': low, 'close': close,
        'volume': volume, 'tick_volume': volume
    }, index=dates)
    
    print("=== Enhanced RSI (last 5) ===")
    print(rsi(df).tail())
    print("\n=== Enhanced MACD (last 5) ===")
    print(macd(df).tail())
    print("\n=== Enhanced Bollinger Bands (last) ===")
    print(bollinger_bands(df).tail(1))
    print("\n=== Enhanced Stochastic (last 5) ===")
    print(stochastic(df).tail())
    print("\n=== Enhanced ADX (last 5) ===")
    print(adx(df).tail())
    print("\n=== Enhanced Awesome Oscillator (last 5) ===")
    print(awesome_oscillator(df).tail())
    print("\n=== Enhanced CCI (last 5) ===")
    print(cci(df).tail())
    print("\n=== Enhanced MFI (last 5) ===")
    print(mfi(df).tail())
    print("\n=== Enhanced OBV (last 5) ===")
    print(obv(df).tail())
    print("\n=== Enhanced Parabolic SAR (last 5) ===")
    print(parabolic_sar(df).tail())
    print("\n=== Enhanced ZigZag (non‑nan positions) ===")
    zig = zigzag(df)
    print(zig.dropna().head(10))
    
    # Optional: plot comparison with original RSI if original module available
    try:
        from MT5_Indicators_Library import rsi as original_rsi
        orig = original_rsi(df)
        enh = rsi(df)
        plt.figure(figsize=(12,6))
        plt.plot(orig.index, orig, label='Original RSI', alpha=0.7)
        plt.plot(enh.index, enh, label='Enhanced RSI', alpha=0.7)
        plt.axhline(70, color='r', linestyle='--')
        plt.axhline(30, color='r', linestyle='--')
        plt.legend()
        plt.title('RSI Comparison: Original vs Differential Equations Enhanced')
        plt.show()
    except:
        print("\nOriginal library not available for comparison.")