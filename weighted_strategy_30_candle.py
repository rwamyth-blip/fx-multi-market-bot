# weighted_strategy_30_candle.py
"""
WeightedStrategy30Candle v2.1
- ผสาน Candlestick Pattern Scanner เข้ากับระบบ 30 กลุ่ม
- ปรับน้ำหนักกลุ่มแบบไดนามิก (Dynamic Weight Adjustment)
- ใช้ Multi-Timeframe Confirmation (ถ้ามี)
- กรองสัญญาณด้วย Price Action
- รองรับพารามิเตอร์เพิ่มเติมผ่าน **kwargs
"""
import pandas as pd
import numpy as np
from typing import Dict, Optional, List, Tuple
from collections import deque

# นำเข้า Candlestick Scanner
try:
    from candlestick_scanner5 import scan_candlestick_patterns, score_pattern, get_candlestick_signal
    _CANDLE_AVAILABLE = True
except ImportError:
    _CANDLE_AVAILABLE = False
    print("Warning: candlestick_scanner5 not found. Candle group will be disabled.")

# นำเข้า QuantumAllIndicators (สำหรับ Indicator อื่น ๆ)
try:
    from difgeq_all_indicators import QuantumAllIndicators
except ImportError:
    try:
        from quantum_all_indicators import QuantumAllIndicators
    except ImportError:
        # Fallback dummy class
        class QuantumAllIndicators:
            def get_indicator(self, df, code, as_signal=False):
                return pd.Series(0, index=df.index)

