"""
de_core.py — สัญญาณจากสมการเชิงอนุพันธ์ที่ผ่านการคัดกรองทางสถิติ
สัญญา: ทุกฟังก์ชัน causal (ใช้ x[:t+1]) + คืน NaN ตอน warm-up + มี guard
"""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from dataclasses import dataclass

EPS = 1e-12


# ==================================================================
# 1) ORNSTEIN-UHLENBECK — mean reversion ที่ถูกต้อง
# ==================================================================
# ค่าวิกฤต Dickey-Fuller (มี constant, ไม่มี trend), N ใหญ่
_DF_CRIT = {0.01: -3.43, 0.05: -2.86, 0.10: -2.57}

@dataclass
class OUFit:
    phi: float          # AR(1) coefficient (bias-corrected)
    theta: float        # mean-reversion speed
    mu: float           # equilibrium
    sigma: float
    half_life: float
    adf_t: float        # t-stat ของ (phi-1)
    stationary: bool
    z: float            # (x_last - mu)/sigma_eq

def fit_ou(x, dt=1.0, alpha=0.05, kendall_correct=True) -> OUFit:
    """
    ฟิต dX = -theta(X-mu)dt + sigma dW  ผ่าน exact discretization AR(1)
    - ADF gate : กัน spurious mean reversion บนอนุกรม I(1)
    - Kendall  : แก้ bias ลงล่างของ OLS (Theorem 3)
    """
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x) - 1
    bad = OUFit(np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, False, np.nan)
    if n < 30:
        return bad

    y, xl = x[1:], x[:-1]
    X = np.column_stack([np.ones(n), xl])
    try:
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    except np.linalg.LinAlgError:
        return bad
    c, phi_hat = beta
    resid = y - X @ beta
    dof = n - 2
    if dof <= 0:
        return bad
    s2 = resid @ resid / dof

    # --- ADF t-stat ของ (phi - 1) ---
    XtX_inv = np.linalg.pinv(X.T @ X)
    se_phi = np.sqrt(max(s2 * XtX_inv[1, 1], EPS))
    adf_t = (phi_hat - 1.0) / se_phi
    stationary = adf_t < _DF_CRIT.get(alpha, -2.86)

    # --- Kendall bias correction ---
    # สูตรคลาสสิก Kendall(1954): E[phi_hat]-phi = -(1+3phi)/N + O(N^-2)
    # ตรวจด้วย MC แล้ว (test_ou_phi_bias_matches_kendall_formula):
    #   - สูตรนี้ UNDER-correct 10-39% และแย่ลงเมื่อ phi -> 1
    #     phi=0.95 N=100: empirical -0.0478 vs theory -0.0385  (ratio 1.24)
    #     phi=0.99 N=200: empirical -0.0270 vs theory -0.0199  (ratio 1.36)
    #   - แต่ยัง "ลด |bias| ของ phi ได้ทุกกรณี" (ตรวจ 12 เซลล์: ALL BETTER)
    #   - พยายาม fit สูตรใหม่ -(a+b*phi)/N จาก MC grid -> OOS better rate 0%
    #     (overfit: a ติดลบ, correction กลับด้าน) => ไม่ใช้
    # สรุป: คงสูตรคลาสสิกไว้ เพราะพิสูจน์ทางทฤษฎี + ลด bias ได้จริง
    #       ส่วนที่เหลือเป็นข้อจำกัด Jensen ที่แก้ไม่ได้ (ดู test_ou_halflife_bias_table)
    phi = phi_hat + (1.0 + 3.0 * phi_hat) / n if kendall_correct else phi_hat
    # guard: อย่าให้ phi ชนเพดาน ไม่งั้น theta -> 0 และ half-life ระเบิด
    # (เดิม clip ที่ 0.9999 ทำให้ HL = ln2/1e-4 ~ 6931 ซึ่งไร้ความหมาย)
    phi = float(np.clip(phi, -0.9999, 0.999))
    if phi >= 0.999:
        # over-corrected จนไม่เหลือข้อมูล -> คืน bad แทนตัวเลขหลอก
        return OUFit(phi, np.nan, np.nan, np.nan, np.nan, adf_t, False, np.nan)

    if phi <= 0.0:                     # oscillatory / ไม่ใช่ OU
        return OUFit(phi, np.nan, np.nan, np.nan, np.nan, adf_t, False, np.nan)

    theta = -np.log(phi) / dt
    mu = c / (1.0 - phi) if abs(1.0 - phi) > 1e-8 else float(x.mean())
    var_eq = s2 / max(1.0 - phi ** 2, EPS)
    sigma_eq = np.sqrt(var_eq)
    hl = np.log(2.0) / theta if theta > 0 else np.inf
    z = (x[-1] - mu) / max(sigma_eq, EPS)
    sigma = np.sqrt(max(2.0 * theta * var_eq, 0.0))
    return OUFit(phi, theta, mu, sigma, hl, adf_t, bool(stationary), float(z))


