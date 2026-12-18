# technical_analyzer.py - Full Technical Analysis with Differential Equations Integration
# Version: Improved accuracy and robustness

import numpy as np
import pandas as pd
from typing import Dict, Tuple, List, Optional, Union
import warnings
warnings.filterwarnings('ignore')

# Import the Differential Equations engine with fallback
try:
    from diffEq_forex import DiffEqForexEngine
    _DIFFEQ_AVAILABLE = True
except ImportError:
    _DIFFEQ_AVAILABLE = False
    print("⚠️ diffEq_forex not found. Differential equations features disabled.")
    # Create a dummy engine
    class DiffEqForexEngine:
        def get_all_signals(self, df):
            return {}
        def compute_weighted_score(self, df):
            return {"total_score": 0.0, "confidence": 0, "decision": "HOLD"}

# Import scipy if available for advanced pattern detection
try:
    from scipy.signal import argrelextrema, find_peaks
    from scipy import stats
    _SCIPY_AVAILABLE = True
except ImportError:
    _SCIPY_AVAILABLE = False
    print("⚠️ scipy not available. Some pattern detection will be limited.")
    # Dummy functions
    def argrelextrema(data, comparator, order=1):
        return (np.array([], dtype=int),)
    def find_peaks(data, **kwargs):
        return np.array([]), {}

# Try to import candlestick scanner if available for better patterns
try:
    from candlestick_scanner5 import scan_candlestick_patterns, get_candlestick_signal
    _CANDLE_SCANNER_AVAILABLE = True
except ImportError:
    _CANDLE_SCANNER_AVAILABLE = False


