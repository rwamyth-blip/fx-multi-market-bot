# difgeq_all_indicators.py
# Version: Fixed signal conversion for all indicator types
import pandas as pd
import numpy as np
from typing import Dict


def _pick_volume_col(df: pd.DataFrame, preferred: str = 'tick_volume') -> str:
    """เลือกคอลัมน์ volume ที่มีอยู่จริงใน df (รองรับ tick_volume / volume / real_volume)
    MPN_EA.fetch_data() จะ rename tick_volume -> volume ก่อนส่งให้ analyzers
    คืน '' เมื่อไม่มีคอลัมน์ volume เลย เพื่อให้ผู้เรียกแจ้ง error ที่ชัดเจน
    (เดิมคืนชื่อเดิม แล้ว OBV/MFI/PVT พังด้วย KeyError หรือคำนวณด้วย volume คงที่)"""
    if preferred in df.columns:
        return preferred
    for alt in ('tick_volume', 'volume', 'real_volume'):
        if alt in df.columns:
            return alt
    return ''

# ------------------------------------------------------------
# 1. พยายามนำเข้า QuantumMT5Indicators (ซึ่งตอนนี้มี momentum & trix)
# ------------------------------------------------------------
try:
    import QuantumMT5Indicators as qm
    _HAS_QUANTUM = True
