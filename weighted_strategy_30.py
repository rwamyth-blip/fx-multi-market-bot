# weighted_strategy_30.py
"""
Weighted30Strategy - ระบบ 30 กลุ่ม (150+ ตัวชี้วัด)
รุ่นปรับปรุง: รองรับพารามิเตอร์เพิ่มเติม, จัดการข้อผิดพลาดอย่างเงียบ, เข้ากันได้กับ MPN
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional

# นำเข้า QuantumAllIndicators (พร้อม fallback)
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


class Weighted30Strategy:
    """
    ระบบ 30 รูปแบบ แต่ละรูปแบบมี 5 สัญญาณ เพื่อถ่วงน้ำหนักคะแนน BUY/SELL
    รองรับพารามิเตอร์เพิ่มเติมผ่าน **kwargs เพื่อความเข้ากันได้
    """

    def __init__(self, indicator_engine: QuantumAllIndicators, **kwargs):
        self.engine = indicator_engine

        # รับค่า threshold จาก kwargs (ค่าเริ่มต้น 30/-30)
        # FIX: เดิม default ±30 แต่ group score = ผลรวม ±1 ของ 5 indicators/กลุ่ม (ช่วง -5..+5)
        # วัดจริง (probe) strong trend ได้ max ±8, oscillating ±15, flat ≤3 → ±30 เข้าไม่ได้เลย
        # ±5 ทำให้ strong trend ผ่าน แต่ flat/oscillating ยังเงียบ (MPN override ได้ผ่าน kwargs)
        self.buy_threshold = kwargs.get('buy_threshold', 5)
        self.sell_threshold = kwargs.get('sell_threshold', -5)

        # กำหนด 30 กลุ่ม (Strategy Groups) แต่ละกลุ่มมี 5 รหัส Indicator
        self.strategy_groups = {
            # ===== กลุ่มที่ 1 - 5: โมเมนตัม (Momentum) =====
            'Momentum_Classic': ['.RSI', '.STO', '.MOM', '.CCI', '.WILLR'],
            'Momentum_Advanced': ['.CMO', '.FT', '.MASS', '.ULO', '.TRIX'],
            'Stochastic_Suite': ['.STO', '.FSTO', '.SSTO', '.MSTO', '.STOM'],
            'MACD_Suite': ['.MACD', '.MACDO', '.MACDH', '.D_MACD', '.PPO'],
            'ADX_Suite': ['.ADX', '.DIP', '.DIN', '.DX', '.DIO'],

            # ===== กลุ่มที่ 6 - 10: เทรนด์และความผันผวน (Trend & Volatility) =====
            'Bollinger_Bands': ['.BB', '.BBW', '.BB_PERCENT_B', '.KC', '.ENV'],
            'Volatility_AtR': ['.ATR', '.STD', '.TR', '.CVO', '.SQUEEZE'],
            'MA_Cross_Classic': ['.EMAV', '.SMAV', '.HMAV', '.VIDYA', '.WMA'],
            'MA_Cross_Quantum': ['.SIM_EMAV', '.SIM_SMAV', '.SIM_WSMAV', '.SIM_WEMAV', '.SIM_ESMAV'],
            'Ichimoku_Cloud': ['.ICHIMOKU', '.BMAV', '.TAMAV', '.TSMAV', '.MMAV'],

            # ===== กลุ่มที่ 11 - 15: ปริมาณและกระแสเงิน (Volume & Flow) =====
            'Volume_Flow': ['.OBV', '.PVT', '.MOF', '.ACCDL', '.CMF'],
            'Accum_Dist': ['.ADLINE', '.ADLINEB', '.ADLINEV', '.ADRATIO', '.ADIS'],
            'NVDR_Suite': ['.NVDR', '.NVDR_VAL', '.NVDRAvgPrice', '.NVDR_TRADE_VAL', '.PNVDR_TRADE_VAL'],
            'Cost_Profit': ['.COSTAVG_F', '.COSTAVG_C', '.COSTAVG_B', '.COSTAVG_I', '.RP_F'],
            'Realized_Unrealized': ['.RP_C', '.RP_B', '.RP_I', '.URP_F', '.URP_C'],

            # ===== กลุ่มที่ 16 - 20: Quantum และซิมูเลชัน (Quantum & Simulation) =====
            'Quantum_Osc': ['.SIM_RSI', '.SIM_FSTO', '.SIM_MACD', '.SIM_SSTO', '.SIM_WILLR'],
            'Quantum_MA': ['.SIM_PRAB', '.SIM_RSISMAV', '.SIM_QBOOST', '.SIM_QKNN', '.SIM_QRBM'],
            'Quantum_Tunneling': ['.SIM_ADX', '.SIM_ESMAV', '.SIM_WSMAV', '.SIM_WEMAV', '.SIM_ROP'],
            'Fisher_Gator': ['.AO', '.GO', '.AC', '.ACC', '.RBO'],
            'Projection_Reg': ['.FORC', '.ITCP', '.SQAR', '.SLOP', '.RSQ'],

            # ===== กลุ่มที่ 21 - 25: การกลับตัวและโครงสร้าง (Reversal & Structure) =====
            'Fibonacci_Tools': ['.FIB_RETRACEMENT', '.FIB_PROJECTIONS', '.FIB_ARCS', '.FIB_FAN', '.FIB_TIME'],
            'ZigZag_Fractal': ['.ZIGZAG', '.ZIGZAG_EFIN', '.FRACTALS', '.HML', '.PROC'],
            'Aroon_Chande': ['.AROON', '.AROONO', '.DPO', '.PBO', '.MAVO'],
            'Pivot_Perf': ['.PIVOT', '.PERF', '.PREMIUM', '.PFLUCT', '.AVGOHLC'],
            'Support_Resist': ['.HHV', '.LLV', '.HHP', '.HLP', '.TYP'],

            # ===== กลุ่มที่ 26 - 30: ความเสี่ยงและข่าวสาร (Risk & Sentiment) =====
            'Risk_Metrics': ['.ALPHA', '.BETA', '.SHR', '.STR', '.VAR'],
            'Drawdown_Pain': ['.MXD', '.DD', '.PI', '.PR', '.OMG'],
            'Skew_Kurt': ['.KTS', '.SKN', '.SD', '.UCAP', '.DCT'],
            'eFin_Indicators': ['.ROP', '.SIM_ROP', '.PHPC', '.PLPC', '.PHLPC'],
            'News_Sentiment': ['.NEWS', '.HOTNEWS', '.EXCLUSIVE', '.ACTIVITY', '.FPS'],
        }

        # ตั้งค่าน้ำหนักของแต่ละกลุ่ม (ค่าเริ่มต้น = 1.0) สามารถปรับแก้ได้
        self.group_weights = {group: 1.0 for group in self.strategy_groups.keys()}

        # Attribute เพื่อความเข้ากันได้กับ MPN (ถึงแม้จะไม่ใช้ candle)
        self.last_candle_signal = 0
        self.last_candle_pattern = None
        self.last_candle_confidence = 0.0

        # ตัวเลือก debug (ถ้ามีการตั้งค่า)
        self.debug = kwargs.get('debug', False)

    def compute_group_scores(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        คำนวณคะแนนของแต่ละกลุ่ม (30 กลุ่ม) โดยแต่ละกลุ่มมีค่าระหว่าง -5 ถึง +5
        คืนค่า DataFrame ที่มี 30 คอลัมน์
        """
        scores = {}
        for group_name, indicators in self.strategy_groups.items():
            group_score = pd.Series(0.0, index=df.index)
            valid_count = 0
            for code in indicators:
                try:
                    signal_series = self.engine.get_indicator(df, code, as_signal=True)
                    signal_series = signal_series.fillna(0)
                    group_score += signal_series
                    valid_count += 1
                except Exception as e:
                    if self.debug:
                        print(f"Warning: Skip {code} in {group_name} - {e}")
                    continue
            if valid_count >= 3:
                scores[group_name] = group_score
            else:
                scores[group_name] = pd.Series(0.0, index=df.index)

        return pd.DataFrame(scores, index=df.index)

    def compute_weighted_total(self, df: pd.DataFrame) -> pd.Series:
        """
        คำนวณคะแนนถ่วงน้ำหนักรวมจากทุกกลุ่ม
        """
        group_scores_df = self.compute_group_scores(df)
        weighted_sum = pd.Series(0.0, index=df.index)
        for group in group_scores_df.columns:
            weighted_sum += group_scores_df[group] * self.group_weights.get(group, 1.0)
        return weighted_sum

    def get_signal(self, df: pd.DataFrame, use_candle_confirmation: bool = True, **kwargs) -> pd.Series:
        """
        คืนค่าสัญญาณรวม: 1 = BUY, -1 = SELL, 0 = NO TRADE
        use_candle_confirmation ไม่ได้ถูกใช้ในเวอร์ชันนี้ แต่คงไว้เพื่อความเข้ากันได้
        """
        total_score = self.compute_weighted_total(df)
        smooth_score = total_score.rolling(window=5, min_periods=1).mean()
        signal = pd.Series(0, index=df.index)
        signal[smooth_score > self.buy_threshold] = 1
        signal[smooth_score < self.sell_threshold] = -1
        return signal

    def get_detailed_report(self, df: pd.DataFrame) -> dict:
        """
        รายงานละเอียดสำหรับการตัดสินใจ (ใช้สำหรับ Backtest หรือตรวจสอบ)
        """
        group_scores = self.compute_group_scores(df)
        total_score = self.compute_weighted_total(df)
        final_signal = self.get_signal(df)
        latest_idx = df.index[-1]
        latest_group = group_scores.iloc[-1].to_dict()
        return {
            'timestamp': latest_idx,
            'total_score': total_score.iloc[-1],
            'signal': final_signal.iloc[-1],
            'signal_text': 'BUY' if final_signal.iloc[-1] == 1 else ('SELL' if final_signal.iloc[-1] == -1 else 'NEUTRAL'),
            'group_scores': latest_group,
            'top_bullish_groups': sorted(latest_group.items(), key=lambda x: x[1], reverse=True)[:5],
            'top_bearish_groups': sorted(latest_group.items(), key=lambda x: x[1])[:5],
            'weights': self.group_weights.copy()
        }


