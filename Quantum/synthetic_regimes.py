"""
synthetic_regimes.py — Regime-Switching Synthetic Data Generator
================================================================
จุดประสงค์: สร้างข้อมูลสังเคราะห์ที่ "โหด" และใกล้เคียงตลาดจริง
            เพื่อทดสอบว่า harness (quantum_infogain) ยังเที่ยงตรง
            เมื่อข้อมูลไม่ stationary

ทำไมต้องมี:
  calibration test เดิม (test_harness_calibration.py) ใช้ข้อมูล iid
  ซึ่งพิสูจน์ได้แค่ว่า harness ทำงานถูกบนข้อมูล "สะอาด"
  แต่ตลาดจริงมี:
    1. Regime switching   — การกระจายตัวเปลี่ยนตามเวลา (bull/bear/chop)
    2. Volatility clustering — GARCH: vol สูงต่อเนื่องเป็นก้อน
    3. Fat tails + jumps  — ราคากระโดด (Merton jump diffusion)
  ทั้งสามอย่างนี้ทำให้:
    - circular_shift_null อาจ calibrate ผิด (สมมติ stationarity)
    - effective_n ประมาณต่ำเกิน -> KEEP ปลอม
    - CMI_given_regime ต้องพิสูจน์ว่าตัดผล regime ได้จริง

ฟังก์ชันหลัก:
  gen_markov_regime(n, P, seed)              — Markov chain (regime labels)
  gen_garch_regime(n, omega, alpha, beta, ...) — GARCH(1,1) returns
  gen_jump_diffusion(n, mu, sigma, lam, ...)   — Merton jump diffusion
  gen_regime_pair(n, ...)                    — คืน (x, y, true_mi_per_regime, labels)
  gen_regime_series(n, ...)                  — คืน DataFrame OHLCV ครบชุด

รัน self-test: python synthetic_regimes.py
"""
from __future__ import annotations
import numpy as np
import pandas as pd


# ==================================================================
# 1) MARKOV REGIME CHAIN
# ==================================================================
# regime id: 0 = chop (sideways), 1 = bull (trend up), -1 = bear (trend down)
REGIME_NAMES = {0: 'chop', 1: 'bull', -1: 'bear'}

# transition matrix เริ่มต้น (rows = from, cols = to) สำหรับ [chop, bull, bear]
DEFAULT_P = np.array([
    [0.94, 0.03, 0.03],   # chop -> chop/bull/bear
    [0.05, 0.92, 0.03],   # bull -> ...
    [0.05, 0.03, 0.92],   # bear -> ...
], float)

# ลำดับ index ของ state ใน P
_STATE_ORDER = np.array([0, 1, -1])


def gen_markov_regime(n, P=None, seed=0, p0=None):
    """
    สร้าง Markov chain ของ regime labels

    Parameters
    ----------
    n : int            จำนวนแท่ง
    P : (3,3) array    transition matrix, rows = [chop, bull, bear]
    seed : int
    p0 : (3,) array    initial distribution (default = stationary-ish uniform)

    Returns
    -------
    labels : (n,) int array  ค่าใน {0, 1, -1}
    """
    P = DEFAULT_P if P is None else np.asarray(P, float)
    if P.shape != (3, 3):
        raise ValueError('P ต้องเป็น (3,3)')
    # normalize rows กันผู้ใช้ส่งค่าที่ไม่ sum=1
    P = P / P.sum(axis=1, keepdims=True)

    rng = np.random.default_rng(seed)
    p0 = np.full(3, 1.0 / 3.0) if p0 is None else np.asarray(p0, float)
    p0 = p0 / p0.sum()

    labels = np.empty(n, int)
    s = int(rng.choice(3, p=p0))
    labels[0] = _STATE_ORDER[s]
    for t in range(1, n):
        s = int(rng.choice(3, p=P[s]))
        labels[t] = _STATE_ORDER[s]
    return labels


def regime_durations(labels):
    """คืน list ของ (regime, start, length) — ใช้ตรวจว่า regime ไม่สลับถี่เกิน"""
    out = []
    if len(labels) == 0:
        return out
    cur = labels[0]
    start = 0
    for t in range(1, len(labels)):
        if labels[t] != cur:
            out.append((int(cur), start, t - start))
            cur = labels[t]
            start = t
    out.append((int(cur), start, len(labels) - start))
    return out