def ou_signal(df, window=200, price_col='close', z_entry=1.5,
              hl_min=2.0, hl_max=60.0, use_log=True):
    """
    คืน (signal, confidence)
    ยิงเฉพาะเมื่อ: stationary + half-life อยู่ในช่วงที่เทรดได้ + |z| เกินเกณฑ์
    """
    p = df[price_col].to_numpy(float)
    if len(p) < window + 5:
        return 0, 0.0
    seg = np.log(np.maximum(p[-window:], EPS)) if use_log else p[-window:]
    f = fit_ou(seg)
    if not f.stationary or not np.isfinite(f.half_life):
        return 0, 0.0
    if not (hl_min <= f.half_life <= hl_max):
        return 0, 0.0
    if abs(f.z) < z_entry:
        return 0, 0.0
    sig = -1 if f.z > 0 else 1          # สูงกว่าค่าดุลยภาพ -> ขาย
    conf = float(np.clip((abs(f.z) - z_entry) / 2.0, 0.0, 1.0))
    return sig, conf


# ==================================================================
# 2) FRACTIONAL DIFFUSION -> HURST (DFA)
# ==================================================================
def dfa_hurst(x, min_scale=8, max_scale=None, n_scales=12):
    """
    Detrended Fluctuation Analysis บน "ผลตอบแทน"
      H > 0.5 = persistent (trending)
      H = 0.5 = random walk
      H < 0.5 = anti-persistent (mean-reverting)
    ทนต่อ non-stationarity มากกว่า R/S และใช้ได้กับ n ระดับร้อย
    """
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 64:
        return np.nan
    max_scale = max_scale or n // 4
    if max_scale <= min_scale:
        return np.nan

    y = np.cumsum(x - x.mean())
    scales = np.unique(np.logspace(np.log10(min_scale),
                                   np.log10(max_scale), n_scales).astype(int))
    F, S = [], []
    for s in scales:
        m = n // s
        if m < 2:
            continue
        seg = y[:m * s].reshape(m, s)
        t = np.arange(s, dtype=float)
        A = np.column_stack([np.ones(s), t])
        coef, *_ = np.linalg.lstsq(A, seg.T, rcond=None)   # fit ทุก segment พร้อมกัน
        det = seg.T - A @ coef
        F.append(np.sqrt(np.mean(det ** 2)))
        S.append(s)
    if len(S) < 4:
        return np.nan
    slope = np.polyfit(np.log(S), np.log(np.maximum(F, EPS)), 1)[0]
    return float(slope)


def hurst_regime(df, window=256, price_col='close', band=0.05):
    """คืน (regime, H) ; regime: 1=trending, -1=mean-reverting, 0=random walk"""
    p = df[price_col].to_numpy(float)
    if len(p) < window + 2:
        return 0, np.nan
    r = np.diff(np.log(np.maximum(p[-(window + 1):], EPS)))
    H = dfa_hurst(r)
    if not np.isfinite(H):
        return 0, np.nan
    if H > 0.5 + band:
        return 1, H
    if H < 0.5 - band:
        return -1, H
    return 0, H


# ==================================================================
# 3) MERTON JUMP DIFFUSION -> BNS bipower jump test
# ==================================================================
_MU1 = np.sqrt(2.0 / np.pi)          # E|Z|
_MU43 = 0.8309                        # E|Z|^(4/3)

