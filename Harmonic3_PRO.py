# Harmonic3_PRO.py (ปรับปรุง)
"""
Harmonic3 PRO - Institutional Entry Edition (Python Version)
เวอร์ชันปรับปรุง 2.1 - เพิ่มความเสถียรและการจัดการข้อผิดพลาด
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')


# ============================================================
# 1. Data Classes
# ============================================================
@dataclass
class PivotPoint:
    time: datetime
    price: float
    is_high: bool


@dataclass
class PatternData:
    valid: bool = False
    bullish: bool = False
    name: str = ""
    score: float = 0.0
    time: datetime = None
    D: float = 0.0
    prz_high: float = 0.0
    prz_low: float = 0.0
    r_ab: float = 0.0
    r_bc: float = 0.0
    retrace: float = 0.0
    extension: float = 0.0
    last_alert_time: datetime = None


@dataclass
class OrderBlock:
    valid: bool = False
    bullish: bool = False
    price_high: float = 0.0
    price_low: float = 0.0
    time_start: datetime = None
    time_end: datetime = None


# ============================================================
# 2. Harmonic3 PRO Class
# ============================================================
class Harmonic3PRO:
    def __init__(self, config: Optional[Dict] = None):
        self.config = {
            'pivot_depth': 8,
            'tolerance': 0.1,
            'use_liquidity_sweep': True,
            'use_order_block': True,
            'use_multi_timeframe': False,
            'higher_tf': 'H1',
            'min_score_for_entry': 6.0,
            'use_spread_filter': True,
            'max_spread': 25,
            'use_atr_filter': True,
            'atr_period': 14,
            'min_atr_multiplier': 0.3,
            'use_session_london': True,
            'london_start': 8,
            'london_end': 17,
            'use_session_newyork': True,
            'newyork_start': 13,
            'newyork_end': 22,
            'use_volume_filter': True,
            'min_volume_multiplier': 1.2,
            'enable_auto_scale': True,
            'scale_factor_m1': 2.5,
            'scale_factor_lower': 1.0,
            'scale_factor_medium': 0.7,
            'scale_factor_higher': 0.4,
            'vote_show_raw_logic': True,
            'enable_alert': True,
            'debug': False
        }
        if config:
            self.config.update(config)

        self.pivots: List[PivotPoint] = []
        self.pivot_count = 0
        self.current_pattern = PatternData()
        self.last_pattern_name = "None"
        self.last_score = 0.0
        self.last_d = 0.0
        self.last_bullish = False
        self.last_pattern_time = None

        self.entry_flags = {
            'aggressive': False,
            'pinbar': False,
            'choch': False,
            'ob': False,
            'fvg': False,
            'breaker': False,
            'liquidity': False,
            'mtf': False
        }

        self.dynamic_lookback_ob = 15
        self.dynamic_lookback_liq = 20
        self.dynamic_lookback_bos = 12
        self.dynamic_pivot_depth = 8
        self._mtf_data = None

    # ============================================================
    # Core Method
    # ============================================================
    def analyze(self, df: pd.DataFrame, df_higher: Optional[pd.DataFrame] = None,
                current_time: Optional[datetime] = None) -> Dict:
        """
        วิเคราะห์ข้อมูลและคืนสัญญาณ
        
        Args:
            df: DataFrame ต้องมี columns: open, high, low, close
            df_higher: DataFrame ของ Timeframe ที่สูงกว่า (ถ้าใช้ MTF)
            current_time: เวลาปัจจุบัน (ใช้สำหรับ session filter) ถ้าไม่ระบุใช้ datetime.now()
            
        Returns:
            Dict: ผลการวิเคราะห์
        """
        # ตรวจสอบข้อมูลและคอลัมน์
        if df is None or len(df) < 20:
            return self._empty_result()
        
        required_cols = ['open', 'high', 'low', 'close']
        for col in required_cols:
            if col not in df.columns:
                return self._empty_result()
        
        # เก็บ MTF Data
        if df_higher is not None:
            self._mtf_data = df_higher

        df = df.copy()
        
        # กำหนดเวลาปัจจุบัน (สำหรับ session filter)
        if current_time is None:
            current_time = datetime.now()
        self._current_time = current_time

        # ปรับ Lookback ตาม Timeframe
        self._scale_lookbacks(df)

        # ตรวจจับ Pivot และ Pattern
        pattern = self._detect_pattern(df)

        if pattern.valid:
            self._update_entries(df, pattern, current_time)
            
            # ตรวจสอบ Pattern Invalidation
            if self._is_pattern_invalidated(df, pattern):
                pattern.valid = False
                self.last_pattern_name = "Invalidated"
                self.last_score = 0
                self.entry_flags = {k: False for k in self.entry_flags}

        self.current_pattern = pattern

        # สร้างสัญญาณ
        signal = self._generate_signal(df, pattern, current_time)
        return signal

    # ============================================================
    # Pivot Detection
    # ============================================================
    def _is_pivot_high(self, high: np.ndarray, i: int, depth: int) -> bool:
        if i < depth or i >= len(high) - depth:
            return False
        for j in range(1, depth + 1):
            if high[i] <= high[i + j] or high[i] <= high[i - j]:
                return False
        return True

    def _is_pivot_low(self, low: np.ndarray, i: int, depth: int) -> bool:
        if i < depth or i >= len(low) - depth:
            return False
        for j in range(1, depth + 1):
            if low[i] >= low[i + j] or low[i] >= low[i - j]:
                return False
        return True

    def _add_pivot(self, time: datetime, price: float, is_high: bool):
        if self.pivot_count < 4:
            self.pivots.append(PivotPoint(time, price, is_high))
            self.pivot_count += 1
        else:
            self.pivots = self.pivots[1:] + [PivotPoint(time, price, is_high)]

    # ============================================================
    # Harmonic Pattern Detection
    # ============================================================
    def _calculate_prz(self) -> Tuple[bool, PatternData]:
        if self.pivot_count < 4:
            return False, PatternData()

        Xp = self.pivots[0].price
        Ap = self.pivots[1].price
        Bp = self.pivots[2].price
        Cp = self.pivots[3].price

        XA = abs(Ap - Xp)
        AB = abs(Bp - Ap)
        BC = abs(Cp - Bp)

        if XA == 0 or AB == 0:
            return False, PatternData()

        r_ab = AB / XA
        r_bc = BC / AB

        # FIX: ทิศตามทฤษฎี harmonic มาตรฐาน
        # Bullish (BUY ที่ D): X ต่ำ -> A สูง -> B ต่ำ -> C สูง -> D ต่ำ (CD เป็นลูกลง)
        # Bearish (SELL ที่ D): X สูง -> A ต่ำ -> B สูง -> C ต่ำ -> D สูง (CD เป็นลูกขึ้น)
        # (เดิมกำหนดกลับด้าน: รูป X สูง->A ต่ำ->...->D ขึ้น ถูก label เป็น bullish แล้ว BUY)
        bullish = (Ap > Xp and Bp < Ap and Cp > Bp)
        bearish = (Ap < Xp and Bp > Ap and Cp < Bp)

        if not bullish and not bearish:
            return False, PatternData()

        retrace = 0.786
        extension = 1.618
        pattern_name = ""

        # FIX branch ordering: เดิมช่วง Crab [0.35, 0.70] ถูก Gartley/Bat กินหมด -> dead code
        # ใช้ช่วง r_ab ที่ไม่ทับซ้อน: Gartley 0.618 / Bat 0.50 / Butterfly 0.786 / Deep Crab 0.886
        if 0.55 <= r_ab <= 0.70 and 0.38 <= r_bc <= 0.89:
            pattern_name = "Gartley"
            retrace = 0.786
        elif 0.35 <= r_ab <= 0.55 and 0.38 <= r_bc <= 0.89:
            pattern_name = "Bat"
            retrace = 0.886
        elif 0.70 <= r_ab <= 0.85 and 0.38 <= r_bc <= 0.89:
            pattern_name = "Butterfly"
            retrace = 1.27
        elif 0.85 <= r_ab <= 1.13 and 0.38 <= r_bc <= 0.89:
            pattern_name = "Crab"
            retrace = 1.618
        else:
            return False, PatternData()

        # FIX: D วัด AD retracement จาก A (AD = retrace * XA) ไม่ใช่จาก C
        # + CD projection จาก C (CD = extension * BC) — สอง projection ต้องเป็นทิศเดียวกับ CD
        if bullish:
            D = Ap - (XA * retrace)
            D_alt = Cp - (BC * extension)
        else:
            D = Ap + (XA * retrace)
            D_alt = Cp + (BC * extension)

        prz_high = max(D, D_alt)
        prz_low = min(D, D_alt)
        D = (D + D_alt) / 2.0

        sc_ab = 10 * (1.0 - abs(r_ab - 0.618) / 0.618)
        sc_bc = 10 * (1.0 - abs(r_bc - 0.618) / 0.618)
        score = max(0, min(10, (sc_ab + sc_bc) / 2.0))

        full_name = f"{'Bullish' if bullish else 'Bearish'} {pattern_name}"

        pattern = PatternData(
            valid=True,
            bullish=bullish,
            name=full_name,
            score=score,
            time=self.pivots[3].time,
            D=D,
            prz_high=prz_high,
            prz_low=prz_low,
            r_ab=r_ab,
            r_bc=r_bc,
            retrace=retrace,
            extension=extension
        )

        return True, pattern

    def _detect_pattern(self, df: pd.DataFrame) -> PatternData:
        high = df['high'].values
        low = df['low'].values
        time = df.index.values
        depth = self.dynamic_pivot_depth

        for i in range(depth, len(high) - depth):
            is_high = self._is_pivot_high(high, i, depth)
            is_low = self._is_pivot_low(low, i, depth)

            if is_high or is_low:
                self._add_pivot(time[i], high[i] if is_high else low[i], is_high)

                if self.pivot_count == 4:
                    valid, pattern = self._calculate_prz()
                    if valid:
                        return pattern

        return PatternData()

    # ============================================================
    # Pattern Invalidation
    # ============================================================
    def _is_pattern_invalidated(self, df: pd.DataFrame, pattern: PatternData) -> bool:
        if not pattern.valid:
            return True

        close = df['close'].values
        if len(close) < 2:
            return False

        close_val = close[-2]
        price_range = pattern.prz_high - pattern.prz_low
        if price_range == 0:
            price_range = 0.0001

        if pattern.bullish:
            return close_val < pattern.prz_low - 0.2 * price_range
        else:
            return close_val > pattern.prz_high + 0.2 * price_range

    # ============================================================
    # SMC Entry Filters
    # ============================================================
    def _is_pinbar(self, df: pd.DataFrame, idx: int, bullish_pinbar: bool) -> bool:
        if idx < 0 or idx >= len(df):
            return False

        open_price = df['open'].iloc[idx]
        high_price = df['high'].iloc[idx]
        low_price = df['low'].iloc[idx]
        close_price = df['close'].iloc[idx]

        body = abs(close_price - open_price)
        range_price = high_price - low_price

        if range_price == 0:
            return False

        upper_wick = high_price - max(open_price, close_price)
        lower_wick = min(open_price, close_price) - low_price

        if bullish_pinbar:
            return (close_price > open_price and
                    body < 0.3 * range_price and
                    lower_wick > 2 * body and
                    upper_wick < body)
        else:
            return (close_price < open_price and
                    body < 0.3 * range_price and
                    upper_wick > 2 * body and
                    lower_wick < body)

    def _is_pinbar_on_zone(self, df: pd.DataFrame, idx: int, pattern_bullish: bool, pattern: PatternData) -> bool:
        if not self._is_pinbar(df, idx, pattern_bullish):
            return False

        price = df['close'].iloc[idx]

        if pattern.valid and pattern.prz_low <= price <= pattern.prz_high:
            return True

        if self.config['use_order_block']:
            ob = self._find_order_block(df, idx, pattern_bullish)
            if ob.valid:
                ob_range = ob.price_high - ob.price_low
                if ob_range == 0:
                    ob_range = 0.0001
                if pattern_bullish:
                    return ob.price_low - 0.2 * ob_range <= price <= ob.price_low + 0.3 * ob_range
                else:
                    return ob.price_high - 0.3 * ob_range <= price <= ob.price_high + 0.2 * ob_range

        return False

    def _find_order_block(self, df: pd.DataFrame, idx: int, bullish: bool) -> OrderBlock:
        ob = OrderBlock()
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        open_price = df['open'].values

        lookback = self.dynamic_lookback_ob
        start = min(idx + lookback, len(df) - 1)

        break_level = 0.0
        break_bar = -1

        for i in range(idx + 1, start + 1):
            if i - 1 < 0 or i + 1 >= len(high):
                continue
            if bullish:
                if high[i] > high[i - 1] and high[i] > high[i + 1]:
                    break_level = high[i]
                    break_bar = i
                    break
            else:
                if low[i] < low[i - 1] and low[i] < low[i + 1]:
                    break_level = low[i]
                    break_bar = i
                    break

        if break_bar == -1:
            return ob

        ob_bar = break_bar - 1
        if ob_bar < 0:
            return ob

        ob.valid = True
        ob.bullish = bullish
        ob.time_start = df.index[ob_bar]
        ob.time_end = ob.time_start

        if bullish:
            if close[ob_bar] < open_price[ob_bar]:
                ob.price_high = high[ob_bar]
                ob.price_low = low[ob_bar]
            else:
                ob.valid = False
        else:
            if close[ob_bar] > open_price[ob_bar]:
                ob.price_high = high[ob_bar]
                ob.price_low = low[ob_bar]
            else:
                ob.valid = False

        return ob

    def _is_order_block_retest(self, df: pd.DataFrame, idx: int, bullish: bool) -> bool:
        if not self.config['use_order_block']:
            return False

        ob = self._find_order_block(df, idx, bullish)
        if not ob.valid:
            return False

        price = df['close'].iloc[idx]
        ob_range = ob.price_high - ob.price_low
        if ob_range == 0:
            ob_range = 0.0001

        if bullish:
            return ob.price_low - 0.2 * ob_range <= price <= ob.price_low + 0.3 * ob_range
        else:
            return ob.price_high - 0.3 * ob_range <= price <= ob.price_high + 0.2 * ob_range

    def _is_choch(self, df: pd.DataFrame, idx: int, bullish: bool) -> bool:
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        lookback = self.dynamic_lookback_bos
        total = len(high)
        limit = min(lookback, total - idx - 1)

        if limit < 4:
            return False

        level = 0.0
        break_bar = -1

        for i in range(idx, idx + limit - 1):
            if i - 1 < 0 or i + 1 >= total:
                continue
            if bullish:
                if high[i] > high[i - 1] and high[i] > high[i + 1]:
                    level = high[i]
                    break_bar = i
                    break
            else:
                if low[i] < low[i - 1] and low[i] < low[i + 1]:
                    level = low[i]
                    break_bar = i
                    break

        if break_bar == -1:
            return False

        retest_limit = max(1, limit // 2)
        for j in range(idx, max(idx - retest_limit, -1), -1):
            if j < 0 or j >= len(high):
                continue
            if bullish:
                if low[j] <= level + 0.2 * (high[j] - low[j]) and close[j] >= level - 0.2 * (high[j] - low[j]):
                    return True
            else:
                if high[j] >= level - 0.2 * (high[j] - low[j]) and close[j] <= level + 0.2 * (high[j] - low[j]):
                    return True

        return False

    def _is_fvg(self, df: pd.DataFrame, idx: int, bullish: bool) -> bool:
        if idx - 2 < 0:
            return False

        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        if bullish:
            if low[idx] > high[idx - 2]:
                return high[idx - 2] <= close[idx] <= low[idx]
        else:
            if high[idx] < low[idx - 2]:
                return low[idx - 2] >= close[idx] >= high[idx]

        return False

    def _is_breaker_block(self, df: pd.DataFrame, idx: int, bullish: bool) -> bool:
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        lookback = self.dynamic_lookback_bos
        total = len(high)
        start = max(0, idx - lookback)

        if idx - start < 3:
            return False

        swing_idx = -1
        swing_price = 0.0

        if bullish:
            for i in range(idx - 1, start - 1, -1):
                if self._is_pivot_low(low, i, 2):
                    swing_idx = i
                    swing_price = low[i]
                    break
            if swing_idx == -1:
                return False
            broken = False
            for j in range(swing_idx + 1, idx + 1):
                if close[j] > swing_price:
                    broken = True
                    break
            if not broken:
                return False
            return (low[idx] <= swing_price + 0.3 * (high[idx] - low[idx]) and
                    close[idx] >= swing_price - 0.2 * (high[idx] - low[idx]))
        else:
            for i in range(idx - 1, start - 1, -1):
                if self._is_pivot_high(high, i, 2):
                    swing_idx = i
                    swing_price = high[i]
                    break
            if swing_idx == -1:
                return False
            broken = False
            for j in range(swing_idx + 1, idx + 1):
                if close[j] < swing_price:
                    broken = True
                    break
            if not broken:
                return False
            return (high[idx] >= swing_price - 0.3 * (high[idx] - low[idx]) and
                    close[idx] <= swing_price + 0.2 * (high[idx] - low[idx]))

    def _is_liquidity_sweep(self, df: pd.DataFrame, idx: int, bullish: bool) -> bool:
        if not self.config['use_liquidity_sweep']:
            return False

        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        lookback = self.dynamic_lookback_liq
        start = max(0, idx - lookback)

        if idx - start < 5:
            return False

        recent_high = np.max(high[start:idx])
        recent_low = np.min(low[start:idx])
        range_price = recent_high - recent_low

        if range_price <= 0:
            return False

        if bullish:
            sweep = low[idx] <= recent_low - 0.005 * range_price
            closed_above = close[idx] > recent_low
            return sweep and closed_above
        else:
            sweep = high[idx] >= recent_high + 0.005 * range_price
            closed_below = close[idx] < recent_high
            return sweep and closed_below

    def _is_mtf_aligned(self, df: pd.DataFrame, bullish: bool) -> bool:
        if not self.config['use_multi_timeframe']:
            return True

        if self._mtf_data is None:
            return True

        htf_close = self._mtf_data['close'].values
        if len(htf_close) < 20:
            return True

        ma_htf = np.mean(htf_close[-20:])
        price_htf = htf_close[-1]

        if bullish:
            return price_htf > ma_htf
        else:
            return price_htf < ma_htf

    # ============================================================
    # Entry Filters Update
    # ============================================================
    def _update_entries(self, df: pd.DataFrame, pattern: PatternData, current_time: datetime):
        if not pattern.valid:
            self.entry_flags = {k: False for k in self.entry_flags}
            return

        if not self._is_session_ok(current_time) or not self._is_spread_ok() or not self._is_volume_spike(df):
            self.entry_flags = {k: False for k in self.entry_flags}
            return

        idx = len(df) - 2
        if idx < 0:
            idx = len(df) - 1

        bullish = pattern.bullish

        self.entry_flags['aggressive'] = pattern.prz_low <= df['close'].iloc[idx] <= pattern.prz_high
        self.entry_flags['pinbar'] = self._is_pinbar_on_zone(df, idx, bullish, pattern)
        self.entry_flags['choch'] = self._is_choch(df, idx, bullish)
        self.entry_flags['ob'] = self._is_order_block_retest(df, idx, bullish)
        self.entry_flags['fvg'] = self._is_fvg(df, idx, bullish)
        self.entry_flags['breaker'] = self._is_breaker_block(df, idx, bullish)
        self.entry_flags['liquidity'] = self._is_liquidity_sweep(df, idx, bullish)
        self.entry_flags['mtf'] = self._is_mtf_aligned(df, bullish)

    # ============================================================
    # Filters (Session, Spread, Volume, ATR)
    # ============================================================
    def _is_session_ok(self, current_time: datetime) -> bool:
        if not self.config['use_session_london'] and not self.config['use_session_newyork']:
            return True

        hour = current_time.hour

        london_ok = self.config['use_session_london'] and self.config['london_start'] <= hour < self.config['london_end']
        newyork_ok = self.config['use_session_newyork'] and self.config['newyork_start'] <= hour < self.config['newyork_end']

        return london_ok or newyork_ok

    def _is_spread_ok(self) -> bool:
        if not self.config['use_spread_filter']:
            return True
        return True  # ให้ EA จัดการ

    def _is_volume_spike(self, df: pd.DataFrame) -> bool:
        if not self.config['use_volume_filter']:
            return True

        if 'volume' not in df.columns and 'tick_volume' not in df.columns:
            return True

        vol_col = 'volume' if 'volume' in df.columns else 'tick_volume'
        volume = df[vol_col].values

        if len(volume) < 21:
            return True

        avg_vol = np.mean(volume[-21:-1])
        curr_vol = volume[-1]

        return curr_vol >= avg_vol * self.config['min_volume_multiplier']

    def _get_atr(self, df: pd.DataFrame, period: int = 14) -> float:
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values

        if len(high) < period + 2:
            return 0.0

        tr = np.zeros(len(high) - 1)
        for i in range(1, len(high)):
            tr[i - 1] = max(
                high[i] - low[i],
                abs(high[i] - close[i - 1]),
                abs(low[i] - close[i - 1])
            )

        return np.mean(tr[-period:])

    def _is_atr_volatile(self, df: pd.DataFrame) -> bool:
        if not self.config['use_atr_filter']:
            return True

        atr = self._get_atr(df, self.config['atr_period'])
        if atr == 0:
            return True

        range_price = df['high'].iloc[-1] - df['low'].iloc[-1]
        return range_price >= atr * self.config['min_atr_multiplier']

    # ============================================================
    # Scaling
    # ============================================================
    def _get_timeframe_scale(self, df: pd.DataFrame) -> float:
        if not self.config['enable_auto_scale']:
            return 1.0

        if len(df) < 2:
            return 1.0

        if not isinstance(df.index, pd.DatetimeIndex):
            return 1.0

        diff = df.index[-1] - df.index[-2]
        seconds = diff.total_seconds()

        if seconds <= 60:
            return self.config['scale_factor_m1']
        elif seconds <= 300:
            return self.config['scale_factor_lower']
        elif seconds <= 900:
            return self.config['scale_factor_lower']
        elif seconds <= 3600:
            return self.config['scale_factor_medium']
        else:
            return self.config['scale_factor_higher']

    def _scale_lookbacks(self, df: pd.DataFrame):
        scale = self._get_timeframe_scale(df)
        self.dynamic_lookback_ob = int(max(5, 15 * scale))
        self.dynamic_lookback_liq = int(max(8, 20 * scale))
        self.dynamic_lookback_bos = int(max(4, 12 * scale))
        self.dynamic_pivot_depth = int(max(5, 8 * scale))

    # ============================================================
    # Signal Generation
    # ============================================================
    def _generate_signal(self, df: pd.DataFrame, pattern: PatternData, current_time: datetime) -> Dict:
        result = self._empty_result()

        if not pattern.valid:
            return result

        if not self._is_session_ok(current_time) or not self._is_spread_ok() or not self._is_volume_spike(df):
            return result

        if not self._is_atr_volatile(df):
            return result

        any_entry = any([
            self.entry_flags['aggressive'],
            self.entry_flags['pinbar'],
            self.entry_flags['choch'],
            self.entry_flags['ob'],
            self.entry_flags['fvg'],
            self.entry_flags['breaker'],
            self.entry_flags['liquidity']
        ])

        if not any_entry:
            return result

        if pattern.score < self.config['min_score_for_entry']:
            return result

        signal = 1 if pattern.bullish else -1

        entry_count = sum(1 for v in self.entry_flags.values() if v)
        confidence = min(100, pattern.score * 7 + entry_count * 5)

        current_price = df['close'].iloc[-1]

        atr = self._get_atr(df)
        if atr == 0:
            atr = (df['high'].iloc[-1] - df['low'].iloc[-1]) * 0.5

        if pattern.bullish:
            sl = df['low'].iloc[-1] - 0.5 * atr
            tp = current_price + 1.5 * atr
        else:
            sl = df['high'].iloc[-1] + 0.5 * atr
            tp = current_price - 1.5 * atr

        result = {
            'signal': signal,
            'confidence': confidence,
            'pattern_name': pattern.name,
            'pattern_score': pattern.score,
            'pattern_bullish': pattern.bullish,
            'prz_high': pattern.prz_high,
            'prz_low': pattern.prz_low,
            'D_level': pattern.D,
            'entry_flags': self.entry_flags.copy(),
            'entry_count': entry_count,
            'stop_loss': sl,
            'take_profit': tp,
            'current_price': current_price,
            'r_ab': pattern.r_ab,
            'r_bc': pattern.r_bc,
        }

        self.last_pattern_name = pattern.name
        self.last_score = pattern.score
        self.last_d = pattern.D
        self.last_bullish = pattern.bullish

        return result

    def _empty_result(self) -> Dict:
        return {
            'signal': 0,
            'confidence': 0,
            'pattern_name': None,
            'pattern_score': 0,
            'pattern_bullish': False,
            'prz_high': 0.0,
            'prz_low': 0.0,
            'D_level': 0.0,
            'entry_flags': {k: False for k in self.entry_flags},
            'entry_count': 0,
            'stop_loss': None,
            'take_profit': None,
            'current_price': None,
            'r_ab': 0.0,
            'r_bc': 0.0,
        }

    # ============================================================
    # Public Methods
    # ============================================================
    def get_dashboard(self, df: pd.DataFrame) -> str:
        if not self.current_pattern.valid:
            return "No Pattern Detected"

        lines = []
        lines.append(f"Pattern: {self.current_pattern.name}")
        lines.append(f"Score: {self.current_pattern.score:.1f}")
        lines.append(f"D: {self.current_pattern.D:.5f}")
        lines.append(f"PRZ: {self.current_pattern.prz_low:.5f} - {self.current_pattern.prz_high:.5f}")
        lines.append("")
        lines.append("ENTRY VOTE:")

        labels = {
            'aggressive': 'AGG',
            'pinbar': 'PIN',
            'choch': 'CHOCH',
            'ob': 'OB',
            'fvg': 'FVG',
            'breaker': 'BRK',
            'liquidity': 'LIQ',
            'mtf': 'MTF'
        }

        for key, label in labels.items():
            status = '▲' if self.entry_flags.get(key, False) and self.current_pattern.bullish else (
                     '▼' if self.entry_flags.get(key, False) and not self.current_pattern.bullish else '–')
            lines.append(f"  {label}: {status}")

        return "\n".join(lines)


# ============================================================
# Example Usage
# ============================================================
if __name__ == "__main__":
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=200, freq='H')
    price = 100 + np.cumsum(np.random.randn(200) * 0.1)

    df = pd.DataFrame({
        'open': price + np.random.randn(200) * 0.02,
        'high': price + np.abs(np.random.randn(200) * 0.05),
        'low': price - np.abs(np.random.randn(200) * 0.05),
        'close': price + np.random.randn(200) * 0.02,
        'volume': np.random.randint(1000, 10000, 200)
    }, index=dates)

    harmonic = Harmonic3PRO({'debug': True, 'min_score_for_entry': 5.0})
    result = harmonic.analyze(df)

    print("=" * 60)
    print("Harmonic3 PRO Analysis Result")
    print("=" * 60)
    print(f"Signal: {'BUY' if result['signal'] == 1 else 'SELL' if result['signal'] == -1 else 'HOLD'}")
    print(f"Confidence: {result['confidence']:.1f}%")
    print(f"Pattern: {result['pattern_name']}")
    print(f"Pattern Score: {result['pattern_score']:.1f}")
    print(f"PRZ: {result['prz_low']:.5f} - {result['prz_high']:.5f}")
    print(f"Entry Count: {result['entry_count']}")
    print(f"Entry Flags: {result['entry_flags']}")

    print("\n" + "=" * 60)
    print("Dashboard")
    print("=" * 60)
    print(harmonic.get_dashboard(df))