# ==================================================================
# 2) GARCH(1,1) — volatility clustering
# ==================================================================
def gen_garch_regime(n, omega=1e-5, alpha=0.10, beta=0.85,
                     regime=0, seed=0, burn=200):
    """
    GARCH(1,1):  sigma2_t = omega + alpha*e_{t-1}^2 + beta*sigma2_{t-1}
                 r_t = sigma_t * z_t,  z_t ~ N(0,1)

    regime ปรับ drift และ scale ของ omega:
      bull (+1) -> drift บวก, vol ต่ำ
      bear (-1) -> drift ลบ, vol สูง
      chop ( 0) -> drift ~0, vol กลาง

    ต้องมี alpha + beta < 1 เพื่อ stationarity

    Returns
    -------
    r : (n,) float array  log-returns
    sigma : (n,) float array  conditional volatility
    """
    if alpha + beta >= 1.0:
        raise ValueError(f'alpha+beta ต้อง < 1 (ได้ {alpha+beta:.3f})')

    drift, vol_mult = {
        1: (0.0004, 0.7),
        -1: (-0.0006, 1.8),
        0: (0.0, 1.0),
    }[int(regime)]

    rng = np.random.default_rng(seed)
    total = n + burn
    om = omega * vol_mult

    # seed sigma2 ที่ unconditional variance
    s2 = np.empty(total)
    s2[0] = om / max(1e-12, 1.0 - alpha - beta)
    e = np.empty(total)
    e[0] = 0.0
    for t in range(1, total):
        s2[t] = om + alpha * e[t - 1] ** 2 + beta * s2[t - 1]
        e[t] = np.sqrt(s2[t]) * rng.standard_normal()

    r = e[burn:] + drift
    return r, np.sqrt(s2[burn:])


# ==================================================================
# 3) MERTON JUMP DIFFUSION
# ==================================================================
def gen_jump_diffusion(n, mu=0.0, sigma=0.01, lam=0.02,
                       jump_mu=-0.005, jump_sigma=0.03, seed=0):
    """
    Merton jump diffusion:
      dS/S = (mu - lam*k) dt + sigma dW + (J-1) dN
      N ~ Poisson(lam),  ln J ~ N(jump_mu, jump_sigma^2)
      k = E[J-1] = exp(jump_mu + jump_sigma^2/2) - 1

    lam = ความน่าจะเป็นต่อแท่งที่จะมี jump
    jump_mu < 0 = jumps เอียงลง (crash risk) เหมือนตลาดจริง

    Returns
    -------
    r : (n,) float array  log-returns (รวม jump)
    jump_mask : (n,) bool array  แท่งที่มี jump
    """
    rng = np.random.default_rng(seed)
    k = np.exp(jump_mu + 0.5 * jump_sigma ** 2) - 1.0
    diff = (mu - lam * k) + sigma * rng.standard_normal(n)

    n_jump = rng.poisson(lam, n)
    jump_mask = n_jump > 0
    jump = np.zeros(n)
    # แท่งที่มี jump มากกว่า 1 ครั้ง (หายาก) รวมผล
    for i in np.where(jump_mask)[0]:
        jump[i] = rng.normal(jump_mu, jump_sigma, int(n_jump[i])).sum()
    return diff + jump, jump_mask