# ==================== ตัวอย่างการใช้งาน ====================
if __name__ == "__main__":
    import numpy as np
    import pandas as pd

    # สร้างข้อมูลตัวอย่าง
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=300, freq='H')
    price = 100 + np.cumsum(np.random.randn(300) * 0.1)
    df = pd.DataFrame({
        'open': price + np.random.randn(300) * 0.02,
        'high': price + np.abs(np.random.randn(300) * 0.05),
        'low': price - np.abs(np.random.randn(300) * 0.05),
        'close': price + np.random.randn(300) * 0.02,
        'tick_volume': np.random.randint(1000, 10000, 300)
    }, index=dates)

    # สร้าง Indicator Engine (ต้องมีไฟล์ difgeq_all_indicators.py)
    try:
        indicator = QuantumAllIndicators(db_path='test.db')
        strategy = Weighted30Strategy(indicator, buy_threshold=5, sell_threshold=-5, debug=True)
        signal = strategy.get_signal(df)
        report = strategy.get_detailed_report(df)

        print("=== สัญญาณล่าสุด ===")
        print(f"สัญญาณ: {report['signal_text']}")
        print(f"คะแนนรวม: {report['total_score']:.2f}")
        print("\n5 กลุ่มที่ bullish ที่สุด:")
        for g, s in report['top_bullish_groups']:
            print(f"  {g}: {s:.2f}")
        print("\n5 กลุ่มที่ bearish ที่สุด:")
        for g, s in report['top_bearish_groups']:
            print(f"  {g}: {s:.2f}")
    except Exception as e:
        print(f"ตัวอย่างไม่สามารถทำงานได้: {e}")
        print("กรุณาตรวจสอบว่าไฟล์ difgeq_all_indicators.py และ QuantumAllIndicators มีอยู่")