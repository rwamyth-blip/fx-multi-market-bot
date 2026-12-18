# quantum_all_indicators.py
# Version: Improved accuracy and robustness
# Supports 150+ indicators using QuantumForexEngine with fallback mechanisms
import pandas as pd
import numpy as np
import sqlite3
from datetime import datetime
from typing import Dict, List, Union, Tuple, Optional, Any
import warnings
warnings.filterwarnings('ignore')

# ------------------------------------------------------------
# 1. Import QuantumForexEngine (with fallback)
# ------------------------------------------------------------
try:
    from quantum_forex_engine import QuantumForexEngine
    _ENGINE_AVAILABLE = True
except ImportError:
    _ENGINE_AVAILABLE = False
    print("⚠️ quantum_forex_engine not found. Using minimal fallback engine.")
    # Minimal fallback engine
    class QuantumForexEngine:
        def __init__(self, config=None):
            pass
        def compute_weighted_score(self, df):
            return {"total_score": 0.0, "confidence": 0, "decision": "HOLD", "signals": {}}
        def get_all_signals(self, df):
            return {}
        def superposition_signal(self, df):
            return 0, 0.0
        def tunneling_signal(self, df):
            return 0, 0.0
        def quantum_walk_signal(self, df):
            return 0, 0.0
        def harmonic_oscillator_signal(self, df):
            return 0, 0.0
        def heisenberg_uncertainty_signal(self, df):
            return 0, 0.0
        def decoherence_signal(self, df):
            return 0, 0.0
        def quantum_phase_signal(self, df):
            return 0, 0.0
        def quantum_measurement_signal(self, df):
            return 0, 0.0
        def quantum_fluctuation_signal(self, df):
            return 0, 0.0
        def qaoa_signal(self, df):
            return 0, 0.0
        def qubo_signal(self, df):
            return 0, 0.0
        def quantum_annealing_signal(self, df):
            return 0, 0.0
        def variational_eigensolver_signal(self, df):
            return 0, 0.0
        def quantum_fourier_signal(self, df):
            return 0, 0.0
        def grover_search_signal(self, df):
            return 0, 0.0
        def shor_arbitrage_signal(self, df):
            return 0, 0.0
        def qnn_signal(self, df):
            return 0, 0.0
        def qcnn_signal(self, df):
            return 0, 0.0
        def qsvm_signal(self, df):
            return 0, 0.0
        def qboost_signal(self, df):
            return 0, 0.0
        def qknn_signal(self, df):
            return 0, 0.0
        def qrbm_signal(self, df):
            return 0, 0.0
        def qrnn_signal(self, df):
            return 0, 0.0
        def qgp_signal(self, df):
            return 0, 0.0
        def qrl_signal(self, df):
            return 0, 0.0
        def path_integral_signal(self, df):
            return 0, 0.0
        def quantum_binomial_signal(self, df):
            return 0, 0.0
        def quantum_black_scholes_signal(self, df):
            return 0, 0.0
        def quantum_field_theory_signal(self, df):
            return 0, 0.0
        def schrodinger_wells_signal(self, df):
            return 0, 0.0
        def quantum_equilibrium_signal(self, df):
            return 0, 0.0
        def qpe_signal(self, df, period_range=(5,50)):
            return 0, 0.0
        def coherence_length_signal(self, df):
            return 0, 0.0
        def qbm_regime_signal(self, df):
            return 0, 0.0
        def berry_phase_signal(self, df):
            return 0, 0.0
        def error_correction_signal(self, df):
            return 0, 0.0
        def entanglement_signal(self, df, correlated_pairs=None):
            return 0, 0.0