def bns_jump_test(returns):
    """
    Barndorff-Nielsen & Shephard (2006)
      RV = sum r^2                    (มี jump)
      BV = mu1^-2 sum |r_i||r_{i-1}|  (ทน jump)
      Z  ~ N(0,1) ภายใต้สมมติฐาน "ไม่มี jump"
    คืน (z_stat, relative_jump)
    """
    r = np.asarray(returns, float)
    r = r[np.isfinite(r)]
    n = len(r)
    if n < 20:
        return np.nan, np.nan

    RV = float(np.sum(r ** 2))
    BV = float(_MU1 ** -2 * np.sum(np.abs(r[1:]) * np.abs(r[:-1])))
    if RV <= EPS or BV <= EPS:
        return np.nan, np.nan

    a = np.abs(r) ** (4.0 / 3.0)
    TQ = float(n * _MU43 ** -3 * np.sum(a[2:] * a[1:-1] * a[:-2]))
    RJ = (RV - BV) / RV
    var = (np.pi ** 2 / 4.0 + np.pi - 5.0) / n * max(1.0, TQ / BV ** 2)
    if var <= EPS:
        return np.nan, RJ
    return float(RJ / np.sqrt(var)), float(RJ)


def jump_signal(df, window=60, price_col='close', z_th=3.0):
    """
    jump ที่ยืนยันทางสถิติ -> โมเมนตัมระยะสั้นตามทิศ jump
    (ไม่ใช่สัญญาณกลับตัว — งานวิจัย jump ส่วนใหญ่พบ continuation ระยะสั้น)
    """
    p = df[price_col].to_numpy(float)
    if len(p) < window + 2:
        return 0, 0.0
    r = np.diff(np.log(np.maximum(p[-(window + 1):], EPS)))
    z, rj = bns_jump_test(r)
    if not np.isfinite(z) or z < z_th:
        return 0, 0.0
    return (1 if r[-1] > 0 else -1), float(np.clip((z - z_th) / 3.0, 0, 1))


# ==================================================================
# 4) HESTON -> vol regime (ไม่ใช่ทิศทาง)
# ==================================================================
def vol_regime(df, short=20, long=100, price_col='close'):
    """คืน (regime, ratio) ; 1=vol ขยาย, -1=vol หด, 0=ปกติ"""
    p = df[price_col].to_numpy(float)
    if len(p) < long + 2:
        return 0, np.nan
    r = np.diff(np.log(np.maximum(p, EPS)))
    vs = np.std(r[-short:], ddof=1)
    vl = np.std(r[-long:], ddof=1)
    if vl <= EPS:
        return 0, np.nan
    ratio = vs / vl
    if ratio > 1.3:
        return 1, float(ratio)
    if ratio < 0.7:
        return -1, float(ratio)
    return 0, float(ratio)


# ==================================================================
# 5) แทนที่ Lorenz/Lyapunov -> Permutation Entropy
# ==================================================================
def permutation_entropy(x, order=4, delay=1, normalize=True):
    """
    Bandt-Pompe (2002) — วัดความซับซ้อน ใช้ได้กับ n ระดับร้อย
    (Lyapunov ต้อง >=10,000 จุด ถึงจะไม่ใช่ตัวเลขสุ่ม)
      PE -> 1 = สุ่มเต็มที่ ; PE ต่ำ = มีโครงสร้าง/ทำนายได้บ้าง
    """
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    m = n - (order - 1) * delay
    if m < 20:
        return np.nan
    emb = np.column_stack([x[i * delay: i * delay + m] for i in range(order)])
    patterns = np.argsort(emb, axis=1, kind='stable')
    # เข้ารหัส permutation เป็นเลขฐาน order
    code = np.zeros(m, dtype=np.int64)
    for j in range(order):
        code = code * order + patterns[:, j]
    _, cnt = np.unique(code, return_counts=True)
    p = cnt / cnt.sum()
    H = -np.sum(p * np.log(p))
    if normalize:
        # np.math ถูกถอดออกใน numpy >= 2.0 -> ใช้ math.factorial
        H /= np.log(math.factorial(order))
    return float(H)


def pe_null_mean(n, order=4, delay=1):
    """ค่า PE เฉลี่ยของ iid noise ที่ความยาว n (finite-sample bias)

    สำคัญมาก: PE ของ iid ที่ n จำกัด "ไม่เท่ากับ 1.0"
    ตรวจด้วย MC (test_pe_finite_sample_bias):
      N=128 -> 0.9740   N=256 -> 0.9872
      N=512 -> 0.9940   N=2048 -> 0.9985
    สูตรเชิงประจักษ์ (fit จาก MC, order=4):
      PE_null(n) ~= 1 - 0.30/n^0.55
    ถ้าใช้ threshold คงที่ 0.96 จะปิดการเทรด 99.7% ของกรณี iid ที่ N=256
    """
    n = max(int(n), 20)
    return float(1.0 - 0.30 / (n ** 0.55))


