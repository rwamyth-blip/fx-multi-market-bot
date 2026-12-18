# MPN.py - MarketPulse Nexus™
# Powered by FX5 Mathematical Trading Theory
# Version: 5.0 (Integrated WeightedStrategy30Candle + Dynamic Weight + Candle Confirmation)

import numpy as np
import pandas as pd
from typing import Dict, Tuple, Optional

# ------------------------------------------------------------
# Import enhanced indicator libraries
# ------------------------------------------------------------
_ONCHAIN = _QUANTUM = _DIFFEQ = _SCANNER = _WEIGHTED_AVAILABLE = False

try:
    from OnchainMT5Indicators import *
    _ONCHAIN = True
except ImportError:
    pass

try:
    from QuantumMT5Indicators import *
    _QUANTUM = True
except ImportError:
    pass

try:
    from MT5_Indicators_with_Differential_Equations_Enhancement import *
    _DIFFEQ = True
except ImportError:
    pass

# Import Candlestick Scanner
try:
    from candlestick_scanner5 import scan_candlestick_patterns, get_candlestick_signal, score_pattern
    _SCANNER = True
except ImportError as e:
    print(f"Candlestick scanner not available: {e}")
    _SCANNER = False

# Import WeightedStrategy30Candle (แทนที่ Weighted30Strategy เดิม)
try:
    from weighted_strategy_30_candle import WeightedStrategy30Candle
    _WEIGHTED_AVAILABLE = True
except ImportError as e:
    _WEIGHTED_AVAILABLE = False
    print(f"WeightedStrategy30Candle not available: {e}")

# ------------------------------------------------------------
# Helper SMC functions (unchanged)
# ------------------------------------------------------------
def find_swing_highs_lows(high: np.ndarray, low: np.ndarray, left: int = 2, right: int = 2) -> Tuple[np.ndarray, np.ndarray]:
    n = len(high)
    sh = np.zeros(n, dtype=bool)
    sl = np.zeros(n, dtype=bool)
    for i in range(left, n - right):
        if all(high[i] >= high[i - j] for j in range(1, left + 1)) and all(high[i] >= high[i + j] for j in range(1, right + 1)):
            sh[i] = True
        if all(low[i] <= low[i - j] for j in range(1, left + 1)) and all(low[i] <= low[i + j] for j in range(1, right + 1)):
            sl[i] = True
    return sh, sl

def detect_bos(df: pd.DataFrame, sh: np.ndarray, sl: np.ndarray) -> Tuple[pd.Series, pd.Series]:
    bull = pd.Series(False, index=df.index)
    bear = pd.Series(False, index=df.index)
    last_h = None
    last_l = None
    for i in range(len(df)):
        if sh[i]:
            if last_h is not None and df['high'].iloc[i] > df['high'].iloc[last_h]:
                bull.iloc[i] = True
            last_h = i
        if sl[i]:
            if last_l is not None and df['low'].iloc[i] < df['low'].iloc[last_l]:
                bear.iloc[i] = True
            last_l = i
    return bull, bear

def detect_choch(df: pd.DataFrame, sh: np.ndarray, sl: np.ndarray) -> pd.Series:
    choch = pd.Series(False, index=df.index)
    swings = []
    for i in range(len(df)):
        if sh[i]:
            swings.append(('h', i, df['high'].iloc[i]))
        if sl[i]:
            swings.append(('l', i, df['low'].iloc[i]))
    if len(swings) < 4:
        return choch
    last_lows = [s for s in swings if s[0] == 'l'][-3:]
    last_highs = [s for s in swings if s[0] == 'h'][-3:]
    if len(last_lows) >= 2 and len(last_highs) >= 2:
        low1, low2 = last_lows[-2][2], last_lows[-1][2]
        high1, high2 = last_highs[-2][2], last_highs[-1][2]
        if low2 > low1 and high2 < high1:
            choch.iloc[last_lows[-1][1]] = True
    return choch

def detect_mss(df: pd.DataFrame, sh: np.ndarray, sl: np.ndarray) -> pd.Series:
    mss = pd.Series(False, index=df.index)
    bull, bear = detect_bos(df, sh, sl)
    choch = detect_choch(df, sh, sl)
    choch_idx = np.where(choch)[0]
    if len(choch_idx) > 0:
        last_choch = choch_idx[-1]
        for i in range(len(df)):
            if i > last_choch and (bull.iloc[i] or bear.iloc[i]):
                mss.iloc[i] = True
    return mss