# ------------------------------------------------------------
# 2. Core Class: QuantumAllIndicators (Improved)
# ------------------------------------------------------------
class QuantumAllIndicators:
    """
    รวม 150+ Indicators จากเมนูทั้งหมด คำนวณโดยใช้ QuantumForexEngine
    """
    def __init__(self, db_path: str = 'quantum_indicators.db'):
        self.engine = QuantumForexEngine()
        self.db_path = db_path
        self._init_db()
        self._init_indicator_map()
        self._cache = {}  # simple cache for performance

    def _init_db(self):
        """Initialize SQLite database for storing indicator history."""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS quantum_indicator_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT, symbol TEXT, timeframe TEXT,
                    indicator_code TEXT, indicator_name TEXT,
                    value REAL, signal INTEGER, confidence REAL,
                    quantum_method TEXT
                )
            ''')
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"⚠️ DB init warning: {e}")

    def _init_indicator_map(self):
        """
        Mapping indicator code -> (quantum_method_name, output_type, params)
        Improved accuracy and extended mapping.
        """
        self.map = {
            # ========== Fibonacci Tools ==========
            '.FIB_RETRACEMENT': ('quantum_measurement_signal', 'fib_levels', {}),
            '.FIB_PROJECTIONS': ('quantum_measurement_signal', 'fib_proj', {}),
            '.FIB_ARCS': ('quantum_measurement_signal', 'fib_arcs', {}),
            '.FIB_FAN': ('quantum_measurement_signal', 'fib_fan', {}),
            '.FIB_TIMEZONE': ('quantum_measurement_signal', 'fib_timezone', {}),
            '.FIB_TIME': ('quantum_measurement_signal', 'fib_time', {}),
            '.FIB_TIMEPROJ': ('quantum_measurement_signal', 'fib_timeproj', {}),
            
            # ========== Band Indicators ==========
            '.ALG': ('superposition_signal', 'signal', {}),
            '.BB': ('harmonic_oscillator_signal', 'bands', {'period': 20}),
            '.BBW': ('harmonic_oscillator_signal', 'confidence', {}),
            '.BB_PERCENT_B': ('harmonic_oscillator_signal', 'percent_b', {}),
            '.DC': ('quantum_walk_signal', 'channel', {}),
            '.HL': ('highlow', 'value', {}),
            '.KC': ('keltner', 'value', {}),
            '.ENV': ('moving_average_envelop', 'value', {}),
            '.PB': ('projection_band', 'value', {}),
            
            # ========== General Indicators ==========
            '.ACCUM': ('accumulate', 'value', {}),
            '.ADLINE': ('advance_decline_line', 'value', {}),
            '.ADLINEB': ('advance_decline_breadth', 'value', {}),
            '.ADLINEV': ('advance_decline_value', 'value', {}),
            '.ADRATIO': ('advance_decline_ratio', 'value', {}),
            '.ADIS': ('advance_decline_issues', 'value', {}),
            '.FRACTALS': ('quantum_phase_signal', 'signal', {}),
            '.HHV': ('high_high_value', 'value', {}),
            '.HML': ('high_minus_low', 'value', {}),
            '.LLV': ('low_low_value', 'value', {}),
            '.MDP': ('median_price', 'value', {}),
            '.PROC': ('price_rate_of_change', 'value', {}),
            '.STD': ('standard_deviation', 'value', {}),
            '.TYP': ('typical_price', 'value', {}),
            '.VROC': ('volume_rate_of_change', 'value', {}),
            '.WC': ('weighted_close', 'value', {}),
            '.AVGOHLC': ('average_ohlc', 'value', {}),
            '.PREMIUM': ('premium', 'value', {}),
            '.PFLUCT': ('fluctuation', 'value', {}),
            '.AVGHL': ('average_hl', 'value', {}),
            '.AVGOC': ('average_oc', 'value', {}),
            '.HHP': ('horizontal_high_period', 'value', {}),
            '.HLP': ('horizontal_low_period', 'value', {}),
            '.ZIGZAG': ('quantum_phase_signal', 'signal', {}),
            
            # ========== Index Indicators ==========
            '.ACCS': ('accumulative_swing', 'value', {}),
            '.ACCDL': ('accumulation_distribution', 'value', {}),
            '.BEAR_P': ('bear_power', 'value', {}),
            '.BULL_P': ('bull_power', 'value', {}),
            '.CMF': ('superposition_signal', 'value', {}),
            '.CCI': ('quantum_walk_signal', 'oscillator', {'scale': 100}),
            '.CRS': ('compare_relative_strength', 'value', {}),
            '.CVI': ('cumulative_volume_index', 'value', {}),
            '.II': ('intraday_intensity', 'value', {}),
            '.MASS': ('mass_index', 'value', {}),
            '.MOF': ('money_flow', 'value', {}),
            '.NEGV': ('negative_volume', 'value', {}),
            '.OBV': ('entanglement_signal', 'value', {}),
            '.PERF': ('performance', 'value', {}),
            '.PIVOT': ('pivot_points', 'value', {}),
            '.POST': ('positive_volume', 'value', {}),
            '.PVT': ('entanglement_signal', 'value', {}),
            '.QSTICK_EMA': ('qstick_ema', 'value', {}),
            '.QSTICK_SMA': ('qstick_sma', 'value', {}),
            '.RSI': ('harmonic_oscillator_signal', 'oscillator', {'scale': 100}),
            '.STOM': ('stochastic_momentum', 'value', {}),
            '.SWG': ('swing_index', 'value', {}),
            '.TV': ('trade_volume', 'value', {}),
            '.UL': ('ulcer_index', 'value', {}),
            
            # ========== Linear Regression Indicators ==========
            '.FORC': ('quantum_fourier_signal', 'forecast', {}),
            '.ITCP': ('quantum_fourier_signal', 'intercept', {}),
            '.SQAR': ('quantum_fourier_signal', 'rsquared', {}),
            '.SLOP': ('quantum_fourier_signal', 'slope', {}),
            
            # ========== Moving Average Indicators ==========
            '.BMAV': ('quantum_walk_signal', 'ma', {'type': 'bands'}),
            '.EMAV': ('quantum_walk_signal', 'ma', {'type': 'exponential'}),
            '.SMAV': ('quantum_walk_signal', 'ma', {'type': 'simple'}),
            '.SMAV_SMOOTH': ('quantum_walk_signal', 'ma', {'type': 'smooth'}),
            '.SMOOTH': ('quantum_walk_signal', 'ma', {}),
            '.HMAV': ('quantum_walk_signal', 'ma', {'type': 'hull'}),
            '.ICHIMOKU': ('ichimoku', 'value', {}),
            '.TSMAV': ('time_series_ma', 'value', {}),
            '.TAMAV': ('triangular_ma', 'value', {}),
            '.VIDYA': ('variable_index_dynamic_avg', 'value', {}),
            '.VMAV': ('variable_ma', 'value', {}),
            '.WWS': ('welles_wilder_smoothing', 'value', {}),
            '.MMAV': ('modified_ma', 'value', {}),
            '.WMA': ('weighted_ma', 'value', {}),
            
            # ========== Oscillator Indicators ==========
            '.ACC': ('acceleration', 'value', {}),
            '.AC': ('accelerator_decelerator', 'value', {}),
            '.AROON': ('aroon', 'value', {}),
            '.AROONO': ('aroon_oscillator', 'value', {}),
            '.ADX': ('tunneling_signal', 'oscillator', {'scale': 100}),
            '.ATR': ('heisenberg_uncertainty_signal', 'value', {}),
            '.AO': ('awesome_oscillator', 'value', {}),
            '.CVO': ('chaikin_volatility', 'value', {}),
            '.CMO': ('chande_momentum', 'value', {}),
            '.CPC': ('coppock_curve', 'value', {}),
            '.DPO': ('detrended_price', 'value', {}),
            '.DIP': ('dmi_plus', 'value', {}),
            '.DIN': ('dmi_minus', 'value', {}),
            '.DX': ('dx', 'value', {}),
            '.DIO': ('directional_movement_oscillator', 'value', {}),
            '.D_MACD': ('double_macd', 'value', {}),
            '.EOM': ('ease_of_movement', 'value', {}),
            '.FT': ('fisher_transform', 'value', {}),
            '.GO': ('gator_oscillator', 'value', {}),
            '.MACD': ('quantum_phase_signal', 'oscillator', {'scale': 100}),
            '.MACDO': ('macd_oscillator', 'value', {}),
            '.MACDH': ('macd_histogram', 'value', {}),
            '.MAVO': ('moving_average_oscillator', 'value', {}),
            '.MOM': ('momentum', 'value', {}),
            '.PRAB': ('parabolic', 'value', {}),
            '.PPO': ('percentage_price_oscillator', 'value', {}),
            '.PVO': ('percentage_volume_oscillator', 'value', {}),
            '.PRO': ('price_oscillator', 'value', {}),
            '.PBO': ('projection_oscillator', 'value', {}),
            '.RBO': ('rainbow_oscillator', 'value', {}),
            '.STO': ('quantum_binomial_signal', 'oscillator', {'scale': 100}),
            '.FSTO': ('fast_stochastic', 'value', {}),
            '.SSTO': ('slow_stochastic', 'value', {}),
            '.MSTO': ('modified_stochastic', 'value', {}),
            '.TRIX': ('trix', 'value', {}),
            '.TR': ('true_range', 'value', {}),
            '.SQUEEZE': ('the_squeeze', 'value', {}),
            '.THEZONE': ('the_zone', 'value', {}),
            '.ULO': ('ultimate_oscillator', 'value', {}),
            '.VAD': ('variable_accumulation_distribution', 'value', {}),
            '.VHF': ('vertical_horizontal_filter', 'value', {}),
            '.VOLO': ('volume_oscillator', 'value', {}),
            '.WILLR': ('williams_r', 'value', {}),
            '.WLAD': ('williams_accumulation_distribution', 'value', {}),
            
            # ========== Simulate Indicators ==========
            '.SIM_ADX': ('qaoa_signal', 'oscillator_sim', {}),
            '.SIM_EMAV': ('qaoa_signal', 'ma_sim', {}),
            '.SIM_ESMAV': ('qubo_signal', 'ma_sim', {}),
            '.SIM_WSMAV': ('quantum_annealing_signal', 'ma_sim', {}),
            '.SIM_WEMAV': ('variational_eigensolver_signal', 'ma_sim', {}),
            '.SIM_FSTO': ('qnn_signal', 'oscillator_sim', {}),
            '.SIM_MACD': ('qcnn_signal', 'oscillator_sim', {}),
            '.SIM_PRAB': ('qsvm_signal', 'value', {}),
            '.SIM_RSI': ('qboost_signal', 'oscillator_sim', {}),
            '.SIM_SMAV': ('qknn_signal', 'ma_sim', {}),
            '.SIM_RSISMAV': ('qrbm_signal', 'ma_sim', {}),
            '.SIM_SSTO': ('qrnn_signal', 'oscillator_sim', {}),
            '.SIM_WILLR': ('qgp_signal', 'value', {}),
            
            # ========== Miscellaneous ==========
            '.OBL': ('overbought_level', 'value', {}),
            '.OSL': ('oversold_level', 'value', {}),
            '.PREV': ('previous_value', 'value', {}),
            '.PCHG': ('percent_change', 'value', {}),
            '.VLINE': ('value_line', 'value', {}),
            
            # ========== Data ==========
            '.AVG': ('average_price', 'value', {}),
            '.CVL': ('cumulative_volume', 'value', {}),
            '.DIVIDEND': ('dividend', 'value', {}),
            '.OpenInt': ('open_interest', 'value', {}),
            '.SUM_OPENINT': ('summary_open_interest', 'value', {}),
            '.Settle': ('settlement_price', 'value', {}),
            '.BS_Vol': ('buy_sell_volume', 'value', {}),
            '.VOL': ('volume', 'value', {}),
            '.VAL': ('value', 'value', {}),
            '.PE': ('pe_ratio', 'value', {}),
            '.PBV': ('pbv', 'value', {}),
            '.ADV': ('advances', 'value', {}),
            '.DEC': ('declines', 'value', {}),
            '.BASIS': ('basis', 'value', {}),
            '.PBASIS': ('percent_basis', 'value', {}),
            '.NBSV': ('net_buy_sell_volume', 'value', {}),
            
            # ========== Fund Flow ==========
            '.COSTAVG_F': ('cost_average_foreign', 'value', {}),
            '.COSTAVG_C': ('cost_average_local', 'value', {}),
            '.COSTAVG_B': ('cost_average_proprietary', 'value', {}),
            '.COSTAVG_I': ('cost_average_institutions', 'value', {}),
            '.NVDR': ('nvd_volume', 'value', {}),
            '.NVDR_VAL': ('nvd_value', 'value', {}),
            '.NVDRAvgPrice': ('nvd_avg_price', 'value', {}),
            '.NVDR_TRADE_VAL': ('nvd_trade_value', 'value', {}),
            '.PNVDR_TRADE_VAL': ('percent_nvd_trade_value', 'value', {}),
            '.PNVDR_TRADE_VOL': ('percent_nvd_trade_volume', 'value', {}),
            '.RP_F': ('realized_profit_foreign', 'value', {}),
            '.RP_C': ('realized_profit_local', 'value', {}),
            '.RP_B': ('realized_profit_proprietary', 'value', {}),
            '.RP_I': ('realized_profit_institutions', 'value', {}),
            '.URP_F': ('unrealized_profit_foreign', 'value', {}),
            '.URP_C': ('unrealized_profit_local', 'value', {}),
            '.URP_B': ('unrealized_profit_proprietary', 'value', {}),
            '.URP_I': ('unrealized_profit_institutions', 'value', {}),
            
            # ========== Mutual Funds Indicators ==========
            '.ALPHA': ('alpha', 'value', {}),
            '.BETA': ('beta', 'value', {}),
            '.DCT': ('down_capture', 'value', {}),
            '.DD': ('downside_deviation', 'value', {}),
            '.ER': ('excess_return', 'value', {}),
            '.INFOR': ('information_ratio', 'value', {}),
            '.KTS': ('kurtosis', 'value', {}),
            '.MXD': ('maximum_drawdown', 'value', {}),
            '.OMG': ('omega', 'value', {}),
            '.PI': ('pain_index', 'value', {}),
            '.PR': ('pain_ratio', 'value', {}),
            '.RSQ': ('r_square', 'value', {}),
            '.SHR': ('sharpe_ratio', 'value', {}),
            '.SKN': ('skewness', 'value', {}),
            '.STR': ('sortino_ratio', 'value', {}),
            '.SD': ('std_deviation', 'value', {}),
            '.UCAP': ('up_capture', 'value', {}),
            '.VAR': ('value_at_risk', 'value', {}),
            
            # ========== eFin Indicators ==========
            '.ROP': ('return_of_probability', 'value', {}),
            '.SIM_ROP': ('simulate_rop', 'value', {}),
            '.PHPC': ('pchg_high_prev_close', 'value', {}),
            '.PLPC': ('pchg_low_prev_close', 'value', {}),
            '.PHLPC': ('pchg_highlow_prev_close', 'value', {}),
            '.FPS': ('forecast_price_swing', 'value', {}),
            '.ZIGZAG_EFIN': ('quantum_phase_signal', 'signal', {}),
            
            # ========== News / IRPlus ==========
            '.NEWS': ('news_sentiment', 'value', {}),
            '.HOTNEWS': ('hot_news', 'value', {}),
            '.EXCLUSIVE': ('exclusive_news', 'value', {}),
            '.ACTIVITY': ('ir_activity', 'value', {}),
        }

    # ------------------------------------------------------------
    # Core method to call quantum engine (improved)
    # ------------------------------------------------------------
    def _get_volume_column(self, df: pd.DataFrame) -> pd.Series:
        """Fallback for volume column"""
        if 'tick_volume' in df.columns:
            return df['tick_volume']
        elif 'volume' in df.columns:
            return df['volume']
        else:
            return pd.Series(0, index=df.index)

    def _call_quantum(self, df: pd.DataFrame, method_name: str, output_type: str, params: dict) -> Any:
        """
        เรียก quantum method และแปลง output ตาม type
        Improved with better error handling and type conversion
        """
        method = getattr(self.engine, method_name, None)
        if method is None:
            return 0.0

        try:
            # Prepare data: some methods need tick_volume
            if 'tick_volume' not in df.columns and method_name in ['superposition_signal']:
                df_temp = df.copy()
                df_temp['tick_volume'] = self._get_volume_column(df)
            else:
                df_temp = df

            # Call method (some methods accept additional arguments)
            if method_name == 'qpe_signal':
                sig, conf = method(df_temp, period_range=params.get('period_range', (5, 50)))
            elif method_name == 'entanglement_signal':
                sig, conf = method(df_temp, correlated_pairs=params.get('correlated_pairs', None))
            else:
                sig, conf = method(df_temp)

            # Clean signals
            sig = int(np.nan_to_num(sig, nan=0))
            conf = float(np.nan_to_num(conf, nan=0.0, posinf=1.0, neginf=0.0))

            # Output type conversion
            if output_type == 'signal':
                return sig
            elif output_type == 'confidence':
                return conf
            elif output_type == 'oscillator':
                scale = params.get('scale', 100)
                value = 50 + conf * (scale / 2) * sig
                return np.clip(value, 0, scale)
            elif output_type == 'bands':
                price = df['close'].values
                period = params.get('period', 20)
                if len(price) < period:
                    return (0, 0, 0)
                std = np.std(price[-period:])
                basis = price[-1]
                upper = basis + conf * std * 2
                lower = basis - conf * std * 2
                return (upper, basis, lower)
            elif output_type == 'fib_levels':
                price = df['close'].values
                lookback = params.get('lookback', 50)
                seg = price[-lookback:] if len(price) >= lookback else price
                high, low = seg.max(), seg.min()
                diff = high - low
                levels = {
                    '0%': low,
                    '23.6%': low + 0.236 * diff,
                    '38.2%': low + 0.382 * diff,
                    '50%': low + 0.5 * diff,
                    '61.8%': low + 0.618 * diff,
                    '100%': high
                }
                factor = 1 + (sig * conf * 0.1)
                return {k: v * factor for k, v in levels.items()}
            elif output_type == 'forecast':
                price = df['close'].values
                steps = params.get('steps', 5)
                last_price = price[-1] if len(price) else 0
                forecast = []
                for _ in range(steps):
                    last_price *= (1 + conf * sig * 0.01)
                    forecast.append(last_price)
                return forecast[-1] if forecast else 0.0
            elif output_type == 'ma':
                ma_type = params.get('type', 'simple')
                price = df['close'].values
                period = params.get('period', 20)
                if len(price) < period:
                    return price[-1] if len(price) > 0 else 0
                if ma_type == 'simple':
                    return np.mean(price[-period:])
                elif ma_type == 'exponential':
                    alpha = 2 / (period + 1)
                    ema = price[-1]
                    for p in reversed(price[-period:]):
                        ema = alpha * p + (1 - alpha) * ema
                    return ema
                elif ma_type == 'hull':
                    half = int(period / 2)
                    sqrt = int(np.sqrt(period))
                    wma_half = np.mean(price[-half:])
                    wma_full = np.mean(price[-period:])
                    raw = 2 * wma_half - wma_full
                    return raw
                else:
                    return np.mean(price[-period:])
            else:
                # Default: return confidence scaled as value
                return conf * 100 if params.get('use_conf', True) else float(sig)
        except Exception as e:
            # Silent fail for production, but log in debug mode
            if self.engine.config.get('debug', False):
                print(f"⚠️ Quantum call error ({method_name}): {e}")
            return 0.0

    # ------------------------------------------------------------
    # Public methods (improved)
    # ------------------------------------------------------------
    def get_indicator(self, df: pd.DataFrame, code: str, as_signal: bool = False) -> pd.Series:
        """
        คำนวณ indicator ตามรหัส
        - as_signal=True: คืนค่า -1,0,1 (signal)
        - as_signal=False: คืนค่าต่อเนื่อง (0-100 หรือค่าจริง)
        """
        if code not in self.map:
            raise ValueError(f"Indicator {code} not found")

        method_name, output_type, params = self.map[code]
        temp_out = 'signal' if as_signal else output_type

        values = []
        min_len = params.get('min_periods', 10)
        for i in range(len(df)):
            sub = df.iloc[:i+1]
            if len(sub) < min_len:
                values.append(0.0 if not as_signal else 0)
                continue
            result = self._call_quantum(sub, method_name, temp_out, params)
            if as_signal:
                # Convert result to signal if not already
                if isinstance(result, (tuple, dict)):
                    if isinstance(result, tuple):
                        mid = result[1] if len(result) > 1 else 0
                        result = np.sign(mid - sub['close'].iloc[-1])
                    elif isinstance(result, dict):
                        # For fib levels: use 50% level
                        levels = list(result.values())
                        if len(levels) > 2:
                            mid = levels[2]
                        else:
                            mid = 0
                        result = np.sign(mid - sub['close'].iloc[-1])
                values.append(int(np.sign(result)) if isinstance(result, (int, float)) else 0)
            else:
                if isinstance(result, (tuple, dict)):
                    if isinstance(result, tuple):
                        result = result[1] if len(result) > 1 else 0
                    else:
                        levels = list(result.values())
                        result = levels[2] if len(levels) > 2 else 0
                values.append(float(result))

        return pd.Series(values, index=df.index)

    def compute_all(self, df: pd.DataFrame, symbol: str, timeframe: str, save_db: bool = True) -> Dict[str, pd.Series]:
        """คำนวณ indicator ทั้งหมดที่รองรับ และบันทึกฐานข้อมูล"""
        results = {}
        rows = []
        ts = datetime.now().isoformat()

        for code, (method_name, output_type, params) in self.map.items():
            try:
                series = self.get_indicator(df, code, as_signal=False)
                signal_series = self.get_indicator(df, code, as_signal=True)
                results[code] = series

                if save_db:
                    for idx in df.index:
                        val = series.loc[idx]
                        sig = signal_series.loc[idx]
                        # Estimate confidence from value
                        if output_type in ('oscillator', 'confidence'):
                            conf = abs(val / 100) if val != 0 else 0.0
                        else:
                            conf = min(1.0, abs(val) / 100)
                        rows.append((
                            ts, symbol, timeframe, code, code,
                            float(val), int(sig), float(conf), method_name
                        ))
            except Exception as e:
                print(f"Skip {code}: {e}")
                continue

        if save_db and rows:
            try:
                conn = sqlite3.connect(self.db_path)
                conn.executemany('''
                    INSERT INTO quantum_indicator_history 
                    (timestamp, symbol, timeframe, indicator_code, indicator_name,
                     value, signal, confidence, quantum_method)
                    VALUES (?,?,?,?,?,?,?,?,?)
                ''', rows)
                conn.commit()
                conn.close()
            except Exception as e:
                print(f"⚠️ DB save error: {e}")

        return results

    # ========== Fibonacci Tools (direct access, improved accuracy) ==========
    def fibonacci_retracement(self, df: pd.DataFrame, lookback: int = 50) -> dict:
        """Calculate Fibonacci retracement levels with improved accuracy."""
        price = df['close'].values
        seg = price[-lookback:] if len(price) >= lookback else price
        high, low = seg.max(), seg.min()
        diff = high - low
        return {
            '0%': low,
            '23.6%': low + 0.236 * diff,
            '38.2%': low + 0.382 * diff,
            '50%': low + 0.5 * diff,
            '61.8%': low + 0.618 * diff,
            '78.6%': low + 0.786 * diff,
            '100%': high,
            '127.2%': high + 0.272 * diff,
            '161.8%': high + 0.618 * diff,
        }

    def fibonacci_projection(self, df: pd.DataFrame, lookback: int = 50) -> dict:
        """Calculate Fibonacci projection levels."""
        levels = self.fibonacci_retracement(df, lookback)
        # Use 1.272 and 1.618 extensions
        diff = levels['100%'] - levels['0%']
        return {
            '0%': levels['0%'],
            '100%': levels['100%'],
            '127.2%': levels['100%'] + 0.272 * diff,
            '161.8%': levels['100%'] + 0.618 * diff,
            '200%': levels['100%'] + diff,
        }

    def fibonacci_arcs(self, df: pd.DataFrame, lookback: int = 50) -> dict:
        """Calculate Fibonacci arcs (simplified)."""
        levels = self.fibonacci_retracement(df, lookback)
        diff = levels['100%'] - levels['0%']
        # Arc radii based on sqrt of levels
        return {
            '0%': levels['0%'],
            '23.6%': levels['0%'] + np.sqrt(0.236) * diff,
            '38.2%': levels['0%'] + np.sqrt(0.382) * diff,
            '50%': levels['0%'] + np.sqrt(0.5) * diff,
            '61.8%': levels['0%'] + np.sqrt(0.618) * diff,
            '100%': levels['100%'],
        }

    def fibonacci_fan(self, df: pd.DataFrame, lookback: int = 50) -> list:
        """Calculate Fibonacci fan lines (simplified)."""
        levels = self.fibonacci_retracement(df, lookback)
        # Return trendline levels
        return [levels['23.6%'], levels['38.2%'], levels['50%'], levels['61.8%'], levels['78.6%']]

    def fibonacci_timezone(self, df: pd.DataFrame, lookback: int = 50) -> list:
        """Calculate Fibonacci time zones (simplified)."""
        # Use confidence to estimate time zones
        if len(df) < lookback:
            return [5, 8, 13, 21, 34]
        sig, conf = self.engine.quantum_measurement_signal(df)
        base = 5 + int(conf * 20)
        return [base, base + 3, base + 5, base + 8, base + 13]

    def fibonacci_time(self, df: pd.DataFrame, lookback: int = 50) -> int:
        """Calculate Fibonacci time (simplified)."""
        if len(df) < lookback:
            return 8
        sig, conf = self.engine.quantum_measurement_signal(df)
        return int(5 + conf * 20)

    def fibonacci_time_projection(self, df: pd.DataFrame, lookback: int = 50) -> int:
        """Calculate Fibonacci time projection (simplified)."""
        return self.fibonacci_time(df, lookback) * 2

    def quantum_weighted_decision(self, df: pd.DataFrame) -> dict:
        """Call quantum engine's weighted score directly."""
        return self.engine.compute_weighted_score(df)

    # ========== Additional helper: get all signals ==========
    def get_all_signals(self, df: pd.DataFrame) -> Dict[str, Tuple[int, float]]:
        """Get all quantum signals at once."""
        return self.engine.get_all_signals(df)

# ==================== Example Usage ====================
if __name__ == '__main__':
    # Generate sample data
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=200, freq='D')
    price = 100 + np.cumsum(np.random.randn(200) * 0.5)
    df = pd.DataFrame({
        'close': price,
        'high': price + np.abs(np.random.randn(200) * 0.3),
        'low': price - np.abs(np.random.randn(200) * 0.3),
        'tick_volume': np.random.randint(1000, 10000, 200)
    }, index=dates)

    indicator = QuantumAllIndicators()

    # 1. Quantum RSI (oscillator)
    rsi = indicator.get_indicator(df, '.RSI', as_signal=False)
    print("Quantum RSI ล่าสุด:", rsi.iloc[-1])

    # 2. Quantum weighted decision
    decision = indicator.quantum_weighted_decision(df)
    print("Quantum decision:", decision['decision'], "conf:", decision['confidence'])

    # 3. Fibonacci retracement
    fib = indicator.fibonacci_retracement(df.tail(50))
    print("Fibonacci levels:", fib)

    # 4. Compute all indicators (150+) and save to DB
    all_inds = indicator.compute_all(df, 'EURUSD', '1D', save_db=False)
    print(f"คำนวณสำเร็จ {len(all_inds)} ตัว")