except ImportError:
    _HAS_QUANTUM = False
    print("⚠️ QuantumMT5Indicators not found, using built‑in fallbacks.")
    # Fallback Minimal (ใช้ pandas ล้วน)
    class Fallback:
        @staticmethod
        def rsi(df, period=14, price_col='close'):
            delta = df[price_col].diff()
            gain = (delta.where(delta > 0, 0)).rolling(period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
            rs = gain / (loss + 1e-10)
            return 100 - (100 / (1 + rs))
        @staticmethod
        def stochastic(df, k_period=5, d_period=3, slowing=3):
            low_min = df['low'].rolling(k_period).min()
            high_max = df['high'].rolling(k_period).max()
            raw_k = 100 * (df['close'] - low_min) / (high_max - low_min + 1e-10)
            k = raw_k.rolling(slowing).mean()
            d = k.rolling(d_period).mean()
            return pd.DataFrame({'Main': k, 'Signal': d})
        @staticmethod
        def macd(df, fast_period=12, slow_period=26, signal_period=9):
            ema_f = df['close'].ewm(span=fast_period, adjust=False).mean()
            ema_s = df['close'].ewm(span=slow_period, adjust=False).mean()
            macd_line = ema_f - ema_s
            signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()
            return pd.DataFrame({'MACD': macd_line, 'Signal': signal_line})
        @staticmethod
        def momentum(df, period=14):
            return df['close'] - df['close'].shift(period)
        @staticmethod
        def williams_r(df, period=14):
            high = df['high'].rolling(period).max()
            low = df['low'].rolling(period).min()
            return -100 * (high - df['close']) / (high - low + 1e-10)
        @staticmethod
        def trix(df, period=15):
            ema1 = df['close'].ewm(span=period, adjust=False).mean()
            ema2 = ema1.ewm(span=period, adjust=False).mean()
            ema3 = ema2.ewm(span=period, adjust=False).mean()
            return (ema3 - ema3.shift(1)) / (ema3.shift(1) + 1e-10) * 100
        @staticmethod
        def adx(df, period=14):
            # simplified ADX (fallback)
            return pd.DataFrame({'ADX': 20, '+DI': 20, '-DI': 20}, index=df.index)
        @staticmethod
        def bollinger_bands(df, period=20, deviations=2):
            mid = df['close'].rolling(period).mean()
            std = df['close'].rolling(period).std()
            return pd.DataFrame({'Middle': mid, 'Upper': mid + deviations*std, 'Lower': mid - deviations*std})
        @staticmethod
        def awesome_oscillator(df, fast_period=5, slow_period=34):
            median = (df['high'] + df['low']) / 2
            return median.rolling(fast_period).mean() - median.rolling(slow_period).mean()
        @staticmethod
        def cci(df, period=14, price_col='typical'):
            if price_col == 'typical':
                price = (df['high'] + df['low'] + df['close']) / 3
            else:
                price = df[price_col]
            sma = price.rolling(period).mean()
            mad = price.rolling(period).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
            return (price - sma) / (0.015 * mad + 1e-10)
        @staticmethod
        def mfi(df, period=14, volume_col='tick_volume'):
            typical = (df['high'] + df['low'] + df['close']) / 3
            raw = typical * df[_pick_volume_col(df, volume_col)]
            pos = raw.where(typical > typical.shift(), 0)
            neg = raw.where(typical < typical.shift(), 0)
            pos_sum = pos.rolling(period).sum()
            neg_sum = neg.rolling(period).sum()
            ratio = pos_sum / (neg_sum + 1e-10)
            return 100 - (100 / (1 + ratio))
        @staticmethod
        def obv(df, volume_col='tick_volume'):
            return (np.sign(df['close'].diff()) * df[_pick_volume_col(df, volume_col)]).fillna(0).cumsum()
        @staticmethod
        def parabolic_sar(df, step=0.02, maximum=0.2):
            # fallback
            return df['close']
        @staticmethod
        def zigzag(df, depth=12, deviation=5, backstep=3):
            return pd.Series(np.nan, index=df.index)
    
    # ถ้า import ไม่ได้ ให้ใช้ Fallback เป็น qm
    qm = Fallback()

# ------------------------------------------------------------
# 2. Class QuantumAllIndicators (ใช้ qm โดยตรง)
# ------------------------------------------------------------
class QuantumAllIndicators:
    def __init__(self, db_path=None):
        self.db_path = db_path
        self._reported_errors = set()
        self._init_map()

    def _init_map(self):
        self.map = {}

        # ----- RSI -----
        def _rsi(df, **kwargs):
            return qm.rsi(df, period=kwargs.get('period', 14))
        self.map['.RSI'] = (_rsi, {})

        # ----- Stochastic -----
        def _stoch(df, **kwargs):
            st = qm.stochastic(df, k_period=kwargs.get('k',5), d_period=kwargs.get('d',3), slowing=kwargs.get('slowing',3))
            return st['Main']
        self.map['.STO'] = (_stoch, {})
        self.map['.FSTO'] = (_stoch, {'k':5,'d':3,'slowing':1})
        self.map['.SSTO'] = (_stoch, {'k':5,'d':3,'slowing':3})
        self.map['.MSTO'] = (_stoch, {'k':9,'d':3,'slowing':3})

        # ----- Momentum (ใช้ qm.momentum ซึ่งมีแล้ว) -----
        def _mom(df, **kwargs):
            return qm.momentum(df, period=kwargs.get('period',14))
        self.map['.MOM'] = (_mom, {})

        # ----- Williams %R -----
        def _willr(df, **kwargs):
            return qm.williams_r(df, period=kwargs.get('period',14))
        self.map['.WILLR'] = (_willr, {})

        # ----- TRIX (ใช้ qm.trix) -----
        def _trix_func(df, **kwargs):
            return qm.trix(df, period=kwargs.get('period',15))
        self.map['.TRIX'] = (_trix_func, {})

        # ----- MACD (ใช้ fast_period, slow_period, signal_period) -----
        def _macd_func(df, **kwargs):
            res = qm.macd(df, fast_period=kwargs.get('fast_period',12),
                          slow_period=kwargs.get('slow_period',26),
                          signal_period=kwargs.get('signal_period',9))
            return res['MACD']
        self.map['.MACD'] = (_macd_func, {})
        self.map['.MACDO'] = (_macd_func, {})
        def _macd_hist(df, **kwargs):
            res = qm.macd(df, fast_period=12, slow_period=26, signal_period=9)
            return res['MACD'] - res['Signal']
        self.map['.MACDH'] = (_macd_hist, {})
        def _dmacd(df, **kwargs):
            m1 = qm.macd(df, fast_period=12, slow_period=26)['MACD']
            m2 = qm.macd(df, fast_period=20, slow_period=50)['MACD']
            return m1 - m2
        self.map['.D_MACD'] = (_dmacd, {})
        def _ppo(df, **kwargs):
            fast = df['close'].ewm(span=12, adjust=False).mean()
            slow = df['close'].ewm(span=26, adjust=False).mean()
            return 100 * (fast - slow) / (slow + 1e-10)
        self.map['.PPO'] = (_ppo, {})

        # ----- ADX -----
        def _adx_func(df, **kwargs):
            return qm.adx(df, period=kwargs.get('period',14))['ADX']
        self.map['.ADX'] = (_adx_func, {})
        def _dip(df, **kwargs):
            return qm.adx(df, period=14)['+DI']
        self.map['.DIP'] = (_dip, {})
        def _din(df, **kwargs):
            return qm.adx(df, period=14)['-DI']
        self.map['.DIN'] = (_din, {})
        def _dx(df, **kwargs):
            a = qm.adx(df, period=14)
            return 100 * abs(a['+DI'] - a['-DI']) / (a['+DI'] + a['-DI'] + 1e-10)
        self.map['.DX'] = (_dx, {})
        def _dio(df, **kwargs):
            a = qm.adx(df, period=14)
            return a['+DI'] - a['-DI']
        self.map['.DIO'] = (_dio, {})

        # ----- Bollinger Bands -----
        def _bb(df, **kwargs):
            bb = qm.bollinger_bands(df, period=20, deviations=2)
            return bb['Middle']
        self.map['.BB'] = (_bb, {})
        def _bbw(df, **kwargs):
            bb = qm.bollinger_bands(df, period=20, deviations=2)
            return (bb['Upper'] - bb['Lower']) / (bb['Middle'] + 1e-10)
        self.map['.BBW'] = (_bbw, {})
        def _bb_pct(df, **kwargs):
            bb = qm.bollinger_bands(df, period=20, deviations=2)
            return (df['close'] - bb['Lower']) / (bb['Upper'] - bb['Lower'] + 1e-10)
        self.map['.BB_PERCENT_B'] = (_bb_pct, {})

        # ----- Awesome Oscillator (ใช้ fast_period, slow_period) -----
        def _ao(df, **kwargs):
            return qm.awesome_oscillator(df, fast_period=5, slow_period=34)
        self.map['.AO'] = (_ao, {})

        # ----- CCI -----
        def _cci_func(df, **kwargs):
            return qm.cci(df, period=14, price_col='typical')
        self.map['.CCI'] = (_cci_func, {})

        # ----- MFI -----
        def _mfi_func(df, **kwargs):
            volume_col = _pick_volume_col(df, 'tick_volume')
            if not volume_col:
                raise ValueError("no volume column (need volume/tick_volume/real_volume)")
            return qm.mfi(df, period=14, volume_col=volume_col)
        self.map['.MFI'] = (_mfi_func, {})

        # ----- OBV / PVT -----
        def _obv_func(df, **kwargs):
            volume_col = _pick_volume_col(df, 'tick_volume')
            if not volume_col:
                raise ValueError("no volume column (need volume/tick_volume/real_volume)")
            return qm.obv(df, volume_col=volume_col)
        self.map['.OBV'] = (_obv_func, {})
        self.map['.PVT'] = (_obv_func, {})

        # ----- Parabolic SAR -----
        def _parabolic_sar(df, **kwargs):
            return qm.parabolic_sar(df, step=0.02, maximum=0.2)
        self.map['.SIM_PRAB'] = (_parabolic_sar, {})

        # ----- ZigZag -----
        def _zigzag_func(df, **kwargs):
            return qm.zigzag(df, depth=12, deviation=5, backstep=3)
        self.map['.ZIGZAG'] = (_zigzag_func, {})
        self.map['.ZIGZAG_EFIN'] = (_zigzag_func, {})

        # ----- ตัวอื่น ๆ (fallback ให้คืนค่า 0) -----
        default_func = lambda df, **kw: pd.Series(0, index=df.index)
        extra_codes = [
            '.STOM', '.CMO', '.FT', '.MASS', '.ULO', '.SIM_RSI', '.SIM_FSTO', '.SIM_MACD', '.SIM_SSTO', '.SIM_WILLR',
            '.SIM_RSISMAV', '.SIM_QBOOST', '.SIM_ADX', '.AROON', '.AROONO', '.GO', '.AC', '.ACC', '.RBO', '.FORC', '.ITCP',
            '.SQAR', '.SLOP', '.RSQ', '.FIB_RETRACEMENT', '.FIB_PROJECTIONS', '.FIB_ARCS', '.FIB_FAN', '.FIB_TIME',
            '.FRACTALS', '.HML', '.PROC', '.PIVOT', '.PERF', '.PREMIUM', '.PFLUCT', '.AVGOHLC', '.HHV', '.LLV', '.HHP',
            '.HLP', '.TYP', '.ALPHA', '.BETA', '.SHR', '.STR', '.VAR', '.MXD', '.DD', '.PI', '.PR', '.OMG', '.KTS', '.SKN',
            '.SD', '.UCAP', '.DCT', '.ROP', '.SIM_ROP', '.PHPC', '.PLPC', '.PHLPC', '.FPS', '.NEWS', '.HOTNEWS', '.EXCLUSIVE',
            '.ACTIVITY', '.KC', '.ENV', '.ATR', '.STD', '.TR', '.CVO', '.SQUEEZE', '.EMAV', '.SMAV', '.HMAV', '.VIDYA',
            '.WMA', '.ICHIMOKU', '.BMAV', '.TAMAV', '.TSMAV', '.MMAV', '.ACCDL', '.CMF', '.ADLINE', '.ADLINEB', '.ADLINEV',
            '.ADRATIO', '.ADIS', '.NVDR', '.NVDR_VAL', '.NVDRAvgPrice', '.NVDR_TRADE_VAL', '.PNVDR_TRADE_VAL', '.COSTAVG_F',
            '.COSTAVG_C', '.COSTAVG_B', '.COSTAVG_I', '.RP_F', '.RP_C', '.RP_B', '.RP_I', '.URP_F', '.URP_C',
            '.SIM_EMAV', '.SIM_SMAV', '.SIM_WSMAV', '.SIM_WEMAV', '.SIM_ESMAV'
        ]
        for code in extra_codes:
            if code not in self.map:
                self.map[code] = (default_func, {})

    # ------------------------------------------------------------
    def get_indicator(self, df: pd.DataFrame, code: str, as_signal: bool = False) -> pd.Series:
        """
        คำนวณ indicator ตามรหัส
        - as_signal=True: คืนค่า -1,0,1 (signal)
        - as_signal=False: คืนค่าต่อเนื่อง (0-100 หรือค่าจริง)
        """
        if code not in self.map:
            raise ValueError(f"Indicator {code} not found")
        func, params = self.map[code]
        try:
            result = func(df, **params)
            if isinstance(result, pd.Series):
                pass
            elif isinstance(result, pd.DataFrame):
                result = result.iloc[:, 0]
            else:
                result = pd.Series(result, index=df.index)
            if len(result) < len(df):
                missing = len(df) - len(result)
                result = pd.concat([pd.Series([np.nan]*missing, index=df.index[:missing]), result])
                result.index = df.index
        except Exception as e:
            # รายงานครั้งเดียวต่อ indicator ต่อ engine ไม่ให้ท่วม log ทุก symbol
            if code not in self._reported_errors:
                print(f"Error calculating {code}: {e}")
                self._reported_errors.add(code)
            result = pd.Series(0, index=df.index)

        # ถ้าไม่ต้องการสัญญาณ ให้คืนค่าต่อเนื่อง
        if not as_signal:
            return result.fillna(0)

        # ---- แปลงเป็นสัญญาณ -1,0,1 ตามประเภทของ Indicator ----
        # กำหนดประเภทของ indicator จาก code
        code_upper = code.upper()
        
        # 1. Overbought/Oversold oscillators (มีขอบเขตบน-ล่าง)
        if code_upper in ['.RSI', '.STO', '.FSTO', '.SSTO', '.MSTO', '.MFI', '.CCI', '.WILLR']:
            signal = pd.Series(0, index=df.index)
            if code_upper in ['.RSI', '.MFI']:
                ob = 70 if code_upper != '.MFI' else 80
                os = 30 if code_upper != '.MFI' else 20
            elif code_upper in ['.STO', '.FSTO', '.SSTO', '.MSTO']:
                ob = 80
                os = 20
            elif code_upper == '.WILLR':
                ob = -20
                os = -80
            elif code_upper == '.CCI':
                ob = 100
                os = -100
            else:
                ob = 70
                os = 30
            
            if code_upper == '.WILLR':
                signal[result < ob] = -1   # overbought (negative)
                signal[result > os] = 1    # oversold (positive)
            else:
                signal[result > ob] = -1   # overbought -> sell
                signal[result < os] = 1    # oversold -> buy
            return signal.fillna(0).astype(int)

        # 2. Momentum-based indicators (ใช้เครื่องหมาย)
        elif code_upper in ['.MOM', '.AO', '.MACD', '.MACDO', '.MACDH', '.PPO', '.TRIX', '.D_MACD']:
            # ถ้าเป็น MACD Histogram ให้ใช้เครื่องหมาย
            if code_upper == '.MACDH':
                signal = result.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
            else:
                # สำหรับ MACD line, AO, PPO ใช้เครื่องหมาย
                signal = result.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
            return signal.fillna(0).astype(int)

        # 3. Volume-based (ใช้แนวโน้ม)
        elif code_upper in ['.OBV', '.PVT']:
            # เปรียบเทียบค่าปัจจุบันกับค่าก่อนหน้า
            diff = result.diff()
            signal = pd.Series(0, index=df.index)
            signal[diff > 0] = 1
            signal[diff < 0] = -1
            return signal.fillna(0).astype(int)

        # 4. ADX และ Directional Indicators (ใช้ +DI และ -DI)
        elif code_upper in ['.ADX', '.DIP', '.DIN', '.DX', '.DIO']:
            # สำหรับ ADX ไม่ควรใช้เป็นสัญญาณโดยตรง ใช้ +DI/-DI แทน
            if code_upper == '.ADX':
                # ADX > 25 บ่งชี้เทรนด์ แต่ไม่บอกทิศทาง เราให้เป็นกลาง
                return pd.Series(0, index=df.index)
            elif code_upper == '.DIO':
                signal = result.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
            else:
                # +DI, -DI, DX ใช้เครื่องหมาย (ถ้าเป็น +DI และ -DI ใช้หักล้าง)
                # แต่เราจะให้เป็นไปตามแนวทางทั่วไป: +DI > -DI = BUY
                # เราไม่สามารถทำได้จากค่าเดียว ต้องใช้คู่ แต่เราใช้เฉพาะค่าที่ส่งมา
                # เราใช้เครื่องหมายของค่า
                signal = result.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
            return signal.fillna(0).astype(int)

        # 5. Bollinger Bands และอื่นๆ (ใช้เปรียบเทียบกับราคา)
        elif code_upper in ['.BB', '.BBW', '.BB_PERCENT_B', '.KC', '.ENV']:
            # สำหรับ BB_PERCENT_B ใช้ค่า 0.5 เป็นเกณฑ์, BBW ใช้เครื่องหมาย
            if code_upper == '.BB_PERCENT_B':
                signal = result.apply(lambda x: 1 if x > 0.8 else (-1 if x < 0.2 else 0))
            elif code_upper in ['.BBW', '.KC', '.ENV']:
                signal = result.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
            else:
                # .BB เป็นเส้นกลาง ใช้เปรียบเทียบกับราคาปิด
                # แต่เราไม่มีข้อมูลราคาที่นี่ ดังนั้นให้เป็น 0
                signal = pd.Series(0, index=df.index)
            return signal.fillna(0).astype(int)

        # 6. Moving Averages (ใช้ slope หรือ cross)
        elif code_upper in ['.EMAV', '.SMAV', '.HMAV', '.VIDYA', '.WMA', '.BMAV', '.TAMAV', '.TSMAV', '.MMAV']:
            # ใช้ความชัน (slope) โดยเปรียบเทียบกับ 3 แท่งก่อนหน้า
            diff = result - result.shift(3)
            signal = pd.Series(0, index=df.index)
            signal[diff > 0] = 1
            signal[diff < 0] = -1
            return signal.fillna(0).astype(int)

        # 7. ZigZag, Fractals (ไม่ใช้เป็นสัญญาณ)
        elif code_upper in ['.ZIGZAG', '.ZIGZAG_EFIN', '.FRACTALS']:
            return pd.Series(0, index=df.index)

        # 8. Indicator อื่นๆ ที่เหลือ (ใช้เครื่องหมาย)
        else:
            signal = result.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
            return signal.fillna(0).astype(int)

    # ------------------------------------------------------------
    # EA integration helpers (MPN_EA.py / FX5_EA.PY / FX5.py)
    # ------------------------------------------------------------
    # Indicator codes that produce a directional -1/0/1 signal and are safe to
    # blend into the EA external-signal aggregator.
    EA_SIGNAL_CODES = [
        '.RSI', '.STO', '.MACD', '.MACDH', '.MOM', '.WILLR', '.TRIX',
        '.BB_PERCENT_B', '.CCI', '.MFI', '.OBV', '.AO', '.PPO', '.D_MACD',
    ]

    def get_all_signals(self, df: pd.DataFrame, codes=None) -> Dict[str, int]:
        """Return the latest -1/0/1 signal for each requested indicator code."""
        out = {}
        for code in (codes or self.EA_SIGNAL_CODES):
            try:
                series = self.get_indicator(df, code, as_signal=True)
                out[code] = int(series.iloc[-1]) if len(series) else 0
            except Exception:
                out[code] = 0
        return out

    def compute_weighted_score(self, df: pd.DataFrame, codes=None) -> Dict:
        """EA-compatible aggregate of the directional indicators.

        Returns the same keys the EA external-signal aggregator reads
        (``signal`` / ``decision`` / ``confidence``) plus the per-code details.
        """
        sigs = self.get_all_signals(df, codes)
        vals = list(sigs.values())
        score = float(np.mean(vals)) if vals else 0.0
        if score > 0.25:
            decision = 'BUY'
        elif score < -0.25:
            decision = 'SELL'
        else:
            decision = 'HOLD'
        confidence = min(100.0, abs(score) * 100.0)
        return {
            'signal': 1 if decision == 'BUY' else (-1 if decision == 'SELL' else 0),
            'decision': decision,
            'confidence': confidence,
            'total_score': score,
            'signals': sigs,
            'num_signals': len(vals),
            'bullish': sum(1 for v in vals if v > 0),
            'bearish': sum(1 for v in vals if v < 0),
        }

    def get_ea_signal(self, df: pd.DataFrame, codes=None) -> Dict:
        """Alias of :meth:`compute_weighted_score` for the EAs."""
        return self.compute_weighted_score(df, codes=codes)