def detect_liquidity_pools(df: pd.DataFrame, lookback: int = 40, tol: float = 0.001) -> Tuple[pd.Series, pd.Series]:
    eqh = pd.Series(False, index=df.index)
    eql = pd.Series(False, index=df.index)
    highs = df['high'].values
    lows = df['low'].values
    for i in range(1, lookback, 2):
        for j in range(i + 1, min(i + lookback, len(df))):
            if abs(highs[-i] - highs[-j]) < tol:
                eqh.iloc[-j] = True
                eqh.iloc[-i] = True
            if abs(lows[-i] - lows[-j]) < tol:
                eql.iloc[-j] = True
                eql.iloc[-i] = True
    return eqh, eql

def detect_liquidity_sweep(df: pd.DataFrame, eqh: pd.Series, eql: pd.Series) -> pd.Series:
    sweep = pd.Series(False, index=df.index)
    for i in range(2, len(df)):
        if eqh.iloc[i - 1] and df['high'].iloc[i] > df['high'].iloc[i - 1] and df['close'].iloc[i] < df['high'].iloc[i]:
            sweep.iloc[i] = True
        if eql.iloc[i - 1] and df['low'].iloc[i] < df['low'].iloc[i - 1] and df['close'].iloc[i] > df['low'].iloc[i]:
            sweep.iloc[i] = True
    return sweep

def detect_fvg(df: pd.DataFrame, gap_thresh: float = 0.0002) -> Tuple[pd.Series, pd.Series]:
    bull = pd.Series(False, index=df.index)
    bear = pd.Series(False, index=df.index)
    for i in range(len(df) - 2):
        if df['close'].iloc[i] < df['open'].iloc[i] and df['close'].iloc[i + 2] > df['open'].iloc[i + 2]:
            gap_low = df['low'].iloc[i]
            gap_high = df['high'].iloc[i + 2]
            if gap_high > gap_low and (gap_high - gap_low) > gap_thresh:
                bull.iloc[i + 2] = True
        elif df['close'].iloc[i] > df['open'].iloc[i] and df['close'].iloc[i + 2] < df['open'].iloc[i + 2]:
            gap_high = df['high'].iloc[i]
            gap_low = df['low'].iloc[i + 2]
            if gap_high > gap_low and (gap_high - gap_low) > gap_thresh:
                bear.iloc[i + 2] = True
    return bull, bear

def detect_order_blocks(df: pd.DataFrame, sh: np.ndarray, sl: np.ndarray) -> Tuple[pd.Series, pd.Series]:
    bull_ob = pd.Series(False, index=df.index)
    bear_ob = pd.Series(False, index=df.index)
    bos_bull, bos_bear = detect_bos(df, sh, sl)
    for i in range(1, len(df)):
        if bos_bull.iloc[i] and df['close'].iloc[i - 1] < df['open'].iloc[i - 1]:
            bull_ob.iloc[i - 1] = True
        if bos_bear.iloc[i] and df['close'].iloc[i - 1] > df['open'].iloc[i - 1]:
            bear_ob.iloc[i - 1] = True
    return bull_ob, bear_ob

def fibonacci_levels(df: pd.DataFrame, start: int, end: int) -> Dict[str, float]:
    if start >= end:
        return {}
    low = df['low'].iloc[start]
    high = df['high'].iloc[end]
    diff = high - low
    return {
        0.236: low + 0.236 * diff,
        0.382: low + 0.382 * diff,
        0.5: low + 0.5 * diff,
        0.618: low + 0.618 * diff,
        0.705: low + 0.705 * diff,
        0.786: low + 0.786 * diff,
    }

def volume_profile(df: pd.DataFrame, bins: int = 50) -> dict:
    if len(df) < 10:
        return {}
    pmin, pmax = df['low'].min(), df['high'].max()
    if pmax <= pmin:
        return {}
    edges = np.linspace(pmin, pmax, bins + 1)
    vol_by_bin = np.zeros(bins)
    for i in range(len(df)):
        price = df['close'].iloc[i]
        vol = df['tick_volume'].iloc[i] if 'tick_volume' in df else df.get('volume', 1).iloc[i]
        idx = np.digitize(price, edges) - 1
        idx = max(0, min(idx, bins - 1))
        vol_by_bin[idx] += vol
    if vol_by_bin.sum() == 0:
        return {}
    poc_idx = np.argmax(vol_by_bin)
    poc = (edges[poc_idx] + edges[poc_idx + 1]) / 2
    return {'POC': poc}