def complexity_gate(df, window=256, price_col='close', pe_max=None,
                    n_sigma=3.0):
    """PE สูงเกิน = ตลาดสุ่มจริง -> ปิดการเทรด (เป็น gate ไม่ใช่ signal)

    pe_max: ถ้าไม่ระบุ จะ calibrate อัตโนมัติจาก pe_null_mean(window)
            + n_sigma * sd ของ null (sd ~ 0.005 ที่ N=256)
    """
    p = df[price_col].to_numpy(float)
    if len(p) < window + 2:
        return False, np.nan
    r = np.diff(np.log(np.maximum(p[-(window + 1):], EPS)))
    pe = permutation_entropy(r, order=4)
    if not np.isfinite(pe):
        return False, np.nan
    if pe_max is None:
        # calibrate: null mean + margin (sd ของ null ~ 0.005 ที่ N=256)
        pe_max = pe_null_mean(len(r)) + n_sigma * 0.005
    return bool(pe <= pe_max), pe


# ==================================================================
# 6) DIAGNOSTICS — จับ dead signal / redundancy / N_eff
# ==================================================================
def diagnose_signal_panel(panel: pd.DataFrame, weights: dict,
                          warmup=100, verbose=True):
    """
    panel: คอลัมน์ <name>_sig
    ตรวจ (ก) สัญญาณตาย (ข) dead-weight dilution (Theorem 5)
         (ค) redundancy + N_eff (Theorem 6)
    """
    names = [c[:-4] for c in panel.columns if c.endswith('_sig')]
    S = panel[[f'{n}_sig' for n in names]].iloc[warmup:]

    fire = S.abs().mean()
    dead = [n for n in names if fire[f'{n}_sig'] < 1e-9]
    nanr = S.isna().mean()

    w_all = sum(abs(weights.get(n, 0.0)) for n in names)
    w_dead = sum(abs(weights.get(n, 0.0)) for n in dead)
    dilution = (w_dead / w_all) if w_all > 0 else 0.0

    C = S.fillna(0.0).corr().fillna(0.0).to_numpy()
    lam = np.linalg.eigvalsh(C)
    lam = np.clip(lam, 0, None)
    n_eff = float(lam.sum() ** 2 / max((lam ** 2).sum(), EPS))

    rep = {
        'n_signals': len(names),
        'dead': dead,
        'dead_weight_frac': round(dilution, 4),
        'effective_threshold_multiplier': round(1.0 / max(1 - dilution, EPS), 3),
        'N_eff': round(n_eff, 2),
        'top_corr_pairs': _top_pairs(S.fillna(0.0).corr(), k=8),
    }
    if verbose:
        print("\n=== SIGNAL PANEL DIAGNOSTICS ===")
        print(f"  สัญญาณทั้งหมด        : {rep['n_signals']}")
        print(f"  สัญญาณตาย            : {dead if dead else 'ไม่มี'}")
        print(f"  น้ำหนักที่ตาย        : {dilution:.1%}")
        print(f"  threshold จริง       : x{rep['effective_threshold_multiplier']} "
              f"ของที่ตั้งไว้  <-- Theorem 5")
        print(f"  N_eff (อิสระจริง)    : {n_eff:.2f} จาก {len(names)}")
        print(f"  คู่ที่ซ้ำกันมากสุด   :")
        for a, b, v in rep['top_corr_pairs']:
            print(f"      {a:<22} ~ {b:<22} rho={v:+.3f}")
    return rep


def _top_pairs(corr, k=8):
    out = []
    cols = list(corr.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            out.append((cols[i], cols[j], float(corr.iloc[i, j])))
    return sorted(out, key=lambda t: -abs(t[2]))[:k]


def renormalize_weights(weights: dict, dead: list):
    """ตัดน้ำหนักที่ตายออกแล้ว normalize ใหม่ — แก้ Theorem 5"""
    live = {k: v for k, v in weights.items() if k not in dead}
    tot = sum(abs(v) for v in live.values())
    if tot <= EPS:
        return {}
    return {k: v / tot for k, v in live.items()}