class TechnicalAnalyzer:
    """
    A comprehensive technical analysis toolkit that includes:
    - Chart patterns (reversal & continuation)
    - Moving averages and oscillators
    - Price, volume, and market indicators
    - Fibonacci, Elliott Wave, Gann, Cycles
    - Candlestick patterns
    - Differential Equations based signals (from DiffEqForexEngine)
    """

    def __init__(self, df: pd.DataFrame):
        """
        Initialize with OHLCV data.
        Required columns: 'open', 'high', 'low', 'close'
        Optional: 'volume', 'tick_volume'
        """
        self.df = df.copy()
        self._validate_columns()
        if _DIFFEQ_AVAILABLE:
            self.diffeq = DiffEqForexEngine()
        else:
            self.diffeq = DiffEqForexEngine()  # dummy

    def _validate_columns(self):
        """Check for essential columns and fill missing values."""
        required = ['open', 'high', 'low', 'close']
        for col in required:
            if col not in self.df.columns:
                raise ValueError(f"DataFrame must contain '{col}' column")
        # Ensure volume exists
        if 'volume' not in self.df.columns and 'tick_volume' not in self.df.columns:
            self.df['volume'] = 0
        # Use tick_volume as volume if available
        if 'tick_volume' in self.df.columns and 'volume' not in self.df.columns:
            self.df['volume'] = self.df['tick_volume']
        # Forward fill any NaNs
        self.df = self.df.ffill().bfill().fillna(0)

    # ----------------------------------------------------------------------
    # Helper functions for pattern detection (improved)
    # ----------------------------------------------------------------------
    def _find_peaks_troughs(self, column='close', order=5):
        """Find local maxima (peaks) and minima (troughs)."""
        if not _SCIPY_AVAILABLE:
            return np.array([]), np.array([])
        prices = self.df[column].values
        peaks = argrelextrema(prices, np.greater, order=order)[0]
        troughs = argrelextrema(prices, np.less, order=order)[0]
        return peaks, troughs

    def _is_uptrend(self, start_idx, end_idx, column='close', min_pct=0.02):
        """Check if price moved up from start to end."""
        start = self.df[column].iloc[start_idx]
        end = self.df[column].iloc[end_idx]
        return (end - start) / start > min_pct

    # ----------------------------------------------------------------------
    # Chapter 2-4: Chart Patterns & Trends (improved)
    # ----------------------------------------------------------------------
    def detect_head_shoulders(self, column='close', lookback=100) -> Dict:
        """
        Detect Head and Shoulders (reversal) pattern.
        Returns dict with 'pattern', 'confidence', 'price_target'.
        """
        if len(self.df) < lookback or not _SCIPY_AVAILABLE:
            return {'pattern': None, 'confidence': 0, 'price_target': None}
        
        prices = self.df[column].iloc[-lookback:].values
        peaks, troughs = self._find_peaks_troughs(column=column, order=3)
        last_idx = len(self.df) - 1
        relevant_peaks = [p for p in peaks if p >= last_idx - lookback + 1]
        relevant_troughs = [t for t in troughs if t >= last_idx - lookback + 1]

        # Need at least 3 peaks for H&S
        if len(relevant_peaks) >= 3:
            peak_vals = [self.df[column].iloc[p] for p in relevant_peaks[-3:]]
            # Check for Head & Shoulders: middle peak highest, left and right roughly equal
            if peak_vals[1] > peak_vals[0] and peak_vals[1] > peak_vals[2]:
                # Check symmetry
                sym = abs(peak_vals[0] - peak_vals[2]) / (peak_vals[1] + 1e-10)
                if sym < 0.03:
                    neckline = min(peak_vals[0], peak_vals[2])
                    target = neckline - (peak_vals[1] - neckline)
                    confidence = 70 * (1 - sym)  # higher if more symmetric
                    return {'pattern': 'Head & Shoulders', 'confidence': confidence, 'price_target': target}

        # Inverse Head & Shoulders
        if len(relevant_troughs) >= 3:
            trough_vals = [self.df[column].iloc[t] for t in relevant_troughs[-3:]]
            if trough_vals[1] < trough_vals[0] and trough_vals[1] < trough_vals[2]:
                sym = abs(trough_vals[0] - trough_vals[2]) / (abs(trough_vals[1]) + 1e-10)
                if sym < 0.03:
                    neckline = max(trough_vals[0], trough_vals[2])
                    target = neckline + (neckline - trough_vals[1])
                    confidence = 70 * (1 - sym)
                    return {'pattern': 'Inverse Head & Shoulders', 'confidence': confidence, 'price_target': target}

        return {'pattern': None, 'confidence': 0, 'price_target': None}

    def detect_double_top_bottom(self, column='close', lookback=100, tolerance=0.02) -> Dict:
        """Detect Double Top / Double Bottom."""
        if len(self.df) < lookback or not _SCIPY_AVAILABLE:
            return {'pattern': None, 'confidence': 0, 'price_target': None}
        prices = self.df[column].iloc[-lookback:].values
        peaks, troughs = self._find_peaks_troughs(column=column, order=3)
        last_idx = len(self.df) - 1
        relevant_peaks = [p for p in peaks if p >= last_idx - lookback + 1]
        relevant_troughs = [t for t in troughs if t >= last_idx - lookback + 1]

        if len(relevant_peaks) >= 2:
            p1 = self.df[column].iloc[relevant_peaks[-2]]
            p2 = self.df[column].iloc[relevant_peaks[-1]]
            # Check if peaks are similar
            if abs(p1 - p2) / (p1 + 1e-10) < tolerance:
                # Find valley between them
                valley = min(self.df[column].iloc[relevant_peaks[-2]:relevant_peaks[-1]+1])
                target = valley - (p1 - valley)
                confidence = 65
                return {'pattern': 'Double Top', 'confidence': confidence, 'price_target': target}

        if len(relevant_troughs) >= 2:
            t1 = self.df[column].iloc[relevant_troughs[-2]]
            t2 = self.df[column].iloc[relevant_troughs[-1]]
            if abs(t1 - t2) / (t1 + 1e-10) < tolerance:
                peak = max(self.df[column].iloc[relevant_troughs[-2]:relevant_troughs[-1]+1])
                target = peak + (peak - t1)
                confidence = 65
                return {'pattern': 'Double Bottom', 'confidence': confidence, 'price_target': target}

        return {'pattern': None, 'confidence': 0, 'price_target': None}

    def detect_triangle(self, column='close', lookback=50) -> Dict:
        """Detect Symmetric, Ascending, Descending Triangles."""
        if len(self.df) < lookback or not _SCIPY_AVAILABLE:
            return {'pattern': None, 'confidence': 0}
        
        segment = self.df[column].iloc[-lookback:].values
        peaks_idx, _ = argrelextrema(segment, np.greater, order=2)
        troughs_idx, _ = argrelextrema(segment, np.less, order=2)
        
        if len(peaks_idx) < 2 or len(troughs_idx) < 2:
            return {'pattern': None, 'confidence': 0}

        # Fit lines
        upper_slope = np.polyfit(peaks_idx, segment[peaks_idx], 1)[0]
        lower_slope = np.polyfit(troughs_idx, segment[troughs_idx], 1)[0]
        pattern = None
        confidence = 0
        if upper_slope < -0.01 and lower_slope > 0.01:
            pattern = 'Symmetric Triangle'
            confidence = 60
        elif upper_slope < -0.01 and abs(lower_slope) < 0.01:
            pattern = 'Descending Triangle'
            confidence = 60
        elif lower_slope > 0.01 and abs(upper_slope) < 0.01:
            pattern = 'Ascending Triangle'
            confidence = 60

        return {'pattern': pattern, 'confidence': confidence}

    # ----------------------------------------------------------------------
    # Chapter 5: Point & Figure (simplified)
    # ----------------------------------------------------------------------
    def point_figure_signals(self, box_size=1.0, reversal=3) -> pd.DataFrame:
        """Generate Point & Figure buy/sell signals."""
        high = self.df['high'].values
        low = self.df['low'].values
        signals = np.zeros(len(self.df))
        if len(self.df) == 0:
            return pd.DataFrame({'pf_signal': signals}, index=self.df.index)
        current_price = (high[0] + low[0]) / 2
        current_col = 'X' if (high[0] - low[0]) > 0 else 'O'
        for i in range(1, len(self.df)):
            if current_col == 'X':
                if high[i] >= current_price + box_size:
                    current_price = current_price + box_size * int((high[i] - current_price) // box_size)
                elif low[i] <= current_price - reversal * box_size:
                    current_col = 'O'
                    current_price = current_price - box_size * int((current_price - low[i]) // box_size)
                    signals[i] = -1
            else:
                if low[i] <= current_price - box_size:
                    current_price = current_price - box_size * int((current_price - low[i]) // box_size)
                elif high[i] >= current_price + reversal * box_size:
                    current_col = 'X'
                    current_price = current_price + box_size * int((high[i] - current_price) // box_size)
                    signals[i] = 1
        return pd.DataFrame({'pf_signal': signals}, index=self.df.index)

    # ----------------------------------------------------------------------
    # Chapter 6: Moving Averages & MACD, Parabolic SAR (improved)
    # ----------------------------------------------------------------------
    def sma(self, period: int, column='close') -> pd.Series:
        return self.df[column].rolling(window=period).mean()

    def wma(self, period: int, column='close') -> pd.Series:
        weights = np.arange(1, period+1)
        return self.df[column].rolling(window=period).apply(
            lambda x: np.dot(x, weights) / weights.sum(), raw=True
        )

    def ema(self, period: int, column='close') -> pd.Series:
        return self.df[column].ewm(span=period, adjust=False).mean()

    def moving_average_crossover(self, short: int, long: int, column='close') -> pd.DataFrame:
        """Generate signals: 1 when short MA crosses above long, -1 when crosses below."""
        short_ma = self.sma(short, column)
        long_ma = self.sma(long, column)
        diff = short_ma - long_ma
        # Detect crossovers using sign change
        # FIX: fillna(0) ก่อน np.sign — NaN ช่วง warm-up ทำให้ signal เป็น NaN ค้าง
        sign = np.sign(diff.fillna(0))
        cross = np.diff(sign, prepend=0)  # diff of sign
        # Only keep actual crossovers (sign changes)
        crossover_signal = np.where(cross != 0, cross, 0)
        return pd.DataFrame({
            'short_ma': short_ma,
            'long_ma': long_ma,
            'signal': crossover_signal
        }, index=self.df.index)

    def macd(self, fast=12, slow=26, signal=9) -> pd.DataFrame:
        """MACD line, signal line, histogram, and crossover signals."""
        ema_fast = self.ema(fast)
        ema_slow = self.ema(slow)
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        histogram = macd_line - signal_line
        # Crossovers: 1 when MACD crosses above signal, -1 below
        diff = macd_line - signal_line
        # FIX: fillna(0) ก่อน np.sign (เหมือน moving_average_crossover)
        sign = np.sign(diff.fillna(0))
        cross = np.diff(sign, prepend=0)
        crossover_signal = np.where(cross != 0, cross, 0)
        return pd.DataFrame({
            'macd': macd_line,
            'signal': signal_line,
            'histogram': histogram,
            'crossover': crossover_signal
        }, index=self.df.index)

    def parabolic_sar(self, af=0.02, max_af=0.2) -> pd.Series:
        """Parabolic SAR (Stop and Reverse)."""
        high = self.df['high'].values
        low = self.df['low'].values
        sar = np.zeros(len(self.df))
        trend = 1  # 1 for uptrend, -1 for downtrend
        ep = high[0]
        af_step = af
        sar[0] = low[0]
        for i in range(1, len(self.df)):
            if trend == 1:
                sar[i] = sar[i-1] + af_step * (ep - sar[i-1])
                if low[i] <= sar[i]:
                    trend = -1
                    sar[i] = ep
                    ep = low[i]
                    af_step = af
                else:
                    if high[i] > ep:
                        ep = high[i]
                        af_step = min(af_step + af, max_af)
            else:
                sar[i] = sar[i-1] + af_step * (ep - sar[i-1])
                if high[i] >= sar[i]:
                    trend = 1
                    sar[i] = ep
                    ep = high[i]
                    af_step = af
                else:
                    if low[i] < ep:
                        ep = low[i]
                        af_step = min(af_step + af, max_af)
        return pd.Series(sar, index=self.df.index)

    # ----------------------------------------------------------------------
    # Chapter 7: Price Indicators (improved)
    # ----------------------------------------------------------------------
    def momentum(self, period=10, column='close') -> pd.Series:
        return self.df[column].diff(period)

    def roc(self, period=10, column='close') -> pd.Series:
        return (self.df[column] / self.df[column].shift(period) - 1) * 100

    def rsi(self, period=14, column='close') -> pd.Series:
        delta = self.df[column].diff()
        gain = delta.clip(lower=0)
        loss = (-delta).clip(lower=0)
        avg_gain = gain.rolling(window=period, min_periods=1).mean()
        avg_loss = loss.rolling(window=period, min_periods=1).mean()
        rs = avg_gain / (avg_loss + 1e-10)
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def rmi(self, period=14, momentum=5, column='close') -> pd.Series:
        """Relative Momentum Index."""
        roc = self.df[column].diff(momentum)
        gain = roc.clip(lower=0)
        loss = (-roc).clip(lower=0)
        avg_gain = gain.rolling(window=period, min_periods=1).mean()
        avg_loss = loss.rolling(window=period, min_periods=1).mean()
        rs = avg_gain / (avg_loss + 1e-10)
        rmi = 100 - (100 / (1 + rs))
        return rmi

    def stochastic(self, k_period=14, d_period=3) -> pd.DataFrame:
        low_min = self.df['low'].rolling(window=k_period).min()
        high_max = self.df['high'].rolling(window=k_period).max()
        stoch_k = 100 * (self.df['close'] - low_min) / (high_max - low_min + 1e-10)
        stoch_d = stoch_k.rolling(window=d_period).mean()
        return pd.DataFrame({'%K': stoch_k, '%D': stoch_d}, index=self.df.index)

    def williams_r(self, period=14) -> pd.Series:
        high_max = self.df['high'].rolling(window=period).max()
        low_min = self.df['low'].rolling(window=period).min()
        return -100 * (high_max - self.df['close']) / (high_max - low_min + 1e-10)

    def kst(self, roc1=10, roc2=15, roc3=20, roc4=30,
            sma1=10, sma2=10, sma3=10, sma4=15, signal=9) -> pd.DataFrame:
        close = self.df['close']
        # FIX: KST = ผลรวมของ smoothed ROC (%)  ไม่ใช่ price diff (เดิมสเกลผิด)
        roc_ma1 = (close / close.shift(roc1) - 1).rolling(sma1, min_periods=1).mean() * 100
        roc_ma2 = (close / close.shift(roc2) - 1).rolling(sma2, min_periods=1).mean() * 100
        roc_ma3 = (close / close.shift(roc3) - 1).rolling(sma3, min_periods=1).mean() * 100
        roc_ma4 = (close / close.shift(roc4) - 1).rolling(sma4, min_periods=1).mean() * 100
        kst = roc_ma1 + 2*roc_ma2 + 3*roc_ma3 + 4*roc_ma4
        signal_line = kst.rolling(signal, min_periods=1).mean()
        return pd.DataFrame({'KST': kst, 'signal': signal_line}, index=self.df.index)

    def directional_movement(self, period=14) -> pd.DataFrame:
        high = self.df['high']
        low = self.df['low']
        close = self.df['close']
        up_move = high.diff()
        down_move = -low.diff()
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)
        # FIX: np.maximum(a,b,c) ส่ง c เข้า out-arg ไม่ใช่เทียบค่า -> TR ผิด
        # TR = max(high-low, |high-prev_close|, |low-prev_close|)
        tr = np.maximum(
            np.maximum(high - low, (high - close.shift()).abs()),
            (low - close.shift()).abs()
        )
        atr = pd.Series(tr).rolling(period, min_periods=1).mean()
        pdi = 100 * pd.Series(plus_dm).rolling(period, min_periods=1).mean() / (atr + 1e-10)
        mdi = 100 * pd.Series(minus_dm).rolling(period, min_periods=1).mean() / (atr + 1e-10)
        dx = 100 * np.abs(pdi - mdi) / (pdi + mdi + 1e-10)
        adx = dx.rolling(period, min_periods=1).mean()
        return pd.DataFrame({'PDI': pdi, 'MDI': mdi, 'ADX': adx}, index=self.df.index)

    # ----------------------------------------------------------------------
    # Chapter 8: Volume Indicators (improved)
    # ----------------------------------------------------------------------
    def obv(self) -> pd.Series:
        """On-Balance Volume."""
        return (np.sign(self.df['close'].diff()) * self.df['volume']).fillna(0).cumsum()

    def chaikin_ad(self) -> pd.Series:
        """Chaikin Accumulation/Distribution Line."""
        mfm = ((self.df['close'] - self.df['low']) - (self.df['high'] - self.df['close'])) / (self.df['high'] - self.df['low'] + 1e-10)
        mfm = mfm.fillna(0)
        mfv = mfm * self.df['volume']
        return mfv.cumsum()

    def pvt(self) -> pd.Series:
        """Price & Volume Trend."""
        return (self.df['close'].pct_change() * self.df['volume']).fillna(0).cumsum()

    def volume_oscillator(self, short=5, long=20) -> pd.Series:
        vol_short = self.df['volume'].rolling(short, min_periods=1).mean()
        vol_long = self.df['volume'].rolling(long, min_periods=1).mean()
        return 100 * (vol_short - vol_long) / (vol_long + 1e-10)

    def volume_roc(self, period=12) -> pd.Series:
        return (self.df['volume'] / self.df['volume'].shift(period) - 1) * 100

    # ----------------------------------------------------------------------
    # Chapter 9: Market Indicators (require advance/decline series)
    # ----------------------------------------------------------------------
    def advance_decline_line(self, advance: pd.Series, decline: pd.Series) -> pd.Series:
        return (advance - decline).cumsum()

    def obos_index(self, advance: pd.Series, decline: pd.Series, period=10) -> pd.Series:
        numerator = advance - decline
        denominator = advance + decline + 1e-10
        obos = numerator / denominator * 100
        return obos.rolling(period, min_periods=1).mean()

    def mcclellan_oscillator(self, advance: pd.Series, decline: pd.Series,
                             short_ema=19, long_ema=39) -> pd.Series:
        net = advance - decline
        return net.ewm(span=short_ema, adjust=False).mean() - net.ewm(span=long_ema, adjust=False).mean()

    def trin(self, advance: pd.Series, decline: pd.Series,
             adv_volume: pd.Series, dec_volume: pd.Series) -> pd.Series:
        return (advance / (decline + 1e-10)) / (adv_volume / (dec_volume + 1e-10))

    def market_thrust(self, advance: pd.Series, decline: pd.Series, period=5) -> pd.Series:
        ratio = advance / (advance + decline + 1e-10)
        return ratio.rolling(period, min_periods=1).mean()

    # ----------------------------------------------------------------------
    # Chapter 10: Fibonacci (unchanged)
    # ----------------------------------------------------------------------
    @staticmethod
    def fibonacci_retracement(high: float, low: float) -> Dict[str, float]:
        diff = high - low
        return {
            '0.236': high - 0.236 * diff,
            '0.382': high - 0.382 * diff,
            '0.5': high - 0.5 * diff,
            '0.618': high - 0.618 * diff,
            '0.786': high - 0.786 * diff
        }

    @staticmethod
    def fibonacci_extension(start: float, mid: float, end: float) -> Dict[str, float]:
        diff = abs(mid - start)
        if mid > start:
            return {
                '1.272': end + 0.272 * diff,
                '1.382': end + 0.382 * diff,
                '1.618': end + 0.618 * diff,
                '2.0': end + diff
            }
        else:
            return {
                '1.272': end - 0.272 * diff,
                '1.382': end - 0.382 * diff,
                '1.618': end - 0.618 * diff,
                '2.0': end - diff
            }

    # ----------------------------------------------------------------------
    # Chapter 11: Elliott Wave (basic - placeholder)
    # ----------------------------------------------------------------------
    def elliott_wave_count(self, column='close', min_impulse_move=0.02) -> Dict:
        # Simplified placeholder
        return {'wave_count': 'incomplete', 'confidence': 30}

    # ----------------------------------------------------------------------
    # Chapter 12: Gann Theory (placeholder)
    # ----------------------------------------------------------------------
    @staticmethod
    def gann_angles(price: float, time: int, slope: float = 1.0) -> np.ndarray:
        return np.array([slope * t for t in range(1, time+1)]) + price

    @staticmethod
    def gann_cardinal_square(price: float) -> Dict:
        return {'square_root': np.sqrt(price), 'next_resistance': (np.sqrt(price)+1)**2}

    @staticmethod
    def gann_50_retracement(high: float, low: float) -> float:
        return (high + low) / 2

    # ----------------------------------------------------------------------
    # Chapter 13: Cycles (improved with FFT)
    # ----------------------------------------------------------------------
    def cycle_decomposition(self, column='close') -> Dict:
        """Simple cycle detection using FFT."""
        try:
            from scipy.fft import rfft, rfftfreq
            y = self.df[column].values[-256:]
            n = len(y)
            if n < 10:
                return {'dominant_period': None, 'amplitude': 0}
            y_detrend = y - np.mean(y)
            fft = rfft(y_detrend)
            freqs = rfftfreq(n)
            magnitudes = np.abs(fft)
            if len(magnitudes) > 1:
                peak_idx = np.argmax(magnitudes[1:]) + 1
                dominant_freq = freqs[peak_idx]
                period = 1 / dominant_freq if dominant_freq > 0 else None
                return {'dominant_period': period, 'amplitude': magnitudes[peak_idx]}
            return {'dominant_period': None, 'amplitude': 0}
        except:
            return {'dominant_period': None, 'amplitude': 0}

    # ----------------------------------------------------------------------
    # Chapters 14-16: Candlestick Patterns (improved)
    # ----------------------------------------------------------------------
    def detect_candlestick_patterns(self) -> pd.DataFrame:
        """
        Detect candlestick patterns using built-in functions or external scanner.
        """
        df = self.df.copy()
        patterns = pd.DataFrame(index=df.index)

        # If advanced scanner is available, use it for more patterns
        if _CANDLE_SCANNER_AVAILABLE:
            try:
                df_candle = df.rename(columns={
                    'open': 'Open', 'high': 'High', 'low': 'Low', 'close': 'Close'
                })
                scanned = scan_candlestick_patterns(df_candle, add_details=True, point=0.0001)
                # Extract pattern information
                patterns['Pattern_Signal'] = scanned['Pattern_Signal']
                patterns['Pattern_Trend'] = scanned['Pattern_Trend']
                patterns['Pattern_Type'] = scanned['Pattern_Type']
                patterns['Pattern_Reliability'] = scanned['Pattern_Reliability']
                # We can still add individual boolean columns if needed
                # For simplicity, we'll return the main patterns
                return patterns
            except Exception as e:
                print(f"Advanced candlestick scanner failed: {e}")
                # Fall back to basic detection

        # Basic pattern detection (fallback)
        body = abs(df['close'] - df['open'])
        total_range = df['high'] - df['low'] + 1e-10
        patterns['Doji'] = body <= total_range * 0.1

        # Hammer / Hanging Man
        lower_wick = df[['open', 'close']].min(axis=1) - df['low']
        upper_wick = df['high'] - df[['open', 'close']].max(axis=1)
        is_hammer_like = (body < total_range * 0.3) & (lower_wick > body * 2) & (upper_wick < body * 0.3)
        patterns['Hammer'] = is_hammer_like & (df['close'] > df['open'])
        patterns['HangingMan'] = is_hammer_like & (df['close'] < df['open'])

        # Engulfing
        prev_body = abs(df['close'].shift(1) - df['open'].shift(1))
        patterns['BullishEngulfing'] = (df['close'] > df['open']) & (df['open'].shift(1) > df['close'].shift(1)) & \
                                       (df['close'] > df['open'].shift(1)) & (df['open'] < df['close'].shift(1)) & \
                                       (prev_body > 0)
        patterns['BearishEngulfing'] = (df['close'] < df['open']) & (df['open'].shift(1) < df['close'].shift(1)) & \
                                       (df['open'] > df['close'].shift(1)) & (df['close'] < df['open'].shift(1)) & \
                                       (prev_body > 0)

        # Dark Cloud Cover / Piercing Line
        patterns['DarkCloudCover'] = (df['close'] < df['open']) & (df['open'].shift(1) < df['close'].shift(1)) & \
                                     (df['close'] > (df['high'].shift(1) + df['low'].shift(1))/2) & \
                                     (df['close'] < df['open'].shift(1))
        patterns['PiercingLine'] = (df['close'] > df['open']) & (df['open'].shift(1) > df['close'].shift(1)) & \
                                   (df['close'] < (df['high'].shift(1) + df['low'].shift(1))/2) & \
                                   (df['close'] > df['open'].shift(1))

        # Morning Star / Evening Star (simplified)
        patterns['MorningStar'] = (df['close'].shift(2) < df['open'].shift(2)) & \
                                  (abs(df['close'].shift(1) - df['open'].shift(1)) < body.shift(2) * 0.5) & \
                                  (df['close'] > df['open']) & \
                                  (df['close'] > (df['open'].shift(2) + df['close'].shift(2))/2)
        patterns['EveningStar'] = (df['close'].shift(2) > df['open'].shift(2)) & \
                                  (abs(df['close'].shift(1) - df['open'].shift(1)) < body.shift(2) * 0.5) & \
                                  (df['close'] < df['open']) & \
                                  (df['close'] < (df['open'].shift(2) + df['close'].shift(2))/2)

        # Shooting Star / Inverted Hammer
        patterns['ShootingStar'] = (body < total_range * 0.3) & (upper_wick > body * 2) & (lower_wick < body * 0.3) & (df['close'] < df['open'])
        patterns['InvertedHammer'] = (body < total_range * 0.3) & (upper_wick > body * 2) & (lower_wick < body * 0.3) & (df['close'] > df['open'])

        # Harami
        patterns['BullishHarami'] = (df['close'] > df['open']) & (df['open'].shift(1) > df['close'].shift(1)) & \
                                    (df['open'] > df['close'].shift(1)) & (df['close'] < df['open'].shift(1)) & \
                                    (body < body.shift(1) * 0.6)
        patterns['BearishHarami'] = (df['close'] < df['open']) & (df['open'].shift(1) < df['close'].shift(1)) & \
                                    (df['close'] < df['close'].shift(1)) & (df['open'] > df['open'].shift(1)) & \
                                    (body < body.shift(1) * 0.6)

        # Tweezer Tops and Bottoms
        patterns['TweezerTop'] = (df['high'] == df['high'].shift(1)) & (df['close'] < df['open']) & (df['close'].shift(1) > df['open'].shift(1))
        patterns['TweezerBottom'] = (df['low'] == df['low'].shift(1)) & (df['close'] > df['open']) & (df['close'].shift(1) < df['open'].shift(1))

        # Three White Soldiers / Three Black Crows (simplified)
        patterns['ThreeWhiteSoldiers'] = (df['close'] > df['open']) & (df['close'].shift(1) > df['open'].shift(1)) & \
                                         (df['close'].shift(2) > df['open'].shift(2)) & \
                                         (df['close'] > df['close'].shift(1)) & (df['close'].shift(1) > df['close'].shift(2)) & \
                                         (df['open'] > df['open'].shift(1)) & (df['open'].shift(1) > df['open'].shift(2))
        patterns['ThreeBlackCrows'] = (df['close'] < df['open']) & (df['close'].shift(1) < df['open'].shift(1)) & \
                                      (df['close'].shift(2) < df['open'].shift(2)) & \
                                      (df['close'] < df['close'].shift(1)) & (df['close'].shift(1) < df['close'].shift(2)) & \
                                      (df['open'] < df['open'].shift(1)) & (df['open'].shift(1) < df['open'].shift(2))

        # Rising/Falling Three Methods (simplified)
        patterns['RisingThree'] = (df['close'] > df['open']) & (df['close'].shift(1) < df['open'].shift(1)) & \
                                  (df['close'].shift(2) < df['open'].shift(2)) & (df['close'].shift(3) > df['open'].shift(3)) & \
                                  (df['close'] > df['close'].shift(3))
        patterns['FallingThree'] = (df['close'] < df['open']) & (df['close'].shift(1) > df['open'].shift(1)) & \
                                   (df['close'].shift(2) > df['open'].shift(2)) & (df['close'].shift(3) < df['open'].shift(3)) & \
                                   (df['close'] < df['close'].shift(3))

        return patterns

    # ----------------------------------------------------------------------
    # Integration with Differential Equations Engine
    # ----------------------------------------------------------------------
    def diffeq_signals(self) -> Dict:
        """Get signals from all differential equations models."""
        if _DIFFEQ_AVAILABLE:
            return self.diffeq.get_all_signals(self.df)
        else:
            return {}

    def diffeq_weighted_score(self) -> Dict:
        """Compute aggregated weighted score from diffEq models."""
        if _DIFFEQ_AVAILABLE:
            return self.diffeq.compute_weighted_score(self.df)
        else:
            return {"total_score": 0.0, "confidence": 0, "decision": "HOLD"}

    # ----------------------------------------------------------------------
    # Final Aggregation and Decision (improved)
    # ----------------------------------------------------------------------
    def full_analysis(self, weights: Optional[Dict] = None) -> Dict:
        """
        Combine all indicators and patterns into a final decision.
        Returns dictionary with overall score, confidence, decision, and breakdown.
        """
        default_weights = {
            'trend_patterns': 0.20,
            'ma_macd': 0.20,
            'price_osc': 0.15,
            'volume': 0.10,
            'candlestick': 0.10,
            'diffeq': 0.15,
            'others': 0.05,
            'market_breadth': 0.05
        }
        if weights:
            default_weights.update(weights)

        total_score = 0.0
        details = {}

        # 1. Trend & Patterns
        # Simple trend based on 200-period SMA
        if len(self.df) > 200:
            trend = 1 if self.df['close'].iloc[-1] > self.sma(200).iloc[-1] else -1
        else:
            trend = 0

        # Pattern detection
        hsp = self.detect_head_shoulders()
        dbl = self.detect_double_top_bottom()
        pattern_score = 0
        if hsp['pattern'] in ['Head & Shoulders', 'Double Top']:
            pattern_score = -1
        elif hsp['pattern'] in ['Inverse Head & Shoulders', 'Double Bottom']:
            pattern_score = 1
        elif dbl['pattern'] in ['Double Top']:
            pattern_score = -1
        elif dbl['pattern'] in ['Double Bottom']:
            pattern_score = 1

        trend_score = trend * 0.5 + pattern_score * 0.5
        total_score += trend_score * default_weights['trend_patterns']
        details['trend_patterns'] = trend_score

        # 2. Moving averages & MACD
        macd_df = self.macd()
        last_macd = macd_df['crossover'].iloc[-1] if not macd_df.empty else 0
        ma_cross = self.moving_average_crossover(20, 50)['signal'].iloc[-1] if len(self.df) > 50 else 0
        ma_score = (ma_cross + last_macd) / 2
        total_score += ma_score * default_weights['ma_macd']
        details['ma_macd'] = ma_score

        # 3. Price oscillators (RSI, Stochastic)
        rsi_val = self.rsi().iloc[-1] if len(self.df) > 14 else 50
        stoch = self.stochastic()
        k_val = stoch['%K'].iloc[-1] if not stoch.empty else 50
        rsi_score = 1 if rsi_val < 30 else (-1 if rsi_val > 70 else 0)
        stoch_score = 1 if k_val < 20 else (-1 if k_val > 80 else 0)
        osc_score = (rsi_score + stoch_score) / 2
        total_score += osc_score * default_weights['price_osc']
        details['price_osc'] = osc_score

        # 4. Volume indicators
        obv_val = self.obv().diff().iloc[-1] if len(self.df) > 1 else 0
        vol_osc = self.volume_oscillator().iloc[-1] if len(self.df) > 20 else 0
        vol_score = 1 if obv_val > 0 and vol_osc > 0 else (-1 if obv_val < 0 and vol_osc < 0 else 0)
        total_score += vol_score * default_weights['volume']
        details['volume'] = vol_score

        # 5. Candlestick patterns
        candle_df = self.detect_candlestick_patterns()
        candle_score = 0
        if _CANDLE_SCANNER_AVAILABLE and 'Pattern_Trend' in candle_df.columns:
            # Use advanced scanner signal
            last = candle_df.iloc[-1]
            if last['Pattern_Trend'] == 'Bullish' and last['Pattern_Reliability'] in ['High', 'Moderate']:
                candle_score = 1
            elif last['Pattern_Trend'] == 'Bearish' and last['Pattern_Reliability'] in ['High', 'Moderate']:
                candle_score = -1
        else:
            # Use basic patterns
            if not candle_df.empty:
                last_candle = candle_df.iloc[-1]
                bullish_patterns = ['BullishEngulfing', 'Hammer', 'MorningStar', 'InvertedHammer', 'BullishHarami', 'TweezerBottom', 'ThreeWhiteSoldiers']
                bearish_patterns = ['BearishEngulfing', 'HangingMan', 'EveningStar', 'ShootingStar', 'BearishHarami', 'TweezerTop', 'ThreeBlackCrows']
                bull = any(last_candle.get(p, False) for p in bullish_patterns)
                bear = any(last_candle.get(p, False) for p in bearish_patterns)
                if bull and not bear:
                    candle_score = 1
                elif bear and not bull:
                    candle_score = -1
        total_score += candle_score * default_weights['candlestick']
        details['candlestick'] = candle_score

        # 6. DiffEq signals
        diffeq_result = self.diffeq_weighted_score()
        diffeq_score = diffeq_result.get('total_score', 0)
        total_score += diffeq_score * default_weights['diffeq']
        details['diffeq'] = diffeq_score

        # 7. Others: Fibonacci, Gann (simplified)
        fib_ret = self.fibonacci_retracement(self.df['high'].max(), self.df['low'].min())
        last_price = self.df['close'].iloc[-1]
        fib_score = 1 if last_price > fib_ret['0.618'] else (-1 if last_price < fib_ret['0.382'] else 0)
        total_score += fib_score * default_weights['others']
        details['others'] = fib_score

        # 8. Market breadth if available
        market_score = 0
        if 'advance' in self.df.columns and 'decline' in self.df.columns:
            ad_line = self.advance_decline_line(self.df['advance'], self.df['decline'])
            market_score = 1 if ad_line.iloc[-1] > ad_line.iloc[-5] else -1
            total_score += market_score * default_weights['market_breadth']
        details['market_breadth'] = market_score

        # Final decision
        confidence = min(100, abs(total_score) * 100)
        decision = "BUY" if total_score > 0.25 else "SELL" if total_score < -0.25 else "HOLD"

        return {
            'total_score': total_score,
            'confidence': confidence,
            'decision': decision,
            'details': details,
            'diffeq_full': diffeq_result
        }


# ----------------------------------------------------------------------
# Example usage
# ----------------------------------------------------------------------
if __name__ == "__main__":
    # Create sample data
    dates = pd.date_range('2023-01-01', periods=300)
    np.random.seed(42)
    close = 100 + np.cumsum(np.random.randn(300) * 0.5)
    high = close + np.random.rand(300) * 2
    low = close - np.random.rand(300) * 2
    open_price = low + np.random.rand(300) * (high - low)
    volume = np.random.randint(1000, 10000, 300)

    df = pd.DataFrame({
        'open': open_price,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    })

    analyzer = TechnicalAnalyzer(df)
    result = analyzer.full_analysis()
    print("Final Analysis Result:")
    for k, v in result.items():
        print(f"{k}: {v}")

    # Example of candlestick patterns detection
    patterns = analyzer.detect_candlestick_patterns()
    print("\nRecent candlestick patterns:\n", patterns.tail(3))

    # Example of differential equations signals
    diffeq_signals = analyzer.diffeq_signals()
    print("\nDiffEq model signals (sample):")
    for name, (sig, conf) in list(diffeq_signals.items())[:5]:
        print(f"  {name}: signal={sig}, confidence={conf:.2f}")