def vwap(df: pd.DataFrame) -> pd.Series:
    typical = (df['high'] + df['low'] + df['close']) / 3
    vol = df['tick_volume'].values if 'tick_volume' in df else np.ones(len(df))
    cum_vol = np.cumsum(vol)
    cum_vol_typ = np.cumsum(vol * typical)
    return pd.Series(cum_vol_typ / np.maximum(cum_vol, 1e-10), index=df.index)

def get_session(df: pd.DataFrame) -> pd.Series:
    sess = pd.Series('Other', index=df.index)
    for idx in df.index:
        hour = idx.hour
        if 0 <= hour < 7:
            sess[idx] = 'Asia'
        elif 7 <= hour < 13:
            sess[idx] = 'London'
        elif 13 <= hour < 20:
            sess[idx] = 'NewYork'
    return sess

# ------------------------------------------------------------
# Main EA Class (MarketPulse Nexus)
# ------------------------------------------------------------
class SmartMoneyEA:
    def __init__(self, config: Dict):
        self.cfg = config
        self.fib_levels = self.cfg.get('fib_levels', [0.618, 0.705, 0.786])
        self.min_confluence = self.cfg.get('min_confluence', 4)
        self.sl_atr_mult = self.cfg.get('sl_atr_mult', 1.5)
        self.tp_atr_mult = self.cfg.get('tp_atr_mult', 2.5)
        self.atr_period = self.cfg.get('atr_period', 14)

        # Candlestick scanner config (ใช้สำหรับ Layer SMC และส่งต่อให้ WeightedStrategy30Candle)
        self.candle_min_reliability = self.cfg.get('candle_min_reliability', 'Low')
        self.candle_weight_config = {
            'weight_high': self.cfg.get('candle_weight_high', 4.0),
            'weight_moderate': self.cfg.get('candle_weight_moderate', 2.0),
            'weight_low_moderate': self.cfg.get('candle_weight_low_moderate', 1.0),
            'weight_low': self.cfg.get('candle_weight_low', 0.5),
            'reversal_multiplier': self.cfg.get('candle_reversal_multiplier', 1.5)
        }

        # สร้าง instance ของ WeightedStrategy30Candle (แทน Weighted30Strategy)
        self.weighted_strategy = None
        if _WEIGHTED_AVAILABLE:
            try:
                # QuantumAllIndicators จะถูก import ภายใน weighted_strategy_30_candle
                # สร้าง engine ผ่านพาธเริ่มต้น (สามารถปรับได้ตามโครงสร้าง)
                from difgeq_all_indicators import QuantumAllIndicators
                indicator_engine = QuantumAllIndicators(db_path='quantum_indicators.db')
                
                self.weighted_strategy = WeightedStrategy30Candle(
                    indicator_engine,
                    candle_config=self.candle_weight_config,
                    enable_dynamic_weights=self.cfg.get('enable_dynamic_weights', False),
                    lookback_performance=self.cfg.get('lookback_performance', 50),
                    min_candle_reliability=self.candle_min_reliability
                )
                # ตั้งค่า threshold จาก config
                self.weighted_strategy.buy_threshold = config.get('weighted_buy_threshold', 30)
                self.weighted_strategy.sell_threshold = config.get('weighted_sell_threshold', -30)
                
                # ตัวเลือก: เปิด/ปิดการใช้งาน Candle Confirmation ใน Weighted Strategy
                self.use_candle_confirmation = config.get('use_candle_confirmation', True)
                
            except Exception as e:
                print(f"Failed to init WeightedStrategy30Candle: {e}")
                self.weighted_strategy = None

    def analyze(self, df: pd.DataFrame) -> Dict:
        if len(df) < 100:
            return {'signal': 0, 'confidence': 0, 'stop_loss': None, 'take_profit': None, 'reasons': []}

        # ---- SMC Analysis ----
        closes = df['close'].values[-100:]
        slope = np.polyfit(np.arange(len(closes)), closes, 1)[0]
        htf_trend = 'bullish' if slope > 0 else 'bearish' if slope < 0 else 'sideways'

        sh, sl = find_swing_highs_lows(df['high'].values, df['low'].values, left=3, right=3)
        bos_bull, bos_bear = detect_bos(df, sh, sl)
        choch = detect_choch(df, sh, sl)
        mss = detect_mss(df, sh, sl)
        has_mss = mss.iloc[-1] if len(mss) > 0 else False
        has_choch = choch.iloc[-1] if len(choch) > 0 else False

        eqh, eql = detect_liquidity_pools(df, 40, 0.001)
        sweep = detect_liquidity_sweep(df, eqh, eql)
        has_sweep = sweep.iloc[-1] if len(sweep) > 0 else False

        bull_fvg_ser, bear_fvg_ser = detect_fvg(df, 0.0002)
        bull_fvg = bull_fvg_ser.iloc[-1] if len(bull_fvg_ser) > 0 else False
        bear_fvg = bear_fvg_ser.iloc[-1] if len(bear_fvg_ser) > 0 else False

        bull_ob_ser, bear_ob_ser = detect_order_blocks(df, sh, sl)
        bull_ob = bull_ob_ser.iloc[-1] if len(bull_ob_ser) > 0 else False
        bear_ob = bear_ob_ser.iloc[-1] if len(bear_ob_ser) > 0 else False

        # [v3.9] requirement flags ต้องตรวจย้อนหลังหลายแท่ง ไม่ใช่เฉพาะแท่งล่าสุด
        # (BOS/CHOCH/OB/FVG มักเกิดแล้วราคาเดินต่อ ทำให้แท่งล่าสุดเป็น False เกือบตลอด)
        _lb = max(1, int(self.cfg.get('bos_choch_lookback', 3) or 3))
        recent_mss = bool(mss.tail(_lb).any()) if len(mss) else False
        recent_choch = bool(choch.tail(_lb).any()) if len(choch) else False
        recent_sweep = bool(sweep.tail(_lb).any()) if len(sweep) else False
        recent_bull_fvg = bool(bull_fvg_ser.tail(_lb).any()) if len(bull_fvg_ser) else False
        recent_bear_fvg = bool(bear_fvg_ser.tail(_lb).any()) if len(bear_fvg_ser) else False
        recent_bull_ob = bool(bull_ob_ser.tail(_lb).any()) if len(bull_ob_ser) else False
        recent_bear_ob = bool(bear_ob_ser.tail(_lb).any()) if len(bear_ob_ser) else False

        sw_low_idx = np.where(sl)[0]
        sw_high_idx = np.where(sh)[0]
        last_sw_low = sw_low_idx[-1] if len(sw_low_idx) > 0 else None
        last_sw_high = sw_high_idx[-1] if len(sw_high_idx) > 0 else None
        fibs = {}
        if last_sw_low is not None and last_sw_high is not None:
            if last_sw_low < last_sw_high:
                fibs = fibonacci_levels(df, last_sw_low, last_sw_high)
            else:
                fibs = fibonacci_levels(df, last_sw_high, last_sw_low)
        curr = df['close'].iloc[-1]
        point_est = (df['high'] - df['low']).median() * 0.1
        if point_est <= 0:
            point_est = 0.0001
        fib_hit = False
        for level, price in fibs.items():
            if level in self.fib_levels and abs(curr - price) < point_est * 10:
                fib_hit = True
                break

        vp = volume_profile(df.tail(200))
        poc = vp.get('POC')

        vwap_vals = vwap(df)
        vwap_curr = vwap_vals.iloc[-1]
        above_vwap = curr > vwap_curr

        sess = get_session(df)
        last_sess = sess.iloc[-1] if len(sess) > 0 else 'Other'
        active_sess = last_sess in ('London', 'NewYork')

        # ---- Candlestick Analysis (Local for SMC Layer) ----
        candle_signal = 0
        candle_confidence = 0.0
        pattern_name = None
        if _SCANNER:
            try:
                df_candle = df.tail(30).rename(columns={
                    'open': 'Open', 'high': 'High', 'low': 'Low', 'close': 'Close'
                })
                sig, conf, pat, rel = get_candlestick_signal(
                    df_candle,
                    point=None,
                    min_reliability=self.candle_min_reliability,
                    config=self.candle_weight_config
                )
                candle_signal = sig
                candle_confidence = conf
                pattern_name = pat
            except Exception as e:
                if self.cfg.get('debug'):
                    print(f"Candlestick wrapper error: {e}")

        # ---- ตัวชี้วัดพื้นฐาน (ใช้ enhanced ถ้ามี) ----
        try:
            rsi_val = rsi(df).iloc[-1] if 'rsi' in globals() else 50
            macd_df = macd(df) if 'macd' in globals() else None
            if macd_df is not None:
                macd_val = (macd_df['MACD'] - macd_df['Signal']).iloc[-1]
            else:
                macd_val = 0
            stoch_main = stochastic(df)['Main'].iloc[-1] if 'stochastic' in globals() else 50
            adx_val = adx(df)['ADX'].iloc[-1] if 'adx' in globals() else 20
            ao_val = awesome_oscillator(df).iloc[-1] if 'awesome_oscillator' in globals() else 0
            cci_val = cci(df).iloc[-1] if 'cci' in globals() else 0
            mfi_val = mfi(df).iloc[-1] if 'mfi' in globals() else 50
        except:
            rsi_val, macd_val, stoch_main, adx_val, ao_val, cci_val, mfi_val = 50, 0, 50, 20, 0, 0, 50

        # ---- สร้าง Confluence Layers (SMC) ----
        layers = []
        if htf_trend == 'bullish':
            layers.append(('HTF Bull', 1))
        elif htf_trend == 'bearish':
            layers.append(('HTF Bear', -1))
        if has_mss:
            layers.append(('MSS', 1 if mss.iloc[-1] else -1))
        if has_choch:
            layers.append(('CHOCH', 1 if choch.iloc[-1] else -1))
        if has_sweep:
            layers.append(('Sweep', 1))
        if bull_fvg:
            layers.append(('Bull FVG', 1))
        if bear_fvg:
            layers.append(('Bear FVG', -1))
        if bull_ob:
            layers.append(('Bull OB', 1))
        if bear_ob:
            layers.append(('Bear OB', -1))
        if fib_hit:
            layers.append(('Fib', 1))
        if poc is not None and abs(curr - poc) / curr < 0.005:
            layers.append(('POC', 0))
        if above_vwap:
            layers.append(('Above VWAP', 1))
        else:
            layers.append(('Below VWAP', -1))
        if active_sess:
            layers.append(('Active Sess', 0))
        # เพิ่ม Candlestick layer (เพื่อเสริมความมั่นใจ แม้ Weighted Strategy จะมีอยู่แล้ว)
        if candle_signal != 0 and candle_confidence > 50:
            layers.append((f'Candle_{pattern_name}', candle_signal))
        elif candle_signal != 0:
            layers.append((f'Candle_{pattern_name}', 0))

        # ---- ตัวชี้วัดพื้นฐาน ----
        if rsi_val > 70:
            layers.append(('RSI OB', -1))
        elif rsi_val < 30:
            layers.append(('RSI OS', 1))
        if macd_val > 0:
            layers.append(('MACD+', 1))
        else:
            layers.append(('MACD-', -1))
        if stoch_main > 80:
            layers.append(('Stoch OB', -1))
        elif stoch_main < 20:
            layers.append(('Stoch OS', 1))
        if adx_val > 25:
            layers.append(('Trend', 0))
        if ao_val > 0:
            layers.append(('AO+', 1))
        else:
            layers.append(('AO-', -1))
        if cci_val > 100:
            layers.append(('CCI OB', -1))
        elif cci_val < -100:
            layers.append(('CCI OS', 1))
        if mfi_val > 80:
            layers.append(('MFI OB', -1))
        elif mfi_val < 20:
            layers.append(('MFI OS', 1))

        # ---- คำนวณสัญญาณจาก SMC (เดิม) ----
        buy_score = sum(1 for _, d in layers if d == 1)
        sell_score = sum(1 for _, d in layers if d == -1)
        total = buy_score + sell_score
        if total == 0:
            final_signal = 0
            confidence = 0
        else:
            net = (buy_score - sell_score) / total
            if net > 0.25:
                final_signal = 1
                confidence = int(buy_score / (buy_score + sell_score) * 100)
            elif net < -0.25:
                final_signal = -1
                confidence = int(sell_score / (buy_score + sell_score) * 100)
            else:
                final_signal = 0
                confidence = 0

        # ---- ใช้ WeightedStrategy30Candle เป็นตัวกรองเพิ่มเติม ----
        weighted_signal = 0
        weighted_score = 0
        if self.weighted_strategy is not None:
            try:
                # ใช้ get_signal พร้อมค่า use_candle_confirmation จาก config
                weighted_signal_series = self.weighted_strategy.get_signal(
                    df, 
                    use_candle_confirmation=self.use_candle_confirmation
                )
                weighted_signal = weighted_signal_series.iloc[-1]
                total_score_series = self.weighted_strategy.compute_weighted_total(df)
                weighted_score = total_score_series.iloc[-1]
            except Exception as e:
                if self.cfg.get('debug'):
                    print(f"Weighted strategy error: {e}")

        # ---- ผสานสัญญาณ ----
        if final_signal != 0 and weighted_signal != 0:
            if final_signal == weighted_signal:
                # ทั้งสองระบบเห็นตรงกัน -> เพิ่มความมั่นใจ
                confidence = min(100, confidence + 20)
            else:
                # ขัดแย้งกัน -> ลด confidence หรือยกเลิกการเทรด
                confidence = max(0, confidence - 30)
                if confidence < 40:
                    final_signal = 0
        elif final_signal == 0 and weighted_signal != 0:
            if abs(weighted_score) > 40:
                final_signal = weighted_signal
                confidence = int(abs(weighted_score) / 150 * 100)

        # ---- [v3.8] บังคับใช้ requirement flags จาก CONFIG (เดิมมีค่าแต่ไม่ถูกใช้) ----
        _block_prefix = None
        if final_signal != 0:
            block_reasons = []
            if self.cfg.get('require_htf_bias', False):
                if (final_signal == 1 and htf_trend != 'bullish') or \
                   (final_signal == -1 and htf_trend != 'bearish'):
                    block_reasons.append(f'HTF bias ({htf_trend})')
            if self.cfg.get('require_bos_or_choch', False):
                if not (recent_mss or recent_choch):
                    block_reasons.append('no BOS/CHOCH/MSS')
            if self.cfg.get('require_ob_or_fvg', False):
                if not (recent_bull_ob or recent_bear_ob or
                        recent_bull_fvg or recent_bear_fvg):
                    block_reasons.append('no OB/FVG')
            if self.cfg.get('require_liquidity_sweep', False):
                if not recent_sweep:
                    block_reasons.append('no liquidity sweep')
            # min_confluence: บังคับเฉพาะเมื่อผู้ใช้ตั้งค่านี้ใน CONFIG โดยตรง
            if 'min_confluence' in self.cfg:
                min_conf_layers = int(self.cfg.get('min_confluence', 0) or 0)
                active_layers = sum(1 for _, d in layers if d != 0)
                if min_conf_layers > 0 and active_layers < min_conf_layers:
                    block_reasons.append(
                        f'confluence {active_layers}/{min_conf_layers}')
            if block_reasons:
                final_signal = 0
                confidence = 0
                _block_prefix = 'BLOCKED: ' + ', '.join(block_reasons)

        # ---- คำนวณ SL/TP ----
        atr = (df['high'] - df['low']).rolling(self.atr_period).mean().iloc[-1]
        if atr <= 0:
            atr = (df['high'] - df['low']).median()
        if final_signal == 1:
            sl_price = df['low'].iloc[-1] - atr * self.sl_atr_mult
            tp_price = df['close'].iloc[-1] + atr * self.tp_atr_mult
        elif final_signal == -1:
            sl_price = df['high'].iloc[-1] + atr * self.sl_atr_mult
            tp_price = df['close'].iloc[-1] - atr * self.tp_atr_mult
        else:
            sl_price = tp_price = None

        reasons = [f"{n} ({d})" for n, d in layers if d != 0]
        if _block_prefix:
            reasons = [_block_prefix] + reasons
        
        # ดึงข้อมูล Candle ล่าสุดจาก Weighted Strategy (ถ้ามี)
        candle_info = {}
        if self.weighted_strategy is not None:
            candle_info = {
                'pattern': getattr(self.weighted_strategy, 'last_candle_pattern', None),
                'signal': getattr(self.weighted_strategy, 'last_candle_signal', 0),
                'confidence': getattr(self.weighted_strategy, 'last_candle_confidence', 0.0)
            }

        return {
            'signal': final_signal,
            'confidence': confidence,
            'stop_loss': sl_price,
            'take_profit': tp_price,
            'reasons': reasons,
            'htf_trend': htf_trend,
            'rsi': rsi_val,
            'adx': adx_val,
            'session': last_sess,
            'pattern': pattern_name,
            'weighted_score': weighted_score,
            'weighted_signal': weighted_signal,
            'candle_signal': candle_signal,
            'candle_confidence': candle_confidence,
            'candle_pattern_internal': candle_info.get('pattern')
        }