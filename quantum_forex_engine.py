# quantum_forex_engine.py - Advanced Quantum Theories for Financial Markets
# Version: 3.0 - Improved accuracy, stability, and deterministic outputs
# Author: Combined from quantum_forex_engine.py and advanced quantum methods

import numpy as np
import pandas as pd
from typing import Any, List, Dict, Optional, Tuple, Union
import warnings
warnings.filterwarnings('ignore')

# ------------------------------------------------------------
# 1. Import scipy (with fallback)
# ------------------------------------------------------------
try:
    from scipy import stats, signal as scipy_signal
    from scipy.linalg import sqrtm, eigvalsh
    _SCIPY_AVAILABLE = True
except ImportError:
    _SCIPY_AVAILABLE = False
    print("⚠️ scipy not found, using numpy fallbacks.")

    class _StatsFallback:
        @staticmethod
        def norm_cdf(x):
            return 0.5 * (1 + np.tanh(np.sqrt(2/np.pi) * (x + 0.044715 * x**3)))

        @staticmethod
        def norm_pdf(x):
            return np.exp(-0.5 * x**2) / np.sqrt(2 * np.pi)

    stats = _StatsFallback()

    class _SignalFallback:
        @staticmethod
        def hilbert(x):
            X = np.fft.fft(x)
            h = np.zeros(len(x), dtype=complex)
            h[0] = 1
            if len(x) % 2 == 0:
                h[1:len(x)//2] = 2
                h[len(x)//2] = 1
            else:
                h[1:(len(x)+1)//2] = 2
            return np.fft.ifft(X * h)

        @staticmethod
        def find_peaks(x, height=None, distance=1):
            peaks = []
            if len(x) < 3:
                return np.array([]), {}
            for i in range(1, len(x)-1):
                if x[i] > x[i-1] and x[i] > x[i+1]:
                    if height is None or x[i] > height:
                        peaks.append(i)
            return np.array(peaks), {}

    scipy_signal = _SignalFallback()


# ------------------------------------------------------------
# 2. QuantumForexEngine (Main Class)
# ------------------------------------------------------------
class QuantumForexEngine:
    """
    Quantum-Inspired Financial Market Analysis Engine

    สร้างสัญญาณการซื้อขายจากแนวคิดควอนตัมฟิสิกส์:
    - Superposition: การซ้อนทับสถานะของตลาด
    - Entanglement: ความสัมพันธ์เชิงควอนตัมระหว่างราคาและปริมาณ
    - Tunneling: การทะลุผ่านแนวต้าน/แนวรับ
    - Quantum Walk: การเดินแบบสุ่มเชิงควอนตัม
    - Harmonic Oscillator: การแกว่งตัวของราคา
    - Heisenberg Uncertainty: ความไม่แน่นอนของตลาด
    - และอื่นๆ อีกมากมาย
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.weights = self._initialize_weights()
        self.signal_history = []
        self._seed = self.config.get('seed', 42)
        np.random.seed(self._seed)

    def _initialize_weights(self) -> Dict[str, float]:
        """Initialize weights for all quantum methods."""
        return {
            # Type 1: Basic Quantum
            "superposition": 0.045,
            "entanglement": 0.045,
            "tunneling": 0.050,
            "quantum_walk": 0.040,
            "harmonic_oscillator": 0.035,
            "heisenberg_uncertainty": 0.030,
            "decoherence": 0.030,
            "quantum_phase": 0.025,
            "quantum_measurement": 0.025,
            "quantum_fluctuation": 0.025,

            # Type 2: Quantum Optimization
            "qaoa": 0.040,
            "qubo": 0.040,
            "quantum_annealing": 0.045,
            "variational_eigensolver": 0.030,
            "quantum_fourier": 0.025,
            "grover_search": 0.025,
            "shor_arbitrage": 0.025,

            # Type 3: Quantum Machine Learning
            "quantum_svm": 0.020,
            "qnn": 0.035,
            "qcnn": 0.030,
            "qsvm": 0.030,
            "qboost": 0.030,
            "qknn": 0.025,
            "qrbm": 0.025,
            "qrnn": 0.025,
            "qgp": 0.020,
            "qrl": 0.030,

            # Type 4: Quantum Finance
            "path_integral": 0.035,
            "quantum_binomial": 0.025,
            "quantum_black_scholes": 0.025,
            "quantum_field_theory": 0.020,
            "schrodinger_wells": 0.020,
            "quantum_equilibrium": 0.025,

            # Type 5: Advanced Quantum
            "qpe": 0.030,
            "coherence_length": 0.025,
            "qbm_regime": 0.030,
            "berry_phase": 0.025,
            "error_correction": 0.020,
        }

    # ------------------------------------------------------------------
    # Core Helper Methods (Improved)
    # ------------------------------------------------------------------
    def _safe_float(self, x: Any, default: float = 0.0) -> float:
        """Convert to float safely."""
        try:
            if x is None or np.isnan(x) or np.isinf(x):
                return default
            return float(x)
        except (ValueError, TypeError):
            return default

    def _safe_array(self, arr: Any, min_len: int = 1, fill: float = 0.0) -> np.ndarray:
        """Convert to safe numpy array."""
        try:
            if arr is None:
                return np.full(min_len, fill)
            if isinstance(arr, pd.Series):
                arr = arr.values
            arr = np.asarray(arr).flatten()
            arr = np.nan_to_num(arr, nan=fill, posinf=fill, neginf=fill)
            if len(arr) < min_len:
                arr = np.full(min_len, fill)
            return arr
        except Exception:
            return np.full(min_len, fill)

    def _safe_mean(self, arr: np.ndarray, default: float = 0.0) -> float:
        """Safe mean calculation."""
        if arr is None or len(arr) == 0:
            return default
        try:
            return float(np.mean(arr))
        except Exception:
            return default

    def _safe_std(self, arr: np.ndarray, default: float = 0.001) -> float:
        """Safe standard deviation calculation."""
        if arr is None or len(arr) == 0:
            return default
        try:
            std = np.std(arr)
            return float(std) if std > 0 else default
        except Exception:
            return default

    def _get_price(self, df: pd.DataFrame) -> np.ndarray:
        """Extract price array from DataFrame."""
        if df is None:
            return np.array([])
        if 'close' in df.columns:
            return self._safe_array(df['close'].values)
        if 'price' in df.columns:
            return self._safe_array(df['price'].values)
        return np.array([])

    def _get_volume(self, df: pd.DataFrame) -> np.ndarray:
        """Extract volume array from DataFrame."""
        if df is None:
            return np.array([])
        if 'tick_volume' in df.columns:
            return self._safe_array(df['tick_volume'].values)
        if 'volume' in df.columns:
            return self._safe_array(df['volume'].values)
        return np.ones(len(df))

    def _normalize(self, arr: np.ndarray) -> np.ndarray:
        """Normalize array to [0, 1] range."""
        if arr is None or len(arr) == 0:
            return np.array([0.5])
        p_min, p_max = np.min(arr), np.max(arr)
        if p_max == p_min:
            return np.ones_like(arr) * 0.5
        return (arr - p_min) / (p_max - p_min)

    def _standardize(self, arr: np.ndarray) -> np.ndarray:
        """Standardize array to mean=0, std=1."""
        if arr is None or len(arr) == 0:
            return np.array([0.0])
        std = self._safe_std(arr)
        if std == 0:
            return np.zeros_like(arr)
        return (arr - self._safe_mean(arr)) / std

    # ------------------------------------------------------------------
    # TYPE 1: Basic Quantum Mechanics
    # ------------------------------------------------------------------

    def superposition_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Superposition - วิเคราะห์ความน่าจะเป็นของทิศทางตลาด

        หลักการ: ราคาอยู่ในสถานะซ้อนทับระหว่างขาขึ้นและขาลง
        การ collapse เกิดขึ้นเมื่อมีแรงผลักดันจากปริมาณหรือโมเมนตัม
        """
        if len(df) < 10:
            return 0, 0.0

        try:
            # คำนวณโมเมนตัมระยะสั้น
            momentum = df['close'].pct_change(5).iloc[-1] if len(df) > 5 else 0

            # คำนวณ Mean Reversion (การกลับสู่ค่าเฉลี่ย)
            mean_price = df['close'].rolling(20).mean().iloc[-1]
            std_price = df['close'].rolling(20).std().iloc[-1]
            if std_price == 0:
                std_price = 1e-10
            mean_reversion = (df['close'].iloc[-1] - mean_price) / std_price

            # ปริมาณการซื้อขาย
            volume = self._get_volume(df)
            volume_pressure = volume[-1] / (np.mean(volume[-20:]) + 1e-10) - 1

            # แอมพลิจูดความน่าจะเป็น
            bull_amp = max(0, self._safe_float(momentum) * 0.5 +
                              self._safe_float(volume_pressure) * 0.3 +
                              (1 - self._safe_float(mean_reversion)) * 0.2)

            bear_amp = max(0, -self._safe_float(momentum) * 0.5 -
                              self._safe_float(volume_pressure) * 0.3 +
                              self._safe_float(mean_reversion) * 0.2)

            neutral_amp = max(0, 1 - bull_amp - bear_amp)

            total = bull_amp + bear_amp + neutral_amp + 1e-10
            bull_prob = bull_amp / total
            bear_prob = bear_amp / total

            # Wave collapse เมื่อมีสัญญาณชัดเจน
            wave_collapse = (abs(self._safe_float(momentum)) > 0.005 or
                             abs(self._safe_float(volume_pressure)) > 0.05)

            if wave_collapse:
                if bull_prob > 0.55:
                    sig = 1
                elif bear_prob > 0.55:
                    sig = -1
                else:
                    sig = 0
            else:
                sig = 0

            conf = self._safe_float(max(bull_prob, bear_prob))

            return int(sig), conf

        except Exception as e:
            return 0, 0.0

    def entanglement_signal(self, df: pd.DataFrame, correlated_pairs: Optional[List[str]] = None) -> Tuple[int, float]:
        """
        Quantum Entanglement - ตรวจจับความสัมพันธ์เชิงควอนตัมของราคา

        หลักการ: ราคาและปริมาณมีความสัมพันธ์กันแบบ Entanglement
        การเปลี่ยนแปลงของปริมาณส่งผลต่อราคาในลักษณะไม่เป็นเชิงเส้น
        """
        if len(df) < 50:
            return 0, 0.0

        try:
            # ราคาและปริมาณ
            price = self._get_price(df)
            volume = self._get_volume(df)

            # Pearson correlation
            corr = np.corrcoef(price[-50:], volume[-50:])[0, 1] if len(price) >= 50 else 0
            if np.isnan(corr):
                corr = 0

            # Historical correlation (ใช้ rolling)
            if len(df) > 100:
                price_ret = df['close'].pct_change().values
                vol_ret = df['tick_volume'].pct_change().values if 'tick_volume' in df else \
                         (df['volume'].pct_change().values if 'volume' in df else np.zeros_like(price_ret))

                # Rolling correlation
                hist_corr = np.corrcoef(price_ret[-100:], vol_ret[-100:])[0, 1] if len(price_ret) >= 100 else 0
                if np.isnan(hist_corr):
                    hist_corr = 0
            else:
                hist_corr = 0

            # Entanglement score
            entanglement = abs(corr - hist_corr)

            # Entanglement สูง = ความสัมพันธ์ผิดปกติ = โอกาสเกิดการเปลี่ยนแปลง
            sig = 1 if entanglement > 0.2 else -1 if entanglement > 0.1 else 0

            conf = min(1.0, entanglement * 5)

            return int(sig), conf

        except Exception:
            return 0, 0.0

    def tunneling_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Tunneling - การทะลุผ่านแนวต้าน/แนวรับ

        หลักการ: ราคาสามารถทะลุผ่านแนวต้าน/แนวรับได้โดยใช้ "อุโมงค์ควอนตัม"
        เมื่อพลังงาน (โมเมนตัม) สูงพอที่จะทะลุผ่านอุปสรรค
        """
        price = self._get_price(df)
        if len(price) < 20:
            return 0, 0.0

        # แนวต้านและแนวรับ (ใช้ Percentile)
        resistance = np.percentile(price[-50:], 95) if len(price) >= 50 else np.max(price)
        support = np.percentile(price[-50:], 5) if len(price) >= 50 else np.min(price)

        current = price[-1]
        volatility = self._safe_std(price[-20:])

        if volatility == 0:
            volatility = 0.001

        sig = 0
        conf = 0

        # พลังงาน (โมเมนตัม) ใช้สำหรับการทะลุ
        momentum = price[-1] - price[-5] if len(price) >= 5 else 0

        if current > resistance and momentum > 0:
            # ทะลุแนวต้านขึ้น
            barrier_height = (current - support) / (resistance - support + 1e-10)
            prob = np.exp(-2 * barrier_height / (volatility + 1e-10))
            prob = min(0.95, prob)
            if prob > 0.3:
                sig = 1
                conf = prob

        elif current < support and momentum < 0:
            # ทะลุแนวรับลง
            barrier_height = (resistance - current) / (resistance - support + 1e-10)
            prob = np.exp(-2 * barrier_height / (volatility + 1e-10))
            prob = min(0.95, prob)
            if prob > 0.3:
                sig = -1
                conf = prob

        else:
            # ใกล้แนวต้าน/แนวรับ คำนวณความน่าจะเป็นในการทะลุ
            prob_up = np.exp(-2 * (resistance - current) / (volatility + 1e-10))
            prob_down = np.exp(-2 * (current - support) / (volatility + 1e-10))
            conf = max(prob_up, prob_down)
            if conf > 0.4:
                sig = 1 if prob_up > prob_down else -1
            else:
                sig = 0

        return int(sig), self._safe_float(conf)

    def quantum_walk_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Walk - การเดินแบบสุ่มเชิงควอนตัม

        หลักการ: การเคลื่อนที่ของราคาเปรียบเสมือน Quantum Walk
        ใช้การวิเคราะห์สเปกตรัมเพื่อหาไบแอสของตลาด
        """
        returns = self._safe_array(df['close'].pct_change().dropna().values, min_len=10)
        if len(returns) < 10:
            return 0, 0.5

        # ใช้ FFT เพื่อวิเคราะห์ความถี่
        n = len(returns)
        fft_vals = np.fft.fft(returns - np.mean(returns))
        power = np.abs(fft_vals[:n // 2])

        if len(power) == 0:
            return 0, 0.5

        # ไบแอสจากการกระจายความถี่
        freqs = np.linspace(0, np.pi, len(power))
        bias = np.sum(power * np.sin(freqs)) / (np.sum(power) + 1e-10)

        # Normalize bias
        bias = np.tanh(bias * 2)

        sig = 1 if bias > 0.15 else -1 if bias < -0.15 else 0
        conf = min(1.0, abs(bias) * 3)

        return int(sig), self._safe_float(conf)

    def harmonic_oscillator_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Harmonic Oscillator - การแกว่งตัวของราคา

        หลักการ: ราคาเคลื่อนที่เหมือน Harmonic Oscillator
        เมื่อราคาเบี่ยงเบนมากเกินไป จะถูกดึงกลับ
        """
        price = self._get_price(df)
        if len(price) < 30:
            return 0, 0.0

        mean = np.mean(price[-30:])
        std = self._safe_std(price[-30:])

        z_score = (price[-1] - mean) / (std + 1e-10)

        # Force from spring
        force = -z_score

        # Critical damping threshold
        threshold = 1.5

        if z_score > threshold:
            sig = -1  # Overbought
        elif z_score < -threshold:
            sig = 1   # Oversold
        else:
            sig = 0

        conf = min(1.0, abs(z_score) / 3.0)

        return int(sig), self._safe_float(conf)

    def heisenberg_uncertainty_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Heisenberg Uncertainty - ความไม่แน่นอนของตลาด

        หลักการ: ความไม่แน่นอนของราคา (Price Uncertainty) และ
        โมเมนตัม (Momentum Uncertainty) ไม่สามารถวัดได้พร้อมกันอย่างแม่นยำ
        """
        if len(df) < 20:
            return 0, 0.0

        try:
            # Price uncertainty (volatility)
            price = self._get_price(df)
            vol = self._safe_std(price)

            # Momentum uncertainty (rate of change)
            momentum = np.diff(price) / (price[:-1] + 1e-10)
            mom_unc = self._safe_std(momentum)

            # Uncertainty product
            uncertainty = vol * mom_unc

            # High uncertainty = unpredictable, low uncertainty = more predictable
            sig = 0

            if uncertainty > 0.001:
                # ตลาดไม่แน่นอน ให้สัญญาณเป็นกลาง
                sig = 0
                conf = 0
            else:
                # ตลาดค่อนข้างแน่นอน ใช้แนวโน้ม
                trend = 1 if price[-1] > np.mean(price[-20:]) else -1
                sig = trend
                conf = 1 - min(1.0, uncertainty / 0.001)

            return int(sig), self._safe_float(conf)

        except Exception:
            return 0, 0.0

    def decoherence_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Decoherence - การสูญเสีย coherence ของตลาด

        หลักการ: เมื่อตลาดมี Noise สูง (decoherence) สัญญาณจะไม่ชัดเจน
        """
        returns = self._safe_array(df['close'].pct_change().dropna().values, min_len=20)
        if len(returns) < 20:
            return 0, 0.0

        # Calculate entropy
        hist, _ = np.histogram(returns, bins=20, density=True)
        hist = hist / (np.sum(hist) + 1e-10)
        entropy = -np.sum(hist * np.log(hist + 1e-10))

        # Coherence = 1 / (1 + entropy)
        coherence = 1 / (1 + entropy)

        sig = 0
        if coherence > 0.5:
            # High coherence = market has clear direction
            price = self._get_price(df)
            sig = 1 if price[-1] > np.mean(price[-20:]) else -1
            conf = coherence
        else:
            sig = 0
            conf = 1 - coherence

        return int(sig), self._safe_float(conf)

    def quantum_phase_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Phase - เฟสของคลื่นราคา

        หลักการ: ใช้ Hilbert Transform เพื่อหาเฟสของราคา
        เฟสที่เปลี่ยนไปบ่งบอกการกลับตัว
        """
        price = self._get_price(df)
        if len(price) < 50:
            return 0, 0.0

        try:
            # Hilbert transform
            analytic = scipy_signal.hilbert(price - np.mean(price))
            phase = np.angle(analytic)

            # Coherence of last 20 points
            coh = abs(np.mean(np.exp(1j * phase[-20:])))

            sig = 0
            if coh > 0.6:
                if phase[-1] < -np.pi / 2:
                    sig = 1   # Bottom
                elif phase[-1] > np.pi / 2:
                    sig = -1  # Top

            conf = coh

            return int(sig), self._safe_float(conf)

        except Exception:
            return 0, 0.0

    def quantum_measurement_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Measurement - การวัดสถานะของตลาด

        หลักการ: เหมือนการวัด quantum state ที่ collapse ให้ผลลัพธ์
        ตามความน่าจะเป็น
        """
        if len(df) < 15:
            return 0, 0.0

        try:
            price = self._get_price(df)
            momentum = price[-1] - price[-10] if len(price) >= 10 else 0
            rsi = self._compute_rsi(price)

            # Combine momentum and RSI
            raw_score = (self._safe_float(momentum) * 10 + (rsi - 50)) / 100

            # Projector
            projector_bull = 1 / (1 + np.exp(-raw_score * 3))
            projector_bear = 1 - projector_bull

            sig = 0
            if projector_bull > 0.6:
                sig = 1
            elif projector_bear > 0.6:
                sig = -1

            conf = max(projector_bull, projector_bear)

            return int(sig), self._safe_float(conf)

        except Exception:
            return 0, 0.0

    def quantum_fluctuation_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Fluctuation - ความผันผวนเชิงควอนตัม

        หลักการ: ความผันผวนของราคามีลักษณะคล้าย quantum fluctuation
        การเปลี่ยนแปลงของความผันผวนบ่งบอกการเปลี่ยนสถานะ
        """
        returns = self._safe_array(df['close'].pct_change().dropna().values, min_len=10)
        if len(returns) < 10:
            return 0, 0.0

        # Actual volatility
        actual_vol = self._safe_std(returns)

        # Simulated noise
        noise = np.random.normal(0, actual_vol * 0.1, len(returns))
        fluctuation = np.std(returns - noise) / (actual_vol + 1e-10)

        sig = 1 if fluctuation > 0.7 else -1 if fluctuation < 0.3 else 0
        conf = abs(fluctuation - 0.5) * 2

        return int(sig), self._safe_float(conf)

    # ------------------------------------------------------------------
    # TYPE 2: Quantum Optimization
    # ------------------------------------------------------------------

    def qaoa_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        QAOA (Quantum Approximate Optimization Algorithm)

        หลักการ: ใช้ QAOA เพื่อหา optimal trade direction
        """
        returns = self._safe_array(df['close'].pct_change().dropna().values[-30:], min_len=10)
        if len(returns) < 10:
            return 0, 0.0

        # Cost function: maximize returns, minimize risk
        cost = -np.mean(returns) * 0.5 + np.std(returns) * 0.3

        sig = 1 if cost < -0.003 else -1 if cost > 0.003 else 0
        conf = 1 / (1 + abs(cost) * 10)

        return int(sig), self._safe_float(conf)

    def qubo_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        QUBO (Quadratic Unconstrained Binary Optimization)

        หลักการ: แก้ปัญหา QUBO เพื่อหาทิศทางที่เหมาะสม
        """
        # Use recent price movement to construct QUBO
        price = self._get_price(df)
        if len(price) < 10:
            return 0, 0.0

        # Create binary variables from price direction
        diffs = np.diff(price[-10:])
        bin_vars = (diffs > 0).astype(int)

        if len(bin_vars) < 3:
            return 0, 0.0

        # Simple QUBO: weight from correlations
        n = len(bin_vars)
        Q = np.random.randn(n, n) * 0.1
        Q = (Q + Q.T) / 2

        # Find best solution (simplified)
        sol = bin_vars
        energy = np.sum(Q * np.outer(sol, sol))

        # Decode solution
        action = np.argmax(sol) if len(sol) > 0 else 0
        sig = 1 if action == 0 else -1 if action == n-1 else 0

        conf = 1 / (1 + abs(energy))

        return int(sig), self._safe_float(conf)

    def quantum_annealing_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Annealing - การอบเชิงควอนตัม

        หลักการ: ใช้ quantum annealing เพื่อหาสภาวะพลังงานต่ำสุดของตลาด
        """
        price = self._get_price(df)
        if len(price) < 30:
            return 0, 0.0

        # Potential energy (deviation from mean)
        potential = (price[-1] - np.mean(price[-30:]))**2

        # Kinetic energy (momentum)
        kinetic = (price[-1] - price[-2])**2 if len(price) > 1 else 0

        # Total energy
        total_energy = potential + kinetic

        # Temperature parameter (market heat)
        price_range = np.max(price[-30:]) - np.min(price[-30:])
        if price_range == 0:
            price_range = 0.001
        temp = 1.0 / (1 + abs(price[-1] - price[-5]) / price_range)

        sig = 0
        if temp < 0.8:
            # Low temperature = market is "frozen" = trend
            sig = 1 if price[-1] > price[-5] else -1
            conf = 0.8
        else:
            sig = 0
            conf = 0.2

        return int(sig), self._safe_float(conf)

    def variational_eigensolver_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Variational Quantum Eigensolver (VQE)

        หลักการ: ใช้ VQE หา eigenvalue ที่ต่ำที่สุดของระบบ
        ซึ่งบ่งบอกถึงสภาวะเสถียรของตลาด
        """
        ret = self._safe_array(df['close'].pct_change().dropna().values[-30:], min_len=10)
        if len(ret) < 10:
            return 0, 0.0

        # ใช้ covariance matrix
        try:
            cov = np.cov(ret.reshape(-1, 1))
            if cov.size == 0:
                return 0, 0.0
            eig = np.linalg.eigvals(cov)
            ground = np.min(eig)
        except Exception:
            return 0, 0.0

        sig = 1 if ground < -0.0005 else -1 if ground > 0.0005 else 0
        conf = 1 / (1 + abs(ground) * 1000)

        return int(sig), self._safe_float(conf)

    def quantum_fourier_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Fourier Transform (QFT)

        หลักการ: ใช้ QFT เพื่อหา dominant frequency และ phase ของราคา
        """
        price = self._get_price(df)
        if len(price) < 64:
            return 0, 0.0

        # FFT (classical, but inspired by QFT)
        fft_vals = np.fft.fft(price - np.mean(price))
        freqs = np.fft.fftfreq(len(price))

        if len(fft_vals) <= 1:
            return 0, 0.0

        # Find dominant frequency
        power = np.abs(fft_vals)
        idx = 1 + np.argmax(power[1:])
        idx = min(idx, len(power) - 1)

        dom_freq = freqs[idx] if idx < len(freqs) else 0
        phase = np.angle(fft_vals[idx]) if idx < len(fft_vals) else 0

        sig = 1 if phase > 0 else -1 if phase < 0 else 0
        conf = min(1.0, abs(dom_freq) * 20)

        return int(sig), self._safe_float(conf)

    def grover_search_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Grover's Search Algorithm

        หลักการ: ใช้ Grover เพื่อค้นหา "สัญญาณที่ดีที่สุด" ในข้อมูล
        """
        n = min(32, len(df))
        if n < 10:
            return 0, 0.0

        ret = self._safe_array(df['close'].pct_change().iloc[-n:].values, min_len=n)

        # Oracle: find returns above 75th percentile
        threshold = np.percentile(ret, 75) if len(ret) > 0 else 0
        oracle = np.where(ret > threshold)[0]

        amplitude = len(oracle) / n

        sig = 1 if amplitude > 0.35 else -1 if amplitude > 0.2 else 0
        conf = amplitude

        return int(sig), self._safe_float(conf)

    def shor_arbitrage_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Shor's Algorithm inspired Arbitrage Detection

        หลักการ: ใช้แนวคิดของ Shor (period finding) เพื่อหา cycle ของราคา
        """
        price = self._get_price(df)
        if len(price) < 30:
            return 0, 0.0

        # Find period (cycle) using autocorrelation
        centered = price - np.mean(price)
        autocorr = np.correlate(centered, centered, mode='full')
        autocorr = autocorr[len(autocorr)//2:]

        if len(autocorr) < 2:
            return 0, 0.0

        # Find peaks
        try:
            peaks, _ = scipy_signal.find_peaks(autocorr, height=np.std(autocorr))
        except:
            peaks = np.array([])

        if len(peaks) > 1:
            # มี cycle
            period = peaks[0] if peaks[0] > 0 else 30
            # ถ้า cycle สั้น = อยู่ใน uptrend, cycle ยาว = อยู่ใน downtrend
            sig = 1 if period < 15 else -1 if period > 25 else 0
            conf = min(1.0, len(peaks) / 10)
        else:
            sig = 0
            conf = 0

        return int(sig), self._safe_float(conf)

    # ------------------------------------------------------------------
    # TYPE 3: Quantum Machine Learning
    # ------------------------------------------------------------------

    def qnn_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Neural Network (QNN)

        หลักการ: ใช้ QNN ที่ประกอบด้วย量子 gate เพื่อวิเคราะห์ตลาด
        """
        try:
            price = self._get_price(df)
            rsi = self._compute_rsi(price) / 100
            macd = self._compute_macd(price) / 100
            mom = price[-1] / (price[-5] + 1e-10) - 1 if len(price) >= 5 else 0
            vol = self._safe_std(price[-20:]) * 100

            # Features as quantum rotation angles
            features = np.array([rsi, macd, mom, vol])
            features = np.clip(features, -1, 1) * np.pi

            # Quantum state (simulated)
            state = np.exp(1j * features)

            # Entanglement (simulated)
            entangled = np.outer(state, state.conj())

            # Measurement
            measurement = np.real(np.mean(entangled))

            sig = 1 if measurement > 0.6 else -1 if measurement < 0.4 else 0
            conf = abs(measurement - 0.5) * 2

            return int(sig), self._safe_float(conf)

        except Exception:
            return 0, 0.0

    def qcnn_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Convolutional Neural Network (QCNN)
        """
        price = self._get_price(df)
        if len(price) < 32:
            return 0, 0.0

        # Quantum convolution (FFT-based)
        # FIX CRASH: เดิม fft(price[:32]) (ยาว 32) * fft(price[-64:]) (ยาว 64) → broadcast error
        # zero-pad kernel เป็น n=64 ให้ circular convolution ทำงานได้ (ทั้งคู่ยาว 64)
        kernel = np.fft.fft(price[:32], n=64)
        conv = np.fft.ifft(kernel * np.fft.fft(price[-64:]))

        # Pooling
        pooled = np.abs(conv[::2])
        if len(pooled) == 0:
            return 0, 0.0

        out = np.mean(pooled[-16:])
        median_pooled = np.median(pooled)

        # FIX: เดิม up ใช้ out > median แต่ down ใช้ out < 0.9*median (asymmetric)
        # ใช้ deadband สมมาตร ±5% รอบ median
        sig = 1 if out > median_pooled * 1.05 else -1 if out < median_pooled * 0.95 else 0
        conf = abs(out - median_pooled) / (np.std(pooled) + 1e-10)

        return int(sig), self._safe_float(conf)

    def qsvm_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Support Vector Machine (QSVM)
        """
        ret = self._safe_array(df['close'].pct_change().dropna().values[-50:], min_len=10)
        if len(ret) < 10:
            return 0, 0.0

        # Quantum kernel (RBF-like)
        sigma = self._safe_std(ret)
        test_point = ret[-1]
        kernel = np.exp(-(ret - test_point)**2 / (2 * sigma**2 + 1e-10))

        # Decision function
        decision = np.sum(kernel * np.sign(ret))

        sig = 1 if decision > 0 else -1 if decision < 0 else 0
        conf = abs(decision) / (len(ret) + 1e-10)

        return int(sig), self._safe_float(conf)

    def qboost_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Boosting
        """
        # Combine multiple quantum methods
        s1, c1 = self.quantum_phase_signal(df)
        s2, c2 = self.harmonic_oscillator_signal(df)
        s3, c3 = self.quantum_walk_signal(df)

        total_s = s1 * c1 + s2 * c2 + s3 * c3
        total_c = c1 + c2 + c3 + 1e-10

        sig = np.sign(total_s) if abs(total_s) > 0.3 * total_c else 0
        conf = abs(total_s) / total_c

        return int(sig), self._safe_float(conf)

    def qknn_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum k-Nearest Neighbors (QkNN)
        """
        # Use OHLC as features
        if 'high' in df.columns and 'low' in df.columns:
            features = df[['close', 'high', 'low']].values[-30:]
        else:
            features = df[['close']].values[-30:]

        if len(features) < 10:
            return 0, 0.0

        # Query point (last)
        query = features[-1]

        # Distance to neighbors
        dist = np.linalg.norm(features[:-1] - query, axis=1)
        if len(dist) == 0:
            return 0, 0.0

        # k=5 nearest neighbors
        k = min(5, len(dist))
        idx = np.argsort(dist)[:k]

        # Check direction of neighbors
        close = df['close'].values
        neighbor_dirs = np.sign(np.diff(close[idx]))

        if len(neighbor_dirs) == 0:
            return 0, 0.0

        dec = np.mean(neighbor_dirs)

        sig = 1 if dec > 0.2 else -1 if dec < -0.2 else 0
        conf = abs(dec)

        return int(sig), self._safe_float(conf)

    def qrbm_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Restricted Boltzmann Machine (QRBM)
        """
        ret = self._safe_array(df['close'].pct_change().dropna().values[-50:], min_len=20)
        if len(ret) < 20:
            return 0, 0.0

        # Visible layer (returns)
        visible = ret[-20:]

        # Hidden layer (simplified)
        W = np.random.randn(20, 5) * 0.1
        hidden = np.tanh(visible @ W)

        # Reconstruction
        W2 = np.random.randn(5, 20) * 0.1
        recon = np.tanh(hidden @ W2)

        # Reconstruction error
        err = np.mean((visible - recon)**2)

        sig = -1 if err > 2 * np.std(err) else 1 if err < 0.5 * np.std(err) else 0
        conf = min(1.0, err / np.std(err))

        return int(sig), self._safe_float(conf)

    def qrnn_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Recurrent Neural Network (QRNN)
        """
        price = self._get_price(df)
        if len(price) < 20:
            return 0, 0.0

        # Simulated quantum RNN
        h = np.zeros(5, dtype=complex)

        for p in price[-20:]:
            # Quantum rotation
            rot = np.exp(1j * p / (self._safe_std(price) + 1e-10))
            h = rot * h + (1 - abs(rot)) * p

        # Measurement
        pred = np.real(np.mean(h))

        sig = 1 if pred > 0 else -1 if pred < 0 else 0
        conf = abs(pred) / (self._safe_std(price) + 1e-10)

        return int(sig), self._safe_float(conf)

    def qgp_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Gaussian Process (QGP)
        """
        price = self._get_price(df)
        if len(price) < 30:
            return 0, 0.0

        # Gaussian Process with quantum kernel
        x = np.arange(len(price))[-30:]
        y = price[-30:]

        # RBF kernel
        kernel = np.exp(-np.subtract.outer(x, x)**2 / (2 * 100))
        kernel += 1e-6 * np.eye(len(x))

        # Predict next point
        x_test = np.array([len(price)])
        K_test = np.exp(-(x[:, None] - x_test)**2 / (2 * 100)).flatten()

        y_pred = K_test @ np.linalg.solve(kernel, y)

        sig = 1 if y_pred > y[-1] else -1 if y_pred < y[-1] else 0
        conf = abs(y_pred - y[-1]) / (self._safe_std(y) + 1e-10)

        return int(sig), self._safe_float(conf)

    def qrl_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Reinforcement Learning (QRL)
        """
        try:
            price = self._get_price(df)
            rsi = self._compute_rsi(price)
            macd = self._compute_macd(price)
            vol = self._safe_std(price[-20:]) * 100

            # State vector
            state = np.array([rsi, macd, vol])

            # Quantum state (simulated)
            q_state = np.abs(np.fft.fft(state))[:3]
            q_state = q_state / (np.sum(q_state) + 1e-10)

            # Choose action (max amplitude)
            action = np.argmax(q_state)

            sig = 1 if action == 0 else -1 if action == 1 else 0
            conf = q_state[action]

            return int(sig), self._safe_float(conf)

        except Exception:
            return 0, 0.0

    # ------------------------------------------------------------------
    # TYPE 4: Quantum Finance
    # ------------------------------------------------------------------

    def path_integral_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Path Integral - การรวมเส้นทางทั้งหมด

        หลักการ: ทุกเส้นทางที่เป็นไปได้ของราคาถูกรวมเพื่อหาแนวโน้ม
        """
        price = self._get_price(df)
        if len(price) < 20:
            return 0, 0.0

        current = price[-1]
        vol = self._safe_std(price[-30:])

        if vol == 0:
            vol = 0.001

        # คำนวณความน่าจะเป็นของ Up และ Down
        up = current * 1.01
        down = current * 0.99

        p_up = self._probability_to_target(current, up, vol, 5)
        p_down = self._probability_to_target(current, down, vol, 5)

        net = p_up - p_down

        sig = 1 if net > 0.2 else -1 if net < -0.2 else 0
        conf = abs(net)

        return int(sig), self._safe_float(conf)

    def quantum_binomial_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Binomial Model

        หลักการ: ใช้ Quantum Binomial Model (QBM) ในการประเมินราคา
        """
        price = self._get_price(df)
        if len(price) < 10:
            return 0, 0.0

        S = price[-1]
        u, d = 1.02, 0.98
        steps = 3

        # All possible price paths
        paths = []
        for i in range(2**steps):
            p = S
            for b in range(steps):
                p *= u if ((i >> b) & 1) else d
            paths.append(p)

        # Quantum amplitudes
        amplitudes = np.exp(1j * 2 * np.pi * np.arange(2**steps) / 2**steps)

        # Expected price
        expected = np.abs(np.sum(amplitudes * np.array(paths)) / 2**steps)

        sig = 1 if expected > S else -1 if expected < S else 0
        conf = abs(expected - S) / S

        return int(sig), self._safe_float(conf)

    def quantum_black_scholes_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Black-Scholes

        หลักการ: ใช้ Black-Scholes ด้วย quantum-inspired calculation
        """
        price = self._get_price(df)
        if len(price) < 30:
            return 0, 0.0

        S = price[-1]
        K = S * 0.99
        T = 5 / 252
        r = 0.02

        returns = np.diff(np.log(price[-50:] + 1e-10)) if len(price) >= 50 else np.diff(np.log(price + 1e-10))
        sigma = self._safe_std(returns)

        if sigma <= 0:
            return 0, 0.0

        d1 = (np.log(S / K) + (r + sigma**2 / 2) * T) / (sigma * np.sqrt(T))
        d2 = d1 - sigma * np.sqrt(T)

        if _SCIPY_AVAILABLE:
            call = S * stats.norm.cdf(d1) - K * np.exp(-r * T) * stats.norm.cdf(d2)
        else:
            call = S * stats.norm_cdf(d1) - K * np.exp(-r * T) * stats.norm_cdf(d2)

        # Call/S ratio
        ratio = call / S

        sig = 1 if ratio > 0.02 else -1 if ratio < 0.005 else 0
        conf = min(1.0, ratio / 0.03)

        return int(sig), self._safe_float(conf)

    def quantum_field_theory_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Field Theory

        หลักการ: ใช้แนวคิด Quantum Field Theory ในการวิเคราะห์ตลาด
        """
        ret = self._safe_array(df['close'].pct_change().dropna().values[-100:], min_len=30)
        if len(ret) < 30:
            return 0, 0.0

        # FFT for field analysis
        fft_vals = np.fft.fft(ret - np.mean(ret))
        strength = np.abs(fft_vals[1:10])

        # Kinetic energy (high frequency)
        kinetic = np.sum(strength[::2]**2)

        # Potential energy (low frequency)
        potential = np.sum(strength[1::2]**2)

        # Action = kinetic - potential
        action = kinetic - potential

        sig = 1 if action > 0 else -1 if action < 0 else 0
        conf = abs(action) / (kinetic + potential + 1e-10)

        return int(sig), self._safe_float(conf)

    def schrodinger_wells_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Schrödinger Wells (Quantum Bound States)

        หลักการ: ราคาถูกจำกัดอยู่ใน "หลุม" (support/resistance)
        การหลุดออกจากหลุมบ่งบอกการเปลี่ยนแปลงครั้งใหญ่
        """
        price = self._get_price(df)
        if len(price) < 20:
            return 0, 0.0

        # Support and resistance (walls of the well)
        support = np.percentile(price[-50:], 10) if len(price) >= 50 else np.min(price)
        resistance = np.percentile(price[-50:], 90) if len(price) >= 50 else np.max(price)

        current = price[-1]
        width = resistance - support

        if width == 0:
            width = 0.001

        # Energy level (quantized)
        energy = (np.pi**2) / (2 * width**2)

        # Probability of escaping the well
        if current > resistance:
            prob = np.exp(-2 * (current - resistance) / width)
            sig = 1 if prob > 0.3 else 0
            conf = prob
        elif current < support:
            prob = np.exp(-2 * (support - current) / width)
            sig = -1 if prob > 0.3 else 0
            conf = prob
        else:
            # Inside the well
            prob_up = np.exp(-2 * (resistance - current) / width)
            prob_down = np.exp(-2 * (current - support) / width)
            sig = 0
            conf = max(prob_up, prob_down) * 0.5

        return int(sig), self._safe_float(conf)

    def quantum_equilibrium_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Equilibrium

        หลักการ: ตลาด趋向 Equilibrium (สมดุล)
        การเบี่ยงเบนจาก Equilibrium บ่งบอกโอกาสในการกลับตัว
        """
        ret = self._safe_array(df['close'].pct_change().dropna().values[-50:], min_len=20)
        if len(ret) < 20:
            return 0, 0.0

        # Energy distribution
        energy = ret**2
        sigma_e = self._safe_std(energy)

        # FIX CRASH: เดิมเทียบ histogram 10 bins กับ eq_dist ยาว 50 ตัว → shape mismatch
        # สร้าง equilibrium distribution บน bin เดียวกัน (10 bins) ด้วย Boltzmann weight
        # ของ bin-center energy w ∝ exp(-E/T), T = std(energy)
        bins = 10
        counts, edges = np.histogram(ret, bins=bins)
        centers = (edges[:-1] + edges[1:]) / 2
        bin_energy = centers**2
        eq_w = np.exp(-bin_energy / (sigma_e + 1e-10))
        eq_dist = eq_w / (np.sum(eq_w) + 1e-10)

        # Actual distribution (same bins)
        actual = counts / (np.sum(counts) + 1e-10)

        # KL Divergence (actual || equilibrium) — สูง = ตลาดห่างจากสมดุล
        mask = actual > 0
        KL = float(np.sum(actual[mask] * np.log(actual[mask] / (eq_dist[mask] + 1e-10))))

        # FIX: เดิม KL สูง → -1 เสมอ (ไม่มีทิศทางจากข้อมูล)
        # KL สูง = ห่างสมดุล → คาบ mean-reversion (ตรงข้ามเทรนด์ล่าสุด)
        # KL ต่ำ = ใกล้สมดุล → ไม่มี edge → 0
        trend = self._safe_mean(ret[-5:])
        sig = (-1 if trend > 0 else 1) if KL > 0.5 else 0
        conf = min(1.0, KL * 2)

        return int(sig), self._safe_float(conf)

    # ------------------------------------------------------------------
    # TYPE 5: Advanced Quantum Methods
    # ------------------------------------------------------------------

    def qpe_signal(self, df: pd.DataFrame, period_range: Tuple[int, int] = (5, 50)) -> Tuple[int, float]:
        """
        Quantum Phase Estimation (QPE)

        หลักการ: หาคาบเด่นของราคาเพื่อทำนายทิศทาง
        """
        price = self._get_price(df)
        if len(price) < 64:
            return 0, 0.0

        centered = price - np.mean(price)
        fft_vals = np.fft.fft(centered)
        power = np.abs(fft_vals[:len(fft_vals)//2])

        start, end = period_range
        if end > len(power):
            end = len(power)
        if start >= end:
            return 0, 0.0

        # Find dominant frequency
        idx = start + np.argmax(power[start:end])
        phase = np.angle(fft_vals[idx])

        # Phase interpretation
        sig = 1 if phase > 0 else -1 if phase < 0 else 0
        conf = min(1.0, len(power) / 100)

        return int(sig), self._safe_float(conf)

    def coherence_length_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Coherence Length

        หลักการ: วัดความยาวของ Coherence (แนวโน้ม) เพื่อหา holding period
        """
        price = self._get_price(df)
        if len(price) < 50:
            return 0, 0.0

        ret = np.diff(price)
        if self._safe_std(ret) == 0:
            return 0, 0.0

        # Autocorrelation
        autocorr = np.correlate(ret, ret, mode='full')
        autocorr = autocorr[len(autocorr)//2:]
        autocorr = autocorr / (autocorr[0] + 1e-10)

        # Coherence length = where autocorr drops below 1/e
        e_inv = 1.0 / np.e
        try:
            coh_len = np.where(autocorr < e_inv)[0][0]
        except IndexError:
            coh_len = len(autocorr)

        coherence = min(1.0, coh_len / 30.0)

        sig = 1 if coherence > 0.5 else -1 if coherence < 0.2 else 0
        conf = coherence

        return int(sig), self._safe_float(conf)

    def qbm_regime_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Boltzmann Machine (QBM) - Regime Detection

        หลักการ: ใช้ QBM ในการตรวจจับสภาวะตลาด (Bull/Bear/Sideways)
        """
        returns = self._safe_array(df['close'].pct_change().dropna().values[-100:], min_len=50)
        if len(returns) < 50:
            return 0, 0.0

        # Features
        v = returns[-20:] / (self._safe_std(returns[-20:]) + 1e-10)

        # Quantum Boltzmann weights (simulated)
        np.random.seed(self._seed)
        W = np.random.randn(20, 3) * 0.1

        # Probability of each regime
        h_prob = 1.0 / (1.0 + np.exp(-v @ W))
        regime_prob = np.mean(h_prob, axis=0)
        regime = int(np.argmax(regime_prob))

        if regime == 0:
            sig = 1   # Bull
        elif regime == 1:
            sig = -1  # Bear
        else:
            sig = 0   # Sideways

        conf = float(np.max(regime_prob))

        return int(sig), self._safe_float(conf)

    def berry_phase_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Berry Phase - Geometric Phase

        หลักการ: การเปลี่ยนแปลงเฟสทางเรขาคณิตบ่งบอกการกลับตัว
        """
        price = self._get_price(df)
        if len(price) < 30:
            return 0, 0.0

        ret = np.diff(price)
        if np.linalg.norm(ret) == 0:
            return 0, 0.0

        # Normalized state
        state = ret / (np.linalg.norm(ret) + 1e-10)

        # Berry phase = geometric phase accumulation
        phase_accum = np.angle(np.sum(state[:-1] * np.conj(state[1:])))
        phase_accum = np.abs(phase_accum)

        if phase_accum > np.pi / 2:
            sig = -1  # Reversal warning
            conf = min(1.0, phase_accum / np.pi)
        elif phase_accum < np.pi / 4:
            sig = 1   # Trend continues
            conf = 0.5
        else:
            sig = 0
            conf = phase_accum / np.pi

        return int(sig), self._safe_float(conf)

    def error_correction_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """
        Quantum Error Correction

        หลักการ: รวมสัญญาณจากหลาย Quantum Methods
        และใช้ Parity Check เพื่อกรอง Noise
        """
        methods = [
            self.superposition_signal,
            self.tunneling_signal,
            self.quantum_walk_signal,
            self.harmonic_oscillator_signal,
            self.quantum_phase_signal
        ]

        sigs = []
        confs = []

        for m in methods:
            try:
                s, c = m(df)
                sigs.append(s)
                confs.append(c)
            except Exception:
                pass

        if len(sigs) == 0:
            return 0, 0.0

        # Parity check (error correction)
        num_buy = sum(1 for s in sigs if s == 1)
        num_sell = sum(1 for s in sigs if s == -1)

        if num_buy > num_sell and num_buy > len(sigs) / 2:
            sig = 1
        elif num_sell > num_buy and num_sell > len(sigs) / 2:
            sig = -1
        else:
            sig = 0

        conf = np.mean(confs) if confs else 0.5

        return int(sig), self._safe_float(conf)

    # ------------------------------------------------------------------
    # Helper Methods
    # ------------------------------------------------------------------

    def _compute_rsi(self, prices: np.ndarray, period: int = 14) -> float:
        """Calculate RSI"""
        prices = self._safe_array(prices)
        if len(prices) < period + 1:
            return 50

        deltas = np.diff(prices)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)

        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])

        if avg_loss == 0:
            return 100

        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def _compute_macd(self, prices: np.ndarray, fast: int = 12, slow: int = 26, signal: int = 9) -> float:
        """Calculate MACD"""
        prices = self._safe_array(prices)
        if len(prices) < slow + signal:
            return 0

        # Simplified: difference of means
        fast_ma = np.mean(prices[-fast:])
        slow_ma = np.mean(prices[-slow:])
        return fast_ma - slow_ma

    def _probability_to_target(self, current: float, target: float, vol: float, horizon: int) -> float:
        """Calculate probability of reaching target"""
        try:
            diff = self._safe_float(target - current)
            vol = self._safe_float(vol, 1e-10)
            if vol * np.sqrt(horizon) == 0 or not np.isfinite(vol):
                return 0.5
            z = diff / (vol * np.sqrt(horizon) + 1e-10)
            z = np.clip(z, -10, 10)
            if _SCIPY_AVAILABLE:
                return float(stats.norm.cdf(z))
            else:
                return float(stats.norm_cdf(z))
        except Exception:
            return 0.5

    # ------------------------------------------------------------------
    # Aggregation Methods
    # ------------------------------------------------------------------

    def get_all_signals(self, df: pd.DataFrame) -> Dict[str, Tuple[int, float]]:
        """Get all signals from all quantum methods."""
        all_signals = {}
        signal_methods = {
            "superposition": self.superposition_signal,
            "entanglement": self.entanglement_signal,
            "tunneling": self.tunneling_signal,
            "quantum_walk": self.quantum_walk_signal,
            "harmonic_oscillator": self.harmonic_oscillator_signal,
            "heisenberg_uncertainty": self.heisenberg_uncertainty_signal,
            "decoherence": self.decoherence_signal,
            "quantum_phase": self.quantum_phase_signal,
            "quantum_measurement": self.quantum_measurement_signal,
            "quantum_fluctuation": self.quantum_fluctuation_signal,
            "qaoa": self.qaoa_signal,
            "qubo": self.qubo_signal,
            "quantum_annealing": self.quantum_annealing_signal,
            "variational_eigensolver": self.variational_eigensolver_signal,
            "quantum_fourier": self.quantum_fourier_signal,
            "grover_search": self.grover_search_signal,
            "shor_arbitrage": self.shor_arbitrage_signal,
            "qnn": self.qnn_signal,
            "qcnn": self.qcnn_signal,
            "qsvm": self.qsvm_signal,
            "qboost": self.qboost_signal,
            "qknn": self.qknn_signal,
            "qrbm": self.qrbm_signal,
            "qrnn": self.qrnn_signal,
            "qgp": self.qgp_signal,
            "qrl": self.qrl_signal,
            "path_integral": self.path_integral_signal,
            "quantum_binomial": self.quantum_binomial_signal,
            "quantum_black_scholes": self.quantum_black_scholes_signal,
            "quantum_field_theory": self.quantum_field_theory_signal,
            "schrodinger_wells": self.schrodinger_wells_signal,
            "quantum_equilibrium": self.quantum_equilibrium_signal,
            "qpe": self.qpe_signal,
            "coherence_length": self.coherence_length_signal,
            "qbm_regime": self.qbm_regime_signal,
            "berry_phase": self.berry_phase_signal,
            "error_correction": self.error_correction_signal,
        }

        for name, method in signal_methods.items():
            try:
                sig, conf = method(df)
                sig = int(np.nan_to_num(sig, nan=0))
                conf = float(np.nan_to_num(conf, nan=0.0, posinf=1.0, neginf=0.0))
                all_signals[name] = (sig, conf)
            except Exception as e:
                all_signals[name] = (0, 0.0)

        return all_signals

    def compute_weighted_score(self, df: pd.DataFrame) -> Dict:
        """
        Compute weighted score from all quantum signals.

        Returns:
            dict: {
                'total_score': float,
                'confidence': float,
                'decision': str ('BUY'/'SELL'/'HOLD'),
                'signals': dict (details of each method),
                'num_signals': int
            }
        """
        try:
            if df is None or len(df) < 10:
                return {"total_score": 0.0, "confidence": 0, "decision": "HOLD", "signals": {}, "num_signals": 0}

            # Clean data
            df_clean = df.copy()
            if 'close' in df_clean.columns:
                df_clean['close'] = df_clean['close'].ffill().bfill().fillna(0)

            all_signals = self.get_all_signals(df_clean)

        except Exception as e:
            print(f"⚠️ Quantum compute error: {e}")
            return {"total_score": 0.0, "confidence": 0, "decision": "HOLD", "signals": {}, "num_signals": 0}

        # Weighted sum
        total_score = 0.0
        total_weight = 0.0
        details = {}

        for name, (sig, conf) in all_signals.items():
            weight = self.weights.get(name, 0.01)
            total_score += sig * weight
            total_weight += weight
            details[name] = {
                "signal": int(sig),
                "confidence": self._safe_float(conf),
                "weight": weight,
                "weighted_signal": sig * weight
            }

        # Normalize score
        norm_score = total_score / total_weight if total_weight > 0 else 0

        # Confidence based on signal agreement
        sigs = [v["signal"] for v in details.values()]
        if sigs:
            consensus = 1 - np.var(sigs) / 4 if len(sigs) > 1 else 1
            avg_conf = np.mean([v["confidence"] for v in details.values()]) if details else 0
            confidence = min(100, max(0, avg_conf * consensus * 100))
        else:
            confidence = 0

        return {
            "total_score": float(norm_score),
            "confidence": float(confidence),
            "decision": "BUY" if norm_score > 0.25 else "SELL" if norm_score < -0.25 else "HOLD",
            "signals": details,
            "num_signals": len(details)
        }

    def update_weights(self, new_weights: Dict):
        """Update weights for individual quantum methods."""
        for name, weight in new_weights.items():
            if name in self.weights:
                self.weights[name] = weight


# ==================== Example Usage ====================
if __name__ == "__main__":
    # Generate sample data
    import matplotlib.pyplot as plt

    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=200, freq='D')
    price = 100 + np.cumsum(np.random.randn(200) * 0.5)
    df = pd.DataFrame({
        'close': price,
        'high': price + np.abs(np.random.randn(200) * 0.3),
        'low': price - np.abs(np.random.randn(200) * 0.3),
        'tick_volume': np.random.randint(1000, 10000, 200)
    }, index=dates)

    engine = QuantumForexEngine()

    # 1. Test individual signals
    print("=== Quantum Signals ===")
    signals = engine.get_all_signals(df)
    for name, (sig, conf) in list(signals.items())[:5]:
        print(f"  {name}: signal={sig}, confidence={conf:.3f}")

    # 2. Compute weighted score
    result = engine.compute_weighted_score(df)
    print(f"\n=== Weighted Score ===")
    print(f"  Decision: {result['decision']}")
    print(f"  Score: {result['total_score']:.3f}")
    print(f"  Confidence: {result['confidence']:.1f}%")
    print(f"  Number of signals: {result['num_signals']}")

    # 3. Analyze signals over time
    scores = []
    for i in range(50, len(df)):
        sub_df = df.iloc[:i]
        res = engine.compute_weighted_score(sub_df)
        scores.append(res['total_score'])

    plt.figure(figsize=(12, 4))
    plt.plot(df.index[50:], scores, label='Quantum Score')
    plt.axhline(y=0.25, color='g', linestyle='--', label='BUY Threshold')
    plt.axhline(y=-0.25, color='r', linestyle='--', label='SELL Threshold')
    plt.legend()
    plt.title('Quantum Weighted Score Over Time')
    plt.grid(True, alpha=0.3)
    plt.show()