# ==================================================================
# 4) REGIME PAIR — สำหรับ validate CMI_given_regime
# ==================================================================
def gen_regime_pair(n, P=None, coupling_by_regime=None, p_flip_by_regime=None,
                    seed=0, rho=0.0):
    """
    สร้างคู่ (x, y) ที่ MI ขึ้นกับ regime — หัวใจของการทดสอบ CMI

    แนวคิด:
      - regime ถูกสร้างด้วย Markov chain
      - ในแต่ละ regime, y ถูกสร้างจาก x ด้วย "ช่องสัญญาณ" ที่มี noise ต่างกัน
        * p_flip_by_regime[r] = 0.5  -> MI ใน regime นั้น = 0
        * p_flip_by_regime[r] = 0.0  -> MI ใน regime นั้น = ln2
      - ดังนั้น MI รวม (marginal) จะสูง แต่ CMI_given_regime ควรต่ำ
        ถ้า regime ถูกใช้เป็น conditioning variable อย่างถูกต้อง

    Parameters
    ----------
    n : int
    P : (3,3) transition matrix
    coupling_by_regime : dict {regime: coupling}  (ทางเลือกที่ 2)
    p_flip_by_regime : dict {regime: p_flip}      (ทางเลือกที่ 1, default)
    rho : float  autocorrelation ของ x (0 = iid)

    Returns
    -------
    x, y : (n,) int arrays ใน {0,1}
    true_mi_per_regime : dict {regime: MI จริง (nats)}
    labels : (n,) int array
    """
    if p_flip_by_regime is None and coupling_by_regime is None:
        # default: สัญญาณจริงเฉพาะใน bull, ไม่มีใน chop/bear
        p_flip_by_regime = {1: 0.10, 0: 0.50, -1: 0.50}
    if p_flip_by_regime is None:
        # แปลง coupling -> p_flip แบบ monotone (coupling สูง = flip น้อย)
        p_flip_by_regime = {r: float(np.clip(0.5 - 0.5 * c, 0.0, 0.5))
                            for r, c in coupling_by_regime.items()}

    labels = gen_markov_regime(n, P, seed=seed)
    rng = np.random.default_rng(seed + 1)

    # x: iid หรือ AR(1) แล้ว sign
    if rho > 0:
        e = np.zeros(n)
        for t in range(1, n):
            e[t] = rho * e[t - 1] + rng.standard_normal()
        x = (e > 0).astype(int)
    else:
        x = rng.integers(0, 2, n)

    y = np.empty(n, int)
    for r in np.unique(labels):
        m = (labels == r)
        pf = float(p_flip_by_regime.get(int(r), 0.5))
        flip = rng.random(int(m.sum())) < pf
        y[m] = np.where(flip, 1 - x[m], x[m])

    true_mi = {int(r): _true_mi_binary(float(p_flip_by_regime.get(int(r), 0.5)))
               for r in np.unique(labels)}
    return x, y, true_mi, labels


def _true_mi_binary(p_flip):
    """MI จริง (nats) ของ binary symmetric channel"""
    if p_flip <= 0.0 or p_flip >= 1.0:
        return float(np.log(2))
    h = -(p_flip * np.log(p_flip) + (1 - p_flip) * np.log(1 - p_flip))
    return float(np.log(2) - h)


def true_mi_mixture(p_flip_by_regime, P=None, n=200000, seed=0):
    """
    ประมาณ MI จริงของ mixture (marginal, ไม่ conditioning บน regime)
    โดย Monte Carlo — ใช้เป็นค่าอ้างอิงว่า MI รวมสูงกว่า CMI แค่ไหน

    ถ้า harness ถูกต้อง: CMI_given_regime ควร << MI_marginal
    """
    x, y, _, labels = gen_regime_pair(n, P, p_flip_by_regime=p_flip_by_regime,
                                      seed=seed)
    from quantum_infogain import mi_miller_madow
    return float(mi_miller_madow(x, y))