class WeightedStrategy30Candle:
    """
    ระบบ 30+1 กลุ่ม (31 กลุ่ม) รวม Candlestick Pattern
    """
    def __init__(self, indicator_engine: QuantumAllIndicators, 
                 candle_config: Optional[Dict] = None,
                 enable_dynamic_weights: bool = True,
                 lookback_performance: int = 50,
                 min_candle_reliability: str = 'Moderate',
                 **kwargs):
        self.engine = indicator_engine
        self.enable_dynamic_weights = enable_dynamic_weights
        self.lookback_performance = lookback_performance
        self.min_candle_reliability = min_candle_reliability

        # รับ threshold จาก kwargs (เพื่อให้เข้ากับ MPN)
        # FIX: default ±30 → ±5 เพราะ group score ช่วง -5..+5, เทรนด์แรงจริง max ~±8 (ดู probe ใน weighted_strategy_30.py)
        self.buy_threshold = kwargs.get('buy_threshold', 5)
        self.sell_threshold = kwargs.get('sell_threshold', -5)

        # กำหนด 30 กลุ่มเดิม
        self.strategy_groups = {
            'Momentum_Classic': ['.RSI', '.STO', '.MOM', '.CCI', '.WILLR'],
            'Momentum_Advanced': ['.CMO', '.FT', '.MASS', '.ULO', '.TRIX'],
            'Stochastic_Suite': ['.STO', '.FSTO', '.SSTO', '.MSTO', '.STOM'],
            'MACD_Suite': ['.MACD', '.MACDO', '.MACDH', '.D_MACD', '.PPO'],
            'ADX_Suite': ['.ADX', '.DIP', '.DIN', '.DX', '.DIO'],
            'Bollinger_Bands': ['.BB', '.BBW', '.BB_PERCENT_B', '.KC', '.ENV'],
            'Volatility_AtR': ['.ATR', '.STD', '.TR', '.CVO', '.SQUEEZE'],
            'MA_Cross_Classic': ['.EMAV', '.SMAV', '.HMAV', '.VIDYA', '.WMA'],
            'MA_Cross_Quantum': ['.SIM_EMAV', '.SIM_SMAV', '.SIM_WSMAV', '.SIM_WEMAV', '.SIM_ESMAV'],
            'Ichimoku_Cloud': ['.ICHIMOKU', '.BMAV', '.TAMAV', '.TSMAV', '.MMAV'],
            'Volume_Flow': ['.OBV', '.PVT', '.MOF', '.ACCDL', '.CMF'],
            'Accum_Dist': ['.ADLINE', '.ADLINEB', '.ADLINEV', '.ADRATIO', '.ADIS'],
            'NVDR_Suite': ['.NVDR', '.NVDR_VAL', '.NVDRAvgPrice', '.NVDR_TRADE_VAL', '.PNVDR_TRADE_VAL'],
            'Cost_Profit': ['.COSTAVG_F', '.COSTAVG_C', '.COSTAVG_B', '.COSTAVG_I', '.RP_F'],
            'Realized_Unrealized': ['.RP_C', '.RP_B', '.RP_I', '.URP_F', '.URP_C'],
            'Quantum_Osc': ['.SIM_RSI', '.SIM_FSTO', '.SIM_MACD', '.SIM_SSTO', '.SIM_WILLR'],
            'Quantum_MA': ['.SIM_PRAB', '.SIM_RSISMAV', '.SIM_QBOOST', '.SIM_QKNN', '.SIM_QRBM'],
            'Quantum_Tunneling': ['.SIM_ADX', '.SIM_ESMAV', '.SIM_WSMAV', '.SIM_WEMAV', '.SIM_ROP'],
            'Fisher_Gator': ['.AO', '.GO', '.AC', '.ACC', '.RBO'],
            'Projection_Reg': ['.FORC', '.ITCP', '.SQAR', '.SLOP', '.RSQ'],
            'Fibonacci_Tools': ['.FIB_RETRACEMENT', '.FIB_PROJECTIONS', '.FIB_ARCS', '.FIB_FAN', '.FIB_TIME'],
            'ZigZag_Fractal': ['.ZIGZAG', '.ZIGZAG_EFIN', '.FRACTALS', '.HML', '.PROC'],
            'Aroon_Chande': ['.AROON', '.AROONO', '.DPO', '.PBO', '.MAVO'],
            'Pivot_Perf': ['.PIVOT', '.PERF', '.PREMIUM', '.PFLUCT', '.AVGOHLC'],
            'Support_Resist': ['.HHV', '.LLV', '.HHP', '.HLP', '.TYP'],
            'Risk_Metrics': ['.ALPHA', '.BETA', '.SHR', '.STR', '.VAR'],
            'Drawdown_Pain': ['.MXD', '.DD', '.PI', '.PR', '.OMG'],
            'Skew_Kurt': ['.KTS', '.SKN', '.SD', '.UCAP', '.DCT'],
            'eFin_Indicators': ['.ROP', '.SIM_ROP', '.PHPC', '.PLPC', '.PHLPC'],
            'News_Sentiment': ['.NEWS', '.HOTNEWS', '.EXCLUSIVE', '.ACTIVITY', '.FPS'],
        }

        # เพิ่มกลุ่มที่ 31: Candlestick Patterns
        if _CANDLE_AVAILABLE:
            self.strategy_groups['Candlestick_Reversal'] = [
                '.CANDLE_HAMMER', '.CANDLE_ENGULFING', '.CANDLE_MORNING_STAR',
                '.CANDLE_EVENING_STAR', '.CANDLE_SHOOTING_STAR'
            ]
        else:
            self.strategy_groups['Candlestick_Reversal'] = []

        # ตั้งค่าน้ำหนักเริ่มต้น (ทุกกลุ่ม = 1.0)
        self.group_weights = {group: 1.0 for group in self.strategy_groups.keys()}

        # ระบบ Dynamic Weight: เก็บ performance history
        if self.enable_dynamic_weights:
            self.performance_history = {group: deque(maxlen=lookback_performance) for group in self.strategy_groups.keys()}

        # ค่า Config สำหรับ Candlestick
        self.candle_config = candle_config or {
            'weight_high': 4.0,
            'weight_moderate': 2.0,
            'weight_low_moderate': 1.0,
            'weight_low': 0.5,
            'reversal_multiplier': 1.5
        }

        # เก็บผลลัพธ์ Candlestick ล่าสุดสำหรับการ debug
        self.last_candle_signal = 0
        self.last_candle_pattern = None
        self.last_candle_confidence = 0.0

    # ------------------------------------------------------------
    # ฟังก์ชันสำหรับ Candlestick Group
    # ------------------------------------------------------------
    def _get_candle_signals(self, df: pd.DataFrame) -> pd.Series:
        """
        สร้าง Series ของสัญญาณจาก 5 รูปแบบแท่งเทียนหลัก
        คืนค่าเป็น Series ที่มีค่า -1,0,1 (สำหรับแต่ละแถว)
        โดยใช้ scanner เพื่อตรวจจับ pattern แต่ละแถว
        """
        if not _CANDLE_AVAILABLE:
            return pd.Series(0, index=df.index)

        # ใช้ข้อมูลทั้งหมด (หรืออย่างน้อย 30 แท่งล่าสุด) 
        # เพื่อให้สัญญาณมีตลอดทั้ง DataFrame
        df_candle = df.copy()
        # เปลี่ยนชื่อคอลัมน์เป็นตัวพิมพ์ใหญ่
        rename_map = {}
        for col in ['open', 'high', 'low', 'close']:
            if col in df_candle.columns:
                rename_map[col] = col.capitalize()
        if rename_map:
            df_candle = df_candle.rename(columns=rename_map)

        # ตรวจสอบว่ามีคอลัมน์ที่จำเป็นครบ
        required = ['Open', 'High', 'Low', 'Close']
        # ถ้าไม่ครบ ให้สร้างจากราคาที่มี
        for col in required:
            if col not in df_candle.columns:
                # ใช้ close แทน
                if 'close' in df.columns:
                    df_candle[col] = df['close']
                else:
                    return pd.Series(0, index=df.index)

        # เรียก scanner เพื่อให้ได้ DataFrame ที่มี pattern
        try:
            scanned = scan_candlestick_patterns(df_candle, add_details=True, point=0.0001)
        except Exception as e:
            # ถ้า scan ล้มเหลว ให้คืนค่า 0 ทั้งหมด
            return pd.Series(0, index=df.index)

        # สร้าง Series ของสัญญาณ
        signals = pd.Series(0, index=df.index)
        if 'Pattern_Signal' in scanned.columns and 'Pattern_Trend' in scanned.columns:
            # ใช้ข้อมูลที่ scanned มี
            for idx in df.index:
                if idx in scanned.index:
                    row = scanned.loc[idx]
                    if row['Pattern_Signal'] != 'No Pattern':
                        # ตรวจสอบ reliability
                        rel = row.get('Pattern_Reliability', 'Low')
                        rel_order = ['Low', 'Low/Moderate', 'Moderate', 'High']
                        if rel in rel_order and rel_order.index(rel) >= rel_order.index(self.min_candle_reliability):
                            if row['Pattern_Trend'] == 'Bullish':
                                signals.loc[idx] = 1
                            elif row['Pattern_Trend'] == 'Bearish':
                                signals.loc[idx] = -1
        # FIX: อัปเดต last_candle_* จากแท่งล่าสุด (เดิมไม่เคยถูกอัปเดต → report เป็น 0 ตลอด)
        try:
            last_idx = df.index[-1]
            self.last_candle_signal = int(signals.loc[last_idx])
            if self.last_candle_signal != 0 and 'Pattern_Signal' in scanned.columns:
                row = scanned.loc[last_idx]
                self.last_candle_pattern = row.get('Pattern_Signal', None)
                self.last_candle_confidence = float(row.get('Pattern_Reliability_Score',
                                                            row.get('Pattern_Score', 0.0)))
            else:
                self.last_candle_pattern = None
                self.last_candle_confidence = 0.0
        except Exception:
            pass

        return signals

    # ------------------------------------------------------------
    # ฟังก์ชันหลัก
    # ------------------------------------------------------------
    def compute_group_scores(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        คำนวณคะแนนของแต่ละกลุ่ม (31 กลุ่ม) โดยแต่ละกลุ่มมีค่าระหว่าง -5 ถึง +5
        รวมกลุ่ม Candlestick ด้วย
        """
        scores = {}
        for group_name, indicators in self.strategy_groups.items():
            if group_name == 'Candlestick_Reversal':
                # กลุ่มนี้ใช้การสแกนแท่งเทียนโดยตรง
                candle_signal = self._get_candle_signals(df)
                # คะแนนของกลุ่มเป็นสัญญาณรวมคูณ 5 (ให้มีช่วง -5 ถึง +5)
                group_score = candle_signal * 5
                scores[group_name] = group_score
                continue

            # กลุ่มอื่น ๆ ใช้ Indicator ตามปกติ
            group_score = pd.Series(0.0, index=df.index)
            valid_count = 0
            for code in indicators:
                try:
                    signal_series = self.engine.get_indicator(df, code, as_signal=True)
                    signal_series = signal_series.fillna(0)
                    group_score += signal_series
                    valid_count += 1
                except Exception:
                    # ถ้าหา indicator ไม่เจอ ให้ข้ามไป (ไม่พิมพ์ข้อความเพื่อไม่ให้รบกวน)
                    continue
            if valid_count >= 3:
                scores[group_name] = group_score
            else:
                scores[group_name] = pd.Series(0.0, index=df.index)

        return pd.DataFrame(scores, index=df.index)

    def compute_weighted_total(self, df: pd.DataFrame, update_weights: bool = False) -> pd.Series:
        """
        คำนวณคะแนนถ่วงน้ำหนักรวมจากทุกกลุ่ม
        ถ้า update_weights=True จะปรับน้ำหนักตามประสิทธิภาพล่าสุด
        """
        group_scores_df = self.compute_group_scores(df)

        # ถ้าต้องการปรับน้ำหนักแบบไดนามิก
        if self.enable_dynamic_weights and update_weights and len(df) >= self.lookback_performance:
            self._update_weights(group_scores_df, df)

        # คำนวณผลรวมถ่วงน้ำหนัก
        weighted_sum = pd.Series(0.0, index=df.index)
        for group in group_scores_df.columns:
            weight = self.group_weights.get(group, 1.0)
            weighted_sum += group_scores_df[group] * weight

        return weighted_sum

    def _update_weights(self, group_scores_df: pd.DataFrame, df: pd.DataFrame):
        """
        ปรับน้ำหนักของแต่ละกลุ่มตามประสิทธิภาพที่ผ่านมา
        ใช้หลักการ: กลุ่มที่ให้สัญญาณถูกต้อง (เทียบกับราคาที่เกิดขึ้นจริง) จะได้น้ำหนักเพิ่ม
        """
        # ใช้ราคาปิดในอนาคต 1 แท่งเป็นเป้าหมาย
        if len(df) < 5:
            return
        # FIX: รองรับคอลัมน์ close/Close (เดิม df['close'] พังถ้าคอลัมน์เป็นตัวใหญ่)
        close_col = None
        for c in ('close', 'Close', 'CLOSE'):
            if c in df.columns:
                close_col = c
                break
        if close_col is None:
            return
        future_returns = df[close_col].pct_change().shift(-1).fillna(0)
        lookback = min(self.lookback_performance, len(df)-2)
        if lookback < 2:
            return
        recent_idx = df.index[-lookback-1:-1]

        for group in group_scores_df.columns:
            group_scores = group_scores_df[group].loc[recent_idx]
            signal_dir = np.sign(group_scores)
            actual_dir = np.sign(future_returns.loc[recent_idx])
            correct = (signal_dir == actual_dir) & (signal_dir != 0)
            accuracy = correct.mean() if len(correct) > 0 else 0.5
            adjustment = (accuracy - 0.5) * 0.2
            old_weight = self.group_weights.get(group, 1.0)
            new_weight = max(0.5, min(2.0, old_weight + adjustment))
            self.group_weights[group] = new_weight

    def get_signal(self, df: pd.DataFrame, use_candle_confirmation: bool = True) -> pd.Series:
        """
        คืนค่าสัญญาณรวม: 1 = BUY, -1 = SELL, 0 = NO TRADE
        ถ้า use_candle_confirmation=True จะใช้สัญญาณแท่งเทียนเป็นตัวกรองเพิ่ม
        """
        total_score = self.compute_weighted_total(df, update_weights=False)
        smooth_score = total_score.rolling(window=5, min_periods=1).mean()

        signal = pd.Series(0, index=df.index)

        buy_condition = smooth_score > self.buy_threshold
        sell_condition = smooth_score < self.sell_threshold

        if use_candle_confirmation and _CANDLE_AVAILABLE:
            candle_series = self._get_candle_signals(df)
            conflict_buy = (buy_condition) & (candle_series == -1)
            conflict_sell = (sell_condition) & (candle_series == 1)
            buy_condition = buy_condition & ~conflict_buy
            sell_condition = sell_condition & ~conflict_sell

        signal[buy_condition] = 1
        signal[sell_condition] = -1

        return signal

    def get_detailed_report(self, df: pd.DataFrame) -> dict:
        """
        รายงานละเอียดพร้อมคะแนนกลุ่มและสัญญาณแท่งเทียน
        """
        group_scores = self.compute_group_scores(df)
        total_score = self.compute_weighted_total(df, update_weights=False)
        final_signal = self.get_signal(df, use_candle_confirmation=True)

        latest_idx = df.index[-1]
        latest_group = group_scores.iloc[-1].to_dict()

        candle_info = {
            'signal': self.last_candle_signal,
            'pattern': self.last_candle_pattern,
            'confidence': self.last_candle_confidence
        }

        return {
            'timestamp': latest_idx,
            'total_score': total_score.iloc[-1],
            'signal': final_signal.iloc[-1],
            'signal_text': 'BUY' if final_signal.iloc[-1] == 1 else ('SELL' if final_signal.iloc[-1] == -1 else 'NEUTRAL'),
            'group_scores': latest_group,
            'top_bullish_groups': sorted(latest_group.items(), key=lambda x: x[1], reverse=True)[:5],
            'top_bearish_groups': sorted(latest_group.items(), key=lambda x: x[1])[:5],
            'candle': candle_info,
            'weights': self.group_weights.copy()
        }

# ==================== ตัวอย่างการใช้งาน ====================
if __name__ == "__main__":
    import numpy as np
    import pandas as pd
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=300, freq='H')
    price = 100 + np.cumsum(np.random.randn(300) * 0.1)
    df = pd.DataFrame({
        'open': price + np.random.randn(300)*0.02,
        'high': price + np.abs(np.random.randn(300)*0.05),
        'low': price - np.abs(np.random.randn(300)*0.05),
        'close': price + np.random.randn(300)*0.02,
        'tick_volume': np.random.randint(1000, 10000, 300)
    }, index=dates)

    indicator = QuantumAllIndicators(db_path='test.db')
    strategy = WeightedStrategy30Candle(indicator, min_candle_reliability='Moderate')
    signal = strategy.get_signal(df)
    report = strategy.get_detailed_report(df)

    print("=== สัญญาณล่าสุด ===")
    print(f"สัญญาณ: {report['signal_text']}")
    print(f"คะแนนรวม: {report['total_score']:.2f}")
    print(f"Candle Pattern: {report['candle']['pattern']} (conf={report['candle']['confidence']:.2f})")
    print("\n5 กลุ่มที่ bullish ที่สุด:")
    for g, s in report['top_bullish_groups']:
        print(f"  {g}: {s:.2f}")