# diffEq_forex.py - Advanced Differential Equations Forex Engine (Improved)
# Version: 2.0 - Fixed signal accuracy, input handling, and numerical stability
import numpy as np
import pandas as pd
from scipy import stats
from scipy.integrate import odeint, solve_ivp, quad
from scipy.optimize import minimize
from scipy import signal as scipy_signal
from typing import Dict, Tuple, List, Optional, Union
import warnings
warnings.filterwarnings('ignore')

class DiffEqForexEngine:
    def __init__(self):
        self.signal_weights = {
            "logistic_growth": 0.07,
            "lorenz_chaos": 0.09,
            "mass_spring": 0.05,
            "van_der_pol": 0.05,
            "fitzhugh_nagumo": 0.04,
            "brusselator": 0.04,
            "sir_epidemic": 0.05,
            "predator_prey": 0.04,
            "reaction_diffusion": 0.04,
            "kuramoto_sivashinsky": 0.03,
            "cahn_hilliard": 0.03,
            "burgers": 0.03,
            "kdv": 0.03,
            "fractional_diffusion": 0.03,
            "mckean_vlasov": 0.02,
            "delay_differential": 0.05,
            "fokker_planck": 0.04,
            "kuramoto_network": 0.05,
            "fisher_kpp": 0.04,
            "heston_pde": 0.04,
            "gray_scott": 0.03,
            "klein_gordon": 0.03,
            "stochastic_volatility_jump": 0.04,
            "mean_field_game": 0.03,
            "backward_sde": 0.03,
            "ornstein_uhlenbeck": 0.05,
            "geometric_brownian_motion": 0.04,
            "cox_ingersoll_ross": 0.04,
            "heston": 0.04,
            "merton_jump_diffusion": 0.04,
            "black_scholes_pde": 0.04,
            "heat_equation": 0.04,
        }

    # ---------- Core Helper Functions ----------
    def _to_safe_array(self, data: Union[np.ndarray, pd.Series, list], min_len: int = 1, default: float = 0.0) -> np.ndarray:
        """Convert input to a safe numpy array with guaranteed length."""
        if data is None:
            return np.full(min_len, default)
        if isinstance(data, pd.Series):
            data = data.values
        elif isinstance(data, list):
            data = np.array(data)
        if not isinstance(data, np.ndarray):
            data = np.array(data)
        data = data.flatten()
        data = np.nan_to_num(data, nan=default, posinf=default, neginf=default)
        if len(data) < min_len:
            data = np.full(min_len, default)
        return data

    def _safe_mean(self, arr: np.ndarray, default: float = 0.0) -> float:
        """Safely compute mean with empty array handling."""
        if arr is None or len(arr) == 0:
            return default
        return float(np.mean(arr))

    def _safe_std(self, arr: np.ndarray, default: float = 0.001) -> float:
        """Safely compute standard deviation with empty array handling."""
        if arr is None or len(arr) == 0:
            return default
        std = np.std(arr)
        return float(std) if std > 0 else default

    def _normalize_price(self, price: np.ndarray) -> np.ndarray:
        """Normalize price array to [0,1] range."""
        p_min, p_max = np.min(price), np.max(price)
        if p_max == p_min:
            return np.ones_like(price) * 0.5
        return (price - p_min) / (p_max - p_min)

    def _get_price_from_df(self, df: pd.DataFrame) -> np.ndarray:
        """Extract price array from DataFrame."""
        if df is None:
            return np.array([])
        if 'close' in df.columns:
            return self._to_safe_array(df['close'].values)
        elif 'price' in df.columns:
            return self._to_safe_array(df['price'].values)
        else:
            return np.array([])

    # ---------- Ordinary Differential Equations ----------
    def logistic_growth_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """
        Logistic growth model: dP/dt = r*P*(1-P/K)
        Signal: positive = bullish, negative = bearish
        """
        price = self._to_safe_array(price, min_len=20)
        if len(price) < 20:
            return 0, 0.0
        P = price[-1]
        if P <= 0:
            return 0, 0.0
        # Relative growth rate (SIGNED): r = (dP/dt)/P — ไม่ใช้ abs ไม่งั้น signal ขาขึ้นตลอด
        recent = price[-10:]
        dP = np.mean(np.diff(recent))
        r = dP / (P + 1e-10)
        K = np.max(price[-50:]) if len(price) >= 50 else np.max(price)
        if K <= P:
            K = P * 1.1
        # Logistic growth: ทิศจาก r (P>0, (1-P/K)>=0 ดังนั้น sign(growth)=sign(r))
        growth_rate = r * P * (1 - P / K)
        room = max(1.0 - P / K, 1e-6)
        threshold = 1e-4 * P * room
        signal = 1 if growth_rate > threshold else -1 if growth_rate < -threshold else 0
        confidence = min(1.0, abs(r) * 100) * room
        return int(signal), float(confidence)

    def lorenz_chaos_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """
        Lorenz chaotic system: dx/dt = sigma*(y-x), dy/dt = x*(rho-z)-y, dz/dt = x*y - beta*z
        Uses chaos to detect trend strength and possible reversals.
        """
        price = self._to_safe_array(price, min_len=30)
        if len(price) < 30:
            return 0, 0.0
        std = self._safe_std(price)
        if std == 0:
            return 0, 0.0
        normalized = (price - np.mean(price)) / std
        x = normalized[-1]
        y = np.mean(np.diff(normalized[-5:])) if len(normalized) >= 5 else 0
        z = self._safe_std(normalized[-20:])
        sigma, rho, beta = 10.0, 28.0, 8.0/3.0
        dx = sigma * (y - x)
        dy = x * (rho - z) - y
        dz = x * y - beta * z
        # Average change in the system
        lorenz_trend = (dx + dy + dz) / 3
        threshold = 0.3
        signal = 1 if lorenz_trend > threshold else -1 if lorenz_trend < -threshold else 0
        confidence = min(1.0, abs(lorenz_trend) / 2.0)
        return int(signal), float(confidence)

    def mass_spring_oscillator_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """Damped harmonic oscillator: m*x'' + c*x' + k*x = 0"""
        price = self._to_safe_array(price, min_len=20)
        if len(price) < 20:
            return 0, 0.0
        x = price[-20:] - np.mean(price[-20:])
        t = np.arange(len(x))
        dxdt = np.gradient(x, t)
        d2xdt2 = np.gradient(dxdt, t)
        m, c, k = 1.0, 0.5, 1.0
        force = -c * dxdt - k * x
        oscillation = self._safe_mean(force[-5:])
        threshold = 0.03 * np.std(price[-20:])
        signal = 1 if oscillation > threshold else -1 if oscillation < -threshold else 0
        confidence = min(1.0, abs(oscillation) / (threshold + 1e-10))
        return int(signal), float(confidence)

    def van_der_pol_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """Van der Pol oscillator: x'' - mu*(1-x^2)*x' + x = 0"""
        price = self._to_safe_array(price, min_len=30)
        if len(price) < 30:
            return 0, 0.0
        std = self._safe_std(price[-30:])
        if std == 0:
            return 0, 0.0
        x = (price[-30:] - np.mean(price[-30:])) / std
        t = np.arange(len(x))
        dxdt = np.gradient(x, t)
        d2xdt2 = np.gradient(dxdt, t)
        mu = 1.0
        vdp = d2xdt2 - mu * (1 - x**2) * dxdt + x
        mean_vdp = self._safe_mean(vdp[-5:])
        threshold = 0.05
        signal = 1 if mean_vdp > threshold else -1 if mean_vdp < -threshold else 0
        confidence = min(1.0, abs(mean_vdp) / (threshold * 2))
        return int(signal), float(confidence)

    def fitzhugh_nagumo_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """FitzHugh-Nagumo model for excitability: v' = v - v^3/3 - w + I, w' = (v + a - b*w)/tau"""
        price = self._to_safe_array(price, min_len=30)
        if len(price) < 30:
            return 0, 0.0
        p_min, p_max = np.min(price[-30:]), np.max(price[-30:])
        if p_max == p_min:
            return 0, 0.0
        # FIX: center v to [-1, 1] เพื่อให้จุดสมดุลของ cubic อยู่ที่ 0 (เดิม v∈[0,1] + I=0.5 → บวกตลอด)
        v = 2.0 * (price[-30:] - p_min) / (p_max - p_min) - 1.0
        # w = slow recovery variable ~ smoothed v
        w = np.convolve(v, np.ones(5) / 5.0, mode='same')
        a, b, tau = 0.7, 0.8, 12.5
        # I = external input จาก momentum 6 แท่ง (normalized) — ไม่ fix ที่ 0.5
        momentum = (price[-1] - price[-6]) / ((p_max - p_min) + 1e-10)
        I = float(np.clip(momentum, -1.0, 1.0))
        dvdt = v - v**3/3 - w + I
        dwdt = (v + a - b * w) / tau
        excitability = self._safe_mean(dvdt[-5:]) + self._safe_mean(dwdt[-5:])
        threshold = 0.1
        signal = 1 if excitability > threshold else -1 if excitability < -threshold else 0
        confidence = min(1.0, abs(excitability) / (threshold * 2))
        return int(signal), float(confidence)

    def brusselator_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """Brusselator oscillator: du/dt = a + u^2*v - (b+1)*u, dv/dt = b*u - u^2*v"""
        price = self._to_safe_array(price, min_len=20)
        if len(price) < 20:
            return 0, 0.0
        window = price[-20:]
        std = self._safe_std(window)
        if std == 0:
            return 0, 0.0
        # FIX: perturbation รอบจุดสมดุล (a, b/a) แบบเล็กพอที่ u > 0 เสมอ (domain ของ Brusselator)
        # และคุมสัดส่วนให้ linearization dudt ≈ (b-1)*δu + a²*δv สมมาตร
        a, b = 1.0, 2.0
        z = (window - np.mean(window)) / std
        u = a + 0.25 * z
        v = (b / a) + 0.25 * np.gradient(z, np.arange(len(z)))
        dudt = a + u**2 * v - (b + 1) * u
        mean_dudt = self._safe_mean(dudt[-3:])
        threshold = 0.05
        signal = 1 if mean_dudt > threshold else -1 if mean_dudt < -threshold else 0
        confidence = min(1.0, abs(mean_dudt) / (threshold * 2))
        return int(signal), float(confidence)

    def sir_epidemic_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """SIR model: dI/dt = beta*S*I - gamma*I"""
        price = self._to_safe_array(price, min_len=30)
        if len(price) < 30:
            return 0, 0.0
        ret = price[-30:] - np.mean(price[-30:])
        beta, gamma = 0.3, 0.1
        # FIX: I เป็น signed deviation (trend extension), S = susceptible ที่เหลือ = 1-|I|
        # เดิม S=1.0 ตลอด → dIdt = I(0.3-0.1) = 0.2I >= 0 → ไม่มีทาง -1
        std = np.std(price[-30:]) + 1e-10
        I = ret[-1] / std
        I = max(-1.0, min(1.0, I))
        S = 1.0 - abs(I)
        dIdt = I * (beta * S - gamma)
        threshold = 0.01
        signal = 1 if dIdt > threshold else -1 if dIdt < -threshold else 0
        confidence = min(1.0, abs(dIdt) / (threshold * 2))
        return int(signal), float(confidence)

    def predator_prey_signal(self, price: Union[np.ndarray, pd.Series, list]) -> Tuple[int, float]:
        """Lotka-Volterra predator-prey: dx/dt = alpha*x - beta*x*y"""
        price = self._to_safe_array(price, min_len=30)
        if len(price) < 30:
            return 0, 0.0
        # FIX Lotka-Volterra: prey growth (bull momentum) vs predator pressure (bear momentum)
        # เดิม dxdt = x(1.0 - 0.1y) โดย y เล็กมาก → dxdt ~ 0.99x > 0 ตลอด
        mom = np.diff(price[-30:])
        scale = self._safe_std(mom) + 1e-10
        alpha = np.mean(mom[mom > 0]) if np.any(mom > 0) else 0.0
        beta_y = -np.mean(mom[mom < 0]) if np.any(mom < 0) else 0.0
        dxdt = alpha - beta_y  # net growth (x factors out)
        dx_last = dxdt
        threshold = 0.1 * scale
        signal = 1 if dx_last > threshold else -1 if dx_last < -threshold else 0
        confidence = min(1.0, abs(dx_last) / scale)
        return int(signal), float(confidence)

    # ---------- Stochastic Differential Equations ----------
    def ornstein_uhlenbeck_signal(self, df: pd.DataFrame, lookback: int = 50) -> Tuple[int, float]:
        """dX_t = -theta*(X_t - mu)*dt + sigma*dW_t - mean-reverting process"""
        price = self._get_price_from_df(df)
        if len(price) < lookback:
            return 0, 0.0
        S = price[-lookback:]
        mu = self._safe_mean(S)
        X = S[-1] - mu
        theta = 0.5
        drift = -theta * X
        threshold = 0.001 * np.std(S)
        signal = 1 if drift > threshold else -1 if drift < -threshold else 0
        confidence = min(1.0, abs(drift) / (threshold + 1e-10))
        return int(signal), float(confidence)

    def geometric_brownian_motion_signal(self, df: pd.DataFrame, dt: float = 1/252) -> Tuple[int, float]:
        """dS_t = mu*S_t*dt + sigma*S_t*dW_t - simulate future price"""
        price = self._get_price_from_df(df)
        if len(price) < 20:
            return 0, 0.0
        log_ret = np.diff(np.log(price + 1e-10))
        mu = self._safe_mean(log_ret) + 0.5 * np.var(log_ret)
        sigma = self._safe_std(log_ret)
        S0 = price[-1]
        T = 5
        N = max(1, int(T / dt))
        M = min(1000, len(price) * 10)
        # Simulate paths (local RNG - ไม่ pollute global numpy seed)
        rng = np.random.default_rng(42)
        W = rng.normal(0, np.sqrt(dt), (M, N))
        log_returns = (mu - 0.5 * sigma**2) * dt + sigma * W
        final_prices = S0 * np.exp(np.cumsum(log_returns, axis=1))[:, -1]
        mean_future = np.mean(final_prices)
        signal = 1 if mean_future > S0 * 1.001 else -1 if mean_future < S0 * 0.999 else 0
        confidence = min(1.0, abs(mean_future - S0) / (S0 * 0.01 + 1e-10))
        return int(signal), float(confidence)

    def cox_ingersoll_ross_signal(self, df: pd.DataFrame, lookback: int = 50) -> Tuple[int, float]:
        """dr_t = kappa*(theta - r_t)*dt + sigma*sqrt(r_t)*dW_t"""
        price = self._get_price_from_df(df)
        if len(price) < lookback:
            return 0, 0.0
        r = price[-lookback:]
        kappa, theta = 0.5, self._safe_mean(r)
        drift = kappa * (theta - r[-1])
        threshold = 0.001 * np.std(r)
        signal = 1 if drift > threshold else -1 if drift < -threshold else 0
        confidence = min(1.0, abs(drift) / (threshold + 1e-10))
        return int(signal), float(confidence)

    def heston_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Heston stochastic volatility model"""
        price = self._get_price_from_df(df)
        if len(price) < 50:
            return 0, 0.0
        log_ret = np.diff(np.log(price + 1e-10))
        v = self._safe_std(log_ret[-20:])             # current vol state
        theta = max(self._safe_std(log_ret), 0.001)   # long-run vol (เดิม theta==v → drift=0)
        vol_of_vol = self._safe_std(np.diff(log_ret[-50:])) if len(log_ret) >= 50 else 0.01
        kappa, sigma_vol = 2.0, max(vol_of_vol, 0.001)
        # Deterministic vol mean-reversion + ทิศจาก drift (ภายใต้ Heston E[dS]/S = mu*dt)
        dv = kappa * (theta - v)
        mu = self._safe_mean(log_ret[-20:])
        del sigma_vol
        threshold = 0.1 * (v + 1e-10)
        signal = 1 if mu > threshold else -1 if mu < -threshold else 0
        # trend ในภาวะ vol ต่ำ (กำลัง expand จากฐานต่ำ) น่าเชื่อถือกว่า
        conf_factor = 0.6 if dv > 0 else 1.0
        confidence = min(1.0, abs(mu) / (threshold + 1e-10) * 0.2) * conf_factor
        return int(signal), float(confidence)

    def merton_jump_diffusion_signal(self, df: pd.DataFrame, k: int = 10) -> Tuple[int, float]:
        """Merton jump diffusion model: dS_t = (mu - lambda*mu_J)*S_t*dt + sigma*S_t*dW_t + (J-1)*S_t*dN_t"""
        price = self._get_price_from_df(df)
        if len(price) < k:
            return 0, 0.0
        log_returns = np.diff(np.log(price + 1e-10))
        sigma = self._safe_std(log_returns)
        threshold = 2.5 * sigma
        jumps = np.where(np.abs(log_returns) > threshold)[0]
        jump_intensity = len(jumps) / len(log_returns) if len(log_returns) > 0 else 0.0
        mean_jump = self._safe_mean(log_returns[jumps]) if len(jumps) > 0 else 0.0
        # FIX: ทิศจาก jump-compensated drift mu_adj = mu - lambda*E[J]
        # เดิมแมP jump_intensity เทียบ threshold คงที่ → ไม่มีความหมายเชิงทิศทาง
        mu_adj = self._safe_mean(log_returns) - jump_intensity * mean_jump
        signal = 1 if mu_adj > 0.1 * sigma else -1 if mu_adj < -0.1 * sigma else 0
        confidence = min(1.0, abs(mu_adj) / (sigma + 1e-10))
        return int(signal), float(confidence)

    def black_scholes_pde_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Black-Scholes PDE: ∂V/∂t + 1/2*sigma^2*S^2*∂²V/∂S² + r*S*∂V/∂S - r*V = 0"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        S = price[-1]
        T = 30 / 365
        log_ret = np.diff(np.log(price[-50:] + 1e-10)) if len(price) >= 50 else np.diff(np.log(price + 1e-10))
        sigma = self._safe_std(log_ret)
        if sigma <= 0:
            return 0, 0.0
        # FIX: BS risk-neutral ไม่มีทิศทาง — ต้องใช้ physical drift (mu) จากข้อมูล
        # เทียบ expected call payoff (OTM บน) vs expected put payoff (OTM ล่าง) รอบ forward
        mu = self._safe_mean(log_ret)
        sT = sigma * np.sqrt(T)
        # FIX: strikes ยึดที่ S (ราคาปัจจุบัน) — ผลลัพธ์ = ทดสอบนัยสำคัญของ physical drift
        # เดิมยึด F = S*e^(muT) ทำให้ drift ถูก normalize หาย; barrier ±1% ไกลเกินเมื่อ sT เล็ก
        mu_T = mu * T
        z_drift = mu_T / sT                                  # drift ในหน่วย std ของ S_T
        prob_up = 1.0 - stats.norm.cdf(-z_drift)             # P(S_T > S)
        prob_dn = 1.0 - prob_up
        signal = 1 if z_drift > 0.25 else -1 if z_drift < -0.25 else 0
        confidence = min(1.0, abs(z_drift))
        return int(signal), float(confidence)

    # ---------- Partial Differential Equations ----------
    def heat_equation_signal(self, df: pd.DataFrame, alpha: float = 0.1) -> Tuple[int, float]:
        """Heat equation: ∂u/∂t = α*∂²u/∂x²"""
        price = self._get_price_from_df(df)
        if len(price) < 20:
            return 0, 0.0
        u = price[-50:]
        u_std = np.std(u) + 1e-10
        dx = 1.0
        dt = 0.1
        # FIX: Fourier's law — heat flux ที่ขอบด้านขวา q = α·∂u/∂x วัดจาก gradient ปลายแท่ง
        # เดิมใช้ Laplacian กลางแท่ง (curvature) → linear trend ได้ 0 ตลอด
        flux = (u[-1] - u[-2]) / dx
        threshold = 0.02 * u_std
        signal = 1 if flux > threshold else -1 if flux < -threshold else 0
        confidence = min(1.0, abs(flux) / u_std)
        return int(signal), float(confidence)

    def burgers_equation_signal(self, df: pd.DataFrame, nu: float = 0.1) -> Tuple[int, float]:
        """Burgers equation: ∂u/∂t + u*∂u/∂x = ν*∂²u/∂x²"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        u = self._normalize_price(price[-30:])
        du = np.zeros_like(u)
        dx = 1.0
        dt = 0.01
        for i in range(1, len(u) - 1):
            du[i] = u[i] - dt * (u[i] * (u[i+1] - u[i-1]) / (2*dx) - nu * (u[i+1] - 2*u[i] + u[i-1]) / (dx**2))
        # FIX: ใช้ update step (ทิศของ dynamics) ไม่ใช่ state เทียบ 0.5 (เดิม = range position)
        steps = du[1:-1] - u[1:-1]
        val = steps[-2] if len(steps) >= 2 else 0
        threshold = 0.25 * (self._safe_std(steps) + 1e-10)
        signal = 1 if val > threshold else -1 if val < -threshold else 0
        confidence = min(1.0, abs(val) / (threshold * 4 + 1e-10))
        return int(signal), float(confidence)

    def kdv_equation_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """KdV equation: ∂u/∂t + u*∂u/∂x + ∂³u/∂x³ = 0"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        # FIX: normalize ด้วย std เพื่อให้ threshold 0.1 เป็น scale-free (เดิมเป็นหน่วยราคา)
        u = (price[-30:] - np.mean(price[-30:])) / (np.std(price[-30:]) + 1e-10)
        du = np.zeros_like(u)
        dx = 1.0
        dt = 0.001
        for i in range(2, len(u) - 2):
            du[i] = u[i] - dt * (u[i] * (u[i+1] - u[i-1]) / (2*dx) + (u[i+2] - 2*u[i+1] + 2*u[i-1] - u[i-2]) / (2*dx**3))
        # FIX: ใช้ update step (ทิศของ dynamics) ไม่ใช่ state เทียบ ±0.1
        steps = du[2:-2] - u[2:-2]
        val = steps[-3] if len(steps) >= 3 else 0
        threshold = 0.5 * (self._safe_std(steps) + 1e-10)
        signal = 1 if val > threshold else -1 if val < -threshold else 0
        confidence = min(1.0, abs(val) / (threshold * 4 + 1e-10))
        return int(signal), float(confidence)

    def reaction_diffusion_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Reaction-Diffusion: ∂u/∂t = D*∂²u/∂x² + u - u³"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        # FIX: center เป็น [-1,1] ให้ reaction u-u³ สมมาตร (เดิมบน [0,1] บวกตลอด → +1 bias)
        u = 2.0 * self._normalize_price(price[-30:]) - 1.0
        du = np.zeros_like(u)
        dx, dt, D = 1.0, 0.01, 0.1
        for i in range(1, len(u) - 1):
            du[i] = u[i] + dt * (D * (u[i+1] - 2*u[i] + u[i-1]) / (dx**2) + u[i] - u[i]**3)
        # FIX: ใช้ update step (ทิศของ dynamics) ไม่ใช่ state เทียบ 0.5
        steps = du[1:-1] - u[1:-1]
        val = steps[-2] if len(steps) >= 2 else 0
        threshold = 0.25 * (self._safe_std(steps) + 1e-10)
        signal = 1 if val > threshold else -1 if val < -threshold else 0
        confidence = min(1.0, abs(val) / (threshold * 4 + 1e-10))
        return int(signal), float(confidence)

    def kuramoto_sivashinsky_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Kuramoto-Sivashinsky: ∂u/∂t = -u*∂u/∂x - ∂²u/∂x² - ∂⁴u/∂x⁴"""
        price = self._get_price_from_df(df)
        if len(price) < 40:
            return 0, 0.0
        # FIX: normalize ด้วย std (scale-free)
        u = (price[-40:] - np.mean(price[-40:])) / (np.std(price[-40:]) + 1e-10)
        du = np.zeros_like(u)
        dx = 1.0
        dt = 0.0005
        for i in range(2, len(u) - 2):
            du[i] = u[i] - dt * (u[i] * (u[i+1] - u[i-1]) / (2*dx) + (u[i+1] - 2*u[i] + u[i-1]) / (dx**2) + (u[i+2] - 4*u[i+1] + 6*u[i] - 4*u[i-1] + u[i-2]) / (dx**4))
        # FIX: ใช้ update step (ทิศของ dynamics) ไม่ใช่ state เทียบ ±0.1
        steps = du[2:-2] - u[2:-2]
        val = steps[-3] if len(steps) >= 3 else 0
        threshold = 0.5 * (self._safe_std(steps) + 1e-10)
        signal = 1 if val > threshold else -1 if val < -threshold else 0
        confidence = min(1.0, abs(val) / (threshold * 4 + 1e-10))
        return int(signal), float(confidence)

    def cahn_hilliard_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Cahn-Hilliard: ∂c/∂t = ∇²(c³ - c - ε²∇²c)"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        # FIX: center c เป็น [-1,1] ให้ ψ = c³-c สมมาตรรอบศูนย์ (เดิม asymmetric บน [0,1])
        c = 2.0 * self._normalize_price(price[-30:]) - 1.0
        dc = np.zeros_like(c)
        dx, epsilon = 1.0, 0.5
        dt = 0.0001
        # FIX CRASH: เดิม psi_prime = c[i]**3 - c[i] เป็น scalar แล้ว index [i+1] → IndexError
        psi = c**3 - c  # chemical potential (array)
        for i in range(2, len(c) - 2):
            laplacian_psi = (psi[i+1] - 2*psi[i] + psi[i-1]) / (dx**2)
            laplacian_c = (c[i+2] - 4*c[i+1] + 6*c[i] - 4*c[i-1] + c[i-2]) / (dx**4)
            dc[i] = c[i] + dt * (laplacian_psi - epsilon**2 * laplacian_c)
        # ใช้ update step (ไม่ใช่ level เทียบ 0.5) + threshold แบบ scale-free
        val = (dc[-2] - c[-2]) if len(dc) >= 3 else 0
        updates = dc[2:-2] - c[2:-2]
        threshold = 0.25 * (np.std(updates) + 1e-10)
        signal = 1 if val > threshold else -1 if val < -threshold else 0
        confidence = min(1.0, abs(val) / (threshold * 4 + 1e-10))
        return int(signal), float(confidence)

    def fractional_diffusion_signal(self, df: pd.DataFrame, alpha: float = 0.5) -> Tuple[int, float]:
        """Fractional diffusion: ∂^αu/∂t^α = D*∂²u/∂x²"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        # FIX: normalize ด้วย std (scale-free)
        u = (price[-30:] - np.mean(price[-30:])) / (np.std(price[-30:]) + 1e-10)
        du = np.zeros_like(u)
        dx = 1.0
        dt = 0.001
        gamma = np.array([1, -alpha, alpha*(alpha-1)/2, -alpha*(alpha-1)*(alpha-2)/6])
        for i in range(1, len(u) - 1):
            fractional_deriv = sum(gamma[j] * u[i-j] for j in range(min(len(gamma), i+1)))
            du[i] = u[i] + dt * fractional_deriv
        val = du[-2] if len(du) >= 2 else 0
        signal = 1 if val > 0.05 else -1 if val < -0.05 else 0
        confidence = min(1.0, abs(val) / 0.1)
        return int(signal), float(confidence)

    def mckean_vlasov_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """McKean-Vlasov mean-field interaction: ∂f/∂t = 1/2*∂²f/∂x² + ∂/∂x[(x - m)*f]"""
        price = self._get_price_from_df(df)
        if len(price) < 50:
            return 0, 0.0
        log_ret = np.diff(np.log(price + 1e-10))[-49:]
        if len(log_ret) < 2:
            return 0, 0.0
        if len(log_ret) < 3:
            return 0, 0.0
        # FIX: interaction ที่ถูกต้อง = lag-1 autocovariance E[r_t * r_{t-1}] (paired!)
        # เดิม outer(f,v) คู่กันผิดตำแหน่ง → mean = mean(f)*mean(v) ~ 0 ตลอด
        f = log_ret[1:]
        v = log_ret[:-1]
        interaction = np.mean(f * v)
        ret_std = self._safe_std(log_ret) + 1e-10
        autocorr = interaction / (ret_std ** 2)
        threshold = 0.1
        if autocorr > threshold:
            signal = 1 if log_ret[-1] > 0 else -1   # momentum regime → ตามแท่งล่าสุด
        elif autocorr < -threshold:
            signal = -1 if log_ret[-1] > 0 else 1   # mean-reversion regime → ตรงข้าม
        else:
            signal = 0
        confidence = min(1.0, abs(autocorr))
        return int(signal), float(confidence)

    # ---------- Advanced New Methods ----------
    def delay_differential_signal(self, df: pd.DataFrame, delay: int = 5) -> Tuple[int, float]:
        """Delay differential equation: dy/dt = a*y(t) + b*y(t-τ)"""
        price = self._get_price_from_df(df)
        if len(price) < delay + 10:
            return 0, 0.0
        P_delayed = price[-delay-1] if len(price) > delay else price[-1]
        # FIX DDE: ตัวแปรสถานะคือ y(t) เอง ต้องใช้ derivative y'(t) ~ (y(t)-y(t-tau))/tau
        # เดิม a*price[-1] + b*price[-delay] กับ a,b>0 → บวกตลอดสำหรับราคาบวก
        model_trend = (price[-1] - P_delayed) / delay
        ret_std = self._safe_std(np.diff(np.log(price + 1e-10))) * (abs(price[-1]) + 1e-10)
        threshold = 0.2 * ret_std * np.sqrt(delay)
        signal = 1 if model_trend > threshold else -1 if model_trend < -threshold else 0
        confidence = min(1.0, abs(model_trend) / (threshold + 1e-10) * 0.2)
        return int(signal), float(confidence)

    def fokker_planck_signal(self, df: pd.DataFrame, nx: int = 100) -> Tuple[int, float]:
        """Fokker-Planck equation: ∂p/∂t = -∂/∂x(μ(x)p) + 1/2*∂²/∂x²(σ²(x)p)"""
        price = self._get_price_from_df(df)
        if len(price) < 50:
            return 0, 0.0
        returns = np.diff(price) / (price[:-1] + 1e-10)
        mu = self._safe_mean(returns)
        sigma = self._safe_std(returns)
        x_min, x_max = np.min(price), np.max(price)
        if x_max == x_min:
            return 0, 0.0
        x = np.linspace(x_min, x_max, nx)
        dx = x[1] - x[0]
        # FIX: anchor ที่ x_max เพื่อกัน overflow (เดิม exp(2*mu*x/sigma^2) → inf → NaN → 0 ตลอด)
        p = np.exp(np.clip(2 * mu * (x - x_max) / (sigma**2 + 1e-10), -700, 700))
        p = p / (np.sum(p) * dx + 1e-10)
        idx = np.argmin(np.abs(x - price[-1]))
        prob_up = np.sum(p[idx+1:]) * dx
        prob_down = np.sum(p[:idx]) * dx
        # deadband 5% กันกรณี mu~0 (uniform) สุ่มเครื่องหมาย
        signal = 1 if prob_up > prob_down * 1.05 else -1 if prob_down > prob_up * 1.05 else 0
        confidence = min(1.0, abs(prob_up - prob_down) * 10)
        return int(signal), float(confidence)

    def kuramoto_network_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Kuramoto network: dθ_i/dt = ω_i + K/N * Σ sin(θ_j - θ_i)"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        x = price - np.mean(price)
        x_n = x / (np.std(x) + 1e-10)
        analytic = scipy_signal.hilbert(x_n)
        phase = np.unwrap(np.angle(analytic))
        if len(phase) < 6:
            return 0, 0.0
        # FIX: phase velocity เป็น unsigned (monotone trend ใดๆ ก็ได้ ω>0) → ใช้ sign ไม่ได้
        # ใช้ oscillator velocity: dx/dt ≈ ω·Im(analytic) จาก analytic signal
        omega = max(self._safe_mean(np.diff(phase)[-5:]), 1e-3)
        velocity = omega * float(np.imag(analytic[-1]))
        threshold = 0.1 * omega
        signal = 1 if velocity > threshold else -1 if velocity < -threshold else 0
        confidence = min(1.0, abs(velocity) / (omega + 1e-10))
        return int(signal), float(confidence)

    def fisher_kpp_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Fisher-KPP equation: ∂u/∂t = D*∂²u/∂x² + r*u*(1-u)"""
        price = self._get_price_from_df(df)
        if len(price) < 50:
            return 0, 0.0
        # FIX: center u ไป [-1,1] + bistable reaction u(1-u^2) (Allen-Cahn variant)
        # เดิม u(1-u) >= 0 บน u∈[0,1] → ไม่มีทาง -1
        u = 2.0 * self._normalize_price(price[-30:]) - 1.0
        D, r = 0.1, 0.2
        dx = 1.0
        du_dt = np.zeros(len(u))
        for i in range(1, len(u) - 1):
            laplacian = (u[i+1] - 2*u[i] + u[i-1]) / dx**2
            du_dt[i] = D * laplacian + r * u[i] * (1 - u[i]**2)
        trend = self._safe_mean(du_dt[-5:])
        threshold = 0.01
        signal = 1 if trend > threshold else -1 if trend < -threshold else 0
        confidence = min(1.0, abs(trend) / (threshold * 2))
        return int(signal), float(confidence)

    def heston_pde_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Heston PDE: ∂C/∂t + 1/2*v*S²*∂²C/∂S² + ρ*σ*v*S*∂²C/∂S∂v + 1/2*σ²*v*∂²C/∂v² + r*S*∂C/∂S + [κ(θ-v)-λv]*∂C/∂v - r*C = 0"""
        price = self._get_price_from_df(df)
        if len(price) < 100:
            return 0, 0.0
        log_ret = np.diff(np.log(price + 1e-10))
        realized_vol = self._safe_std(log_ret[-20:])
        kappa, theta = 2.0, max(self._safe_std(log_ret) ** 2, 1e-8)
        v0 = max(realized_vol ** 2, 1e-8)
        # FIX: เดิมสูตร integral ให้ call ~ S (deep ITM assumption) → +1 ตลอด
        # Heston variance mean-reverting: E[v_T] = theta + (v0-theta)*exp(-kappa*T)
        # ทิศจาก Ito-corrected expected log-return ภายใต้ variance เฉลี่ย
        T = 5 / 252
        exp_var = theta + (v0 - theta) * np.exp(-kappa * T)
        mu = self._safe_mean(log_ret[-20:])
        expected_log_ret = (mu - 0.5 * exp_var) * T
        vol_scale = np.sqrt(max(exp_var, 1e-8)) * np.sqrt(T)
        threshold = 0.1 * vol_scale
        signal = 1 if expected_log_ret > threshold else -1 if expected_log_ret < -threshold else 0
        confidence = min(1.0, abs(expected_log_ret) / (threshold + 1e-10) * 0.1)
        return int(signal), float(confidence)

    def gray_scott_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Gray-Scott reaction-diffusion: ∂U/∂t = Du*∇²U - UV² + F(1-U), ∂V/∂t = Dv*∇²V + UV² - (F+k)V"""
        price = self._get_price_from_df(df)
        if len(price) < 50:
            return 0, 0.0
        U = self._normalize_price(price[-30:])
        returns = np.diff(price[-30:]) / (price[-30:-1] + 1e-10)
        ret_std = self._safe_std(returns) + 1e-10
        V = np.zeros_like(U)
        # FIX: V เป็น SIGNED activity (เดิม abs → reaction เป็น unsigned → signal -1 ตลอด)
        V[1:] = np.clip(returns / ret_std, -1, 1)
        F, k = 0.04, 0.06
        Du, Dv = 0.1, 0.05
        dx = 1.0
        dU = np.zeros_like(U)
        dV = np.zeros_like(V)
        for i in range(1, len(U) - 1):
            laplacian_U = (U[i+1] - 2*U[i] + U[i-1]) / dx**2
            laplacian_V = (V[i+1] - 2*V[i] + V[i-1]) / dx**2
            reaction_U = -U[i] * V[i]**2 + F * (1 - U[i])
            reaction_V = U[i] * V[i]**2 - (F + k) * V[i]
            dU[i] = Du * laplacian_U + reaction_U
            dV[i] = Dv * laplacian_V + reaction_V
        # ทิศจาก signed activity V; PDE terms ใช้เป็น activity level ยืนยัน field ทำงานจริง
        trend = self._safe_mean(V[-5:])
        activity = self._safe_mean(np.abs(dV[1:-1])) + 1e-10
        threshold = 0.1
        signal = 1 if trend > threshold else -1 if trend < -threshold else 0
        confidence = min(1.0, abs(trend)) * min(1.0, activity * 50)
        return int(signal), float(confidence)

    def klein_gordon_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Klein-Gordon equation: ∂²u/∂t² = c²*∂²u/∂x² - m²*u"""
        price = self._get_price_from_df(df)
        if len(price) < 30:
            return 0, 0.0
        u = price - np.mean(price)
        dx = 1.0
        c, m = 1.0, 0.5
        d2u_dx2 = np.zeros(len(u))
        d2u_dx2[1:-1] = (u[2:] - 2*u[1:-1] + u[:-2]) / dx**2
        d2u_dt2 = c**2 * d2u_dx2 - m**2 * u
        acc = d2u_dt2[-1] if len(d2u_dt2) > 0 else 0
        signal = 1 if acc > 0 else -1 if acc < 0 else 0
        confidence = min(1.0, abs(acc) / (self._safe_std(u) + 1e-10))
        return int(signal), float(confidence)

    def stochastic_volatility_jump_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Stochastic volatility with jumps: dS_t = (μ - λ*μ_J)*S_t*dt + √v_t*S_t*dW_t^S + J*S_t*dN_t, dv_t = κ(θ-v_t)dt + σ_v√v_t*dW_t^v"""
        price = self._get_price_from_df(df)
        if len(price) < 100:
            return 0, 0.0
        log_ret = np.diff(np.log(price + 1e-10))
        mu = self._safe_mean(log_ret)
        sigma = self._safe_std(log_ret)
        threshold = 3 * sigma
        jumps = np.where(np.abs(log_ret) > threshold)[0]
        jump_intensity = len(jumps) / len(log_ret) if len(log_ret) > 0 else 0
        jump_sizes = log_ret[jumps] if len(jumps) > 0 else [0]
        mean_jump = self._safe_mean(jump_sizes)
        adjusted_drift = mu - jump_intensity * mean_jump
        signal = 1 if adjusted_drift > 0 else -1 if adjusted_drift < 0 else 0
        confidence = min(1.0, abs(adjusted_drift) / (sigma + 1e-10) * 5)
        return int(signal), float(confidence)

    def mean_field_game_signal(self, df: pd.DataFrame) -> Tuple[int, float]:
        """Mean Field Game: -∂u/∂t - ν*Δu + H(x,∇u) = 0, ∂m/∂t - ν*Δm - div(m*D_pH) = 0"""
        price = self._get_price_from_df(df)
        if len(price) < 50:
            return 0, 0.0
        ret = np.diff(price) / (price[:-1] + 1e-10)
        if len(ret) < 2:
            return 0, 0.0
        skew = stats.skew(ret)
        # FIX: เทียบกับ std-error ของ skew (sqrt(6/n)) แทนค่าคงที่ 0.35
        # เดิม threshold สูงเกิน/ต่ำเกินไปตามขนาดกลุ่มตัวอย่าง
        n = len(ret)
        se = float(np.sqrt(6.0 / n))
        threshold = 1.0 * se
        signal = 1 if skew > threshold else -1 if skew < -threshold else 0
        confidence = min(1.0, abs(skew) / (threshold + 1e-10) * 0.5)
        return int(signal), float(confidence)

    def backward_sde_signal(self, df: pd.DataFrame, horizon: int = 5) -> Tuple[int, float]:
        """Backward SDE: Y_t = ξ + ∫_t^T f(s,Y_s,Z_s)ds - ∫_t^T Z_s dW_s"""
        price = self._get_price_from_df(df)
        if len(price) < horizon + 20:
            return 0, 0.0
        future_returns = []
        for i in range(len(price) - horizon):
            fut = price[i+horizon] / price[i] - 1
            future_returns.append(fut)
        expected_return = self._safe_mean(future_returns)
        mom = (price[-1] - price[-horizon]) / (price[-horizon] + 1e-10) if price[-horizon] != 0 else 0
        discrepancy = expected_return - mom
        # FIX: threshold แบบ scale-free (standard error ของ future_returns)
        # เดิม 0.005 คงที่ → scale-dependent (FX vs stock)
        fr_std = self._safe_std(np.array(future_returns)) + 1e-10
        threshold = 1.0 * fr_std / np.sqrt(max(len(future_returns), 1))
        signal = 1 if discrepancy > threshold else -1 if discrepancy < -threshold else 0
        confidence = min(1.0, abs(discrepancy) / (threshold * 2))
        return int(signal), float(confidence)

    # ---------- Numerical Methods ----------
    def euler_forecast(self, df: pd.DataFrame, step_ahead: int = 5, dt: float = 1.0) -> List[float]:
        """Euler method forecast: y_{n+1} = y_n + h*f(t_n,y_n)"""
        price = self._get_price_from_df(df)
        if len(price) < 10:
            return [price[-1]] * step_ahead if len(price) > 0 else [0] * step_ahead
        slope = (price[-1] - price[-10]) / 10
        forecast = [price[-1] + i * slope * dt for i in range(1, step_ahead + 1)]
        return forecast

    def runge_kutta4_forecast(self, df: pd.DataFrame, step_ahead: int = 5, h: float = 1.0) -> List[float]:
        """RK4 forecast: y_{n+1} = y_n + h*(k1+2k2+2k3+k4)/6"""
        price = self._get_price_from_df(df)
        if len(price) < 5:
            return [price[-1]] * step_ahead if len(price) > 0 else [0] * step_ahead
        def f(t, y):
            # Simple linear trend
            return (price[-1] - price[-5]) / 4
        t0, y0 = 0, price[-1]
        forecast = []
        t, y = t0, y0
        for _ in range(step_ahead):
            k1 = f(t, y)
            k2 = f(t + h/2, y + h*k1/2)
            k3 = f(t + h/2, y + h*k2/2)
            k4 = f(t + h, y + h*k3)
            y = y + h * (k1 + 2*k2 + 2*k3 + k4) / 6
            t = t + h
            forecast.append(y)
        return forecast

    def milstein_sde_forecast(self, df: pd.DataFrame, step_ahead: int = 5, dt: float = 1/252) -> List[float]:
        """Milstein method for SDE: X_{n+1} = X_n + a(X_n)*Δt + b(X_n)*ΔW_n + 0.5*b(X_n)*b'(X_n)*((ΔW_n)^2-Δt)"""
        price = self._get_price_from_df(df)
        if len(price) < 10:
            return [price[-1]] * step_ahead if len(price) > 0 else [0] * step_ahead
        log_ret = np.diff(np.log(price + 1e-10))
        mu, sigma = self._safe_mean(log_ret), self._safe_std(log_ret)
        S0 = price[-1]
        forecast = []
        S = S0
        rng = np.random.default_rng(42)
        for _ in range(step_ahead):
            dW = rng.normal(0, np.sqrt(dt))
            S = S + mu * S * dt + sigma * S * dW + 0.5 * sigma**2 * S * (dW**2 - dt)
            forecast.append(S)
        return forecast

    def fdm_pde_solver(self, df: pd.DataFrame, nx: int = 100, nt: int = 100) -> Tuple[np.ndarray, np.ndarray]:
        """Finite Difference Method for PDE (heat equation)"""
        price = self._get_price_from_df(df)
        if len(price) < 20:
            return np.array([]), np.array([])
        x_min, x_max = np.min(price), np.max(price)
        if x_max == x_min:
            x_max = x_min + 1e-5
        x = np.linspace(x_min, x_max, nx)
        dx = (x_max - x_min) / (nx - 1)
        dt = 1 / nt
        alpha = 0.1
        u = np.exp(-((x - price[-1])**2) / (2 * (self._safe_std(price)**2 + 1e-10)))
        for _ in range(nt):
            u_new = u.copy()
            for i in range(1, nx - 1):
                u_new[i] = u[i] + alpha * dt / (dx**2) * (u[i+1] - 2*u[i] + u[i-1])
            u = u_new
        return x, u

    # ---------- Aggregation ----------
    def get_all_signals(self, df: pd.DataFrame) -> Dict[str, Tuple[int, float]]:
        """Get all signal values from all differential equation models."""
        signals = {}
        price = self._get_price_from_df(df)
        if len(price) == 0:
            return {name: (0, 0.0) for name in self.signal_weights.keys()}
        methods = {
            "logistic_growth": lambda: self.logistic_growth_signal(price),
            "lorenz_chaos": lambda: self.lorenz_chaos_signal(price),
            "mass_spring": lambda: self.mass_spring_oscillator_signal(price),
            "van_der_pol": lambda: self.van_der_pol_signal(price),
            "fitzhugh_nagumo": lambda: self.fitzhugh_nagumo_signal(price),
            "brusselator": lambda: self.brusselator_signal(price),
            "sir_epidemic": lambda: self.sir_epidemic_signal(price),
            "predator_prey": lambda: self.predator_prey_signal(price),
            "ornstein_uhlenbeck": lambda: self.ornstein_uhlenbeck_signal(df),
            "geometric_brownian_motion": lambda: self.geometric_brownian_motion_signal(df),
            "cox_ingersoll_ross": lambda: self.cox_ingersoll_ross_signal(df),
            "heston": lambda: self.heston_signal(df),
            "merton_jump_diffusion": lambda: self.merton_jump_diffusion_signal(df),
            "black_scholes_pde": lambda: self.black_scholes_pde_signal(df),
            "heat_equation": lambda: self.heat_equation_signal(df),
            "burgers": lambda: self.burgers_equation_signal(df),
            "kdv": lambda: self.kdv_equation_signal(df),
            "reaction_diffusion": lambda: self.reaction_diffusion_signal(df),
            "kuramoto_sivashinsky": lambda: self.kuramoto_sivashinsky_signal(df),
            "cahn_hilliard": lambda: self.cahn_hilliard_signal(df),
            "fractional_diffusion": lambda: self.fractional_diffusion_signal(df),
            "mckean_vlasov": lambda: self.mckean_vlasov_signal(df),
            "delay_differential": lambda: self.delay_differential_signal(df),
            "fokker_planck": lambda: self.fokker_planck_signal(df),
            "kuramoto_network": lambda: self.kuramoto_network_signal(df),
            "fisher_kpp": lambda: self.fisher_kpp_signal(df),
            "heston_pde": lambda: self.heston_pde_signal(df),
            "gray_scott": lambda: self.gray_scott_signal(df),
            "klein_gordon": lambda: self.klein_gordon_signal(df),
            "stochastic_volatility_jump": lambda: self.stochastic_volatility_jump_signal(df),
            "mean_field_game": lambda: self.mean_field_game_signal(df),
            "backward_sde": lambda: self.backward_sde_signal(df),
        }
        for name, fn in methods.items():
            try:
                sig, conf = fn()
                sig = int(np.nan_to_num(sig, nan=0))
                conf = float(np.nan_to_num(conf, nan=0.0, posinf=1.0, neginf=0.0))
                signals[name] = (sig, conf)
            except Exception as e:
                signals[name] = (0, 0.0)
        return signals

    def compute_weighted_score(self, df: pd.DataFrame) -> Dict:
        """
        Compute weighted score from all differential equation signals.
        Returns: dict with total_score, confidence, decision, and detailed signals.
        """
        try:
            if df is None or len(df) < 10:
                return {"signal": 0, "total_score": 0.0, "confidence": 0,
                        "decision": "HOLD", "signals": {}}
            df_clean = df.copy()
            if 'close' in df_clean.columns:
                df_clean['close'] = df_clean['close'].ffill().bfill().fillna(0)
            all_signals = self.get_all_signals(df_clean)
        except Exception as e:
            print(f"⚠️ DiffEq compute error: {e}")
            return {"signal": 0, "total_score": 0.0, "confidence": 0,
                    "decision": "HOLD", "signals": {}}
        total_score, total_weight = 0.0, 0.0
        details = {}
        for name, (signal, conf) in all_signals.items():
            weight = self.signal_weights.get(name, 0.05)
            total_score += signal * weight
            total_weight += weight
            details[name] = {"signal": int(signal), "confidence": float(conf), "weight": weight}
        normalized_score = total_score / total_weight if total_weight > 0 else 0
        # Confidence based on agreement among signals
        sigs = [v["signal"] for v in details.values()]
        if sigs:
            consensus = 1 - np.var(sigs) / 4 if len(sigs) > 1 else 1
            avg_conf = np.mean([v["confidence"] for v in details.values()])
            confidence = min(100, max(0, avg_conf * consensus * 100))
        else:
            confidence = 0
        decision = "BUY" if normalized_score > 0.25 else "SELL" if normalized_score < -0.25 else "HOLD"
        return {
            "signal": 1 if decision == "BUY" else (-1 if decision == "SELL" else 0),
            "total_score": float(normalized_score),
            "confidence": float(confidence),
            "decision": decision,
            "signals": details,
            "num_signals": len(details)
        }

    def get_ea_signal(self, df: pd.DataFrame) -> Dict:
        """EA-facing alias: {'signal','decision','confidence','total_score',...}."""
        return self.compute_weighted_score(df)

    def update_weights(self, new_weights: Dict):
        """Update signal weights."""
        for name, weight in new_weights.items():
            if name in self.signal_weights:
                self.signal_weights[name] = weight