# ==================================================================
# 5) REGIME SERIES — OHLCV ครบชุด (สำหรับทดสอบ pipeline จริง)
# ==================================================================
def gen_regime_series(n, P=None, seed=0, s0=100.0,
                      omega=1e-5, alpha=0.10, beta=0.85,
                      lam=0.02, jump_mu=-0.005, jump_sigma=0.03,
                      base_vol=0.01):
    """
    สร้าง DataFrame OHLCV ที่มี regime switching + GARCH + jumps ครบ
    โครงสร้างเหมือนข้อมูล MT5 M1 (index = DatetimeIndex)

    Returns
    -------
    df : DataFrame [open, high, low, close, volume, Regime]
    """
    labels = gen_markov_regime(n, P, seed=seed)

    r = np.empty(n)
    for r_id in np.unique(labels):
        m = (labels == r_id)
        idx = np.where(m)[0]
        rr, _ = gen_garch_regime(len(idx), omega, alpha, beta,
                                 regime=int(r_id), seed=seed + int(r_id) + 7)
        r[idx] = rr

    # เติม jumps
    jr, jmask = gen_jump_diffusion(n, mu=0.0, sigma=0.0, lam=lam,
                                   jump_mu=jump_mu, jump_sigma=jump_sigma,
                                   seed=seed + 99)
    r = r + jr

    close = s0 * np.exp(np.cumsum(r))
    # สร้าง OHLC จาก close + intrabar noise
    rng = np.random.default_rng(seed + 123)
    wick = np.abs(rng.standard_normal(n)) * base_vol * close
    open_ = np.empty(n)
    open_[0] = s0
    open_[1:] = close[:-1]
    high = np.maximum(open_, close) + wick
    low = np.minimum(open_, close) - wick
    volume = (1000 * (1.0 + 3.0 * np.abs(r) / max(1e-9, base_vol))
              * rng.uniform(0.5, 1.5, n))

    idx = pd.date_range('2024-01-01', periods=n, freq='1min')
    df = pd.DataFrame(dict(open=open_, high=high, low=low, close=close,
                           volume=volume, Regime=labels), index=idx)
    df.attrs['jump_mask'] = jmask
    return df


# ==================================================================
# SELF-TEST
# ==================================================================
def _self_test():
    print('=' * 78)
    print('SYNTHETIC REGIMES — self test')
    print('=' * 78)

    # 1) Markov
    lab = gen_markov_regime(5000, seed=1)
    durs = regime_durations(lab)
    print(f'\n1) Markov regime: n=5000, จำนวน regime blocks={len(durs)}')
    for r in (0, 1, -1):
        m = (lab == r)
        print(f'   {REGIME_NAMES[r]:>5}: {m.sum():>5} แท่ง '
              f'({100*m.mean():.1f}%)')
    avg = np.mean([d[2] for d in durs])
    print(f'   ความยาว regime เฉลี่ย = {avg:.1f} แท่ง')

    # 2) GARCH
    print('\n2) GARCH(1,1) — volatility clustering')
    for reg in (1, 0, -1):
        r, s = gen_garch_regime(3000, regime=reg, seed=2)
        # autocorr ของ |r| ต้องเป็นบวก (clustering)
        a = np.abs(r - r.mean())
        ac1 = float(np.corrcoef(a[1:], a[:-1])[0, 1])
        print(f'   {REGIME_NAMES[reg]:>5}: std={r.std():.5f} '
              f'AC1(|r|)={ac1:+.3f} (ต้อง > 0)')

    # 3) Jump diffusion
    print('\n3) Merton jump diffusion')
    r, jm = gen_jump_diffusion(10000, lam=0.02, seed=3)
    print(f'   jump rate={jm.mean():.4f} (คาด ~0.02), '
          f'kurtosis={float(pd.Series(r).kurtosis()):.2f} (ต้อง > 3)')

    # 4) Regime pair + CMI
    print('\n4) Regime pair — MI marginal vs CMI given regime')
    from quantum_infogain import mi_miller_madow, cmi
    x, y, tmi, labels = gen_regime_pair(20000, seed=4)
    mi_marg = mi_miller_madow(x, y)
    cmi_reg = cmi(x, y, labels)
    print(f'   true MI per regime: {tmi}')
    print(f'   MI marginal = {mi_marg:.4f}')
    print(f'   CMI|regime  = {cmi_reg:.4f}')
    print(f'   -> CMI ควรต่ำกว่า MI marginal มาก '
          f'(ตัดผล regime ออกได้)')

    # 5) OHLCV series
    print('\n5) Regime series (OHLCV)')
    df = gen_regime_series(3000, seed=5)
    print(f'   shape={df.shape}, cols={list(df.columns)}')
    print(f'   close range=[{df.close.min():.2f}, {df.close.max():.2f}]')
    print(f'   jumps={int(df.attrs["jump_mask"].sum())} แท่ง')
    print(f'   OHLC valid: '
          f'{bool(((df.high >= df[["open","close"]].max(axis=1)) & (df.low <= df[["open","close"]].min(axis=1))).all())}')
    print('\n✅ self test เสร็จ')


if __name__ == '__main__':
    _self_test()
