"""
test_de_core_validation.py
ฝังพารามิเตอร์จริงลงข้อมูลสังเคราะห์ -> เช็คว่า estimator กู้คืนได้ไหม
รัน: python test_de_core_validation.py   (หรือ pytest -v -s)

ปรัชญา: validate the validator ก่อน แล้วค่อย validate estimator
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy import stats

from de_core import (fit_ou, dfa_hurst, bns_jump_test, permutation_entropy,
                     ou_signal, hurst_regime, jump_signal, pe_null_mean)

EPS = 1e-12
RNG0 = 12345


# ==================================================================
# 0) GENERATORS — ต้องพิสูจน์ก่อนว่า generator เองถูกต้อง
# ==================================================================
def gen_ou(n, theta, mu, sigma, dt=1.0, x0=None, seed=None):
    """Exact discretization — ไม่มี discretization error
       X_{t+dt} = mu + (X_t-mu)e^{-theta dt} + eps,
       Var(eps) = sigma^2(1-e^{-2 theta dt})/(2 theta)"""
    rng = np.random.default_rng(seed)
    phi = np.exp(-theta * dt)
    sd = sigma * np.sqrt((1 - phi**2) / (2 * theta))
    x = np.empty(n)
    x[0] = mu if x0 is None else x0
    e = rng.normal(0, sd, n)
    for i in range(1, n):
        x[i] = mu + (x[i-1] - mu) * phi + e[i]
    return x


def gen_fgn(n, H, seed=None):
    """fractional Gaussian noise — Davies-Harte circulant embedding (exact)"""
    rng = np.random.default_rng(seed)
    M = 1
    while M < n:
        M *= 2
    k = np.arange(M + 1, dtype=float)
    g = 0.5 * (np.abs(k - 1)**(2*H) - 2*np.abs(k)**(2*H) + np.abs(k + 1)**(2*H))
    g[0] = 1.0
    row = np.concatenate([g, g[-2:0:-1]])            # length 2M
    lam = np.fft.fft(row).real
    if np.min(lam) < -1e-8:                          # embedding ไม่ non-negative
        lam = np.clip(lam, 0.0, None)
    L = len(lam)
    W = np.zeros(L, dtype=complex)
    V = rng.normal(size=L)
    W[0] = np.sqrt(lam[0] / L) * V[0]
    W[M] = np.sqrt(lam[M] / L) * V[M]
    j = np.arange(1, M)
    W[j] = np.sqrt(lam[j] / (2 * L)) * (V[2*j - 1] + 1j * V[2*j])
    W[L - j] = np.conj(W[j])
    x = np.fft.fft(W).real[:n]
    s = x.std()
    return x / s if s > EPS else x                   # normalize (ไม่กระทบ H)


def gen_jump_diffusion(n, sigma=0.01, lam=0.02, jump_sd=0.05, seed=None):
    """Merton: diffusion + compound Poisson jumps ; คืน (returns, jump_mask)"""
    rng = np.random.default_rng(seed)
    r = rng.normal(0, sigma, n)
    nj = rng.poisson(lam, n)
    mask = nj > 0
    r[mask] += rng.normal(0, jump_sd, mask.sum()) * np.sqrt(nj[mask])
    return r, mask


def to_df(returns, p0=100.0, noise_hl=0.0, seed=None):
    """แปลง log-returns -> OHLCV ที่ high/low สอดคล้อง"""
    rng = np.random.default_rng(seed)
    c = p0 * np.exp(np.cumsum(returns))
    o = np.concatenate([[p0], c[:-1]])
    w = np.abs(rng.normal(0, np.std(returns) * 0.5, len(c))) * c
    return pd.DataFrame({
        'open': o, 'close': c,
        'high': np.maximum(o, c) + w, 'low': np.minimum(o, c) - w,
        'volume': rng.integers(1000, 5000, len(c)).astype(float),
    }, index=pd.date_range('2020-01-01', periods=len(c), freq='h'))


# ==================================================================
# 1) VALIDATE THE VALIDATOR
# ==================================================================
def test_gen_ou_is_correct():
    """ตรวจ generator ด้วย autocorrelation เชิงทฤษฎี rho(k) = e^{-theta k}"""
    theta, n = 0.05, 200_000
    x = gen_ou(n, theta, 0.0, 1.0, seed=RNG0)
    for k in (1, 5, 10):
        emp = np.corrcoef(x[k:], x[:-k])[0, 1]
        th = np.exp(-theta * k)
        assert abs(emp - th) < 0.02, f"lag {k}: emp={emp:.4f} theory={th:.4f}"
    assert abs(x.std() - 1.0 / np.sqrt(2 * theta)) / (1/np.sqrt(2*theta)) < 0.05


def test_gen_fgn_is_correct():
    """ตรวจด้วย self-similarity: Var(sum_m) = m^{2H} Var(x)"""
    for H in (0.3, 0.5, 0.7):
        x = gen_fgn(32768, H, seed=RNG0)
        v1 = x.var()
        slopes = []
        for m in (4, 8, 16, 32):
            agg = x[:len(x)//m*m].reshape(-1, m).sum(1)
            slopes.append((np.log(agg.var()/v1), np.log(m)))
        H_hat = np.polyfit([s[1] for s in slopes],
                           [s[0] for s in slopes], 1)[0] / 2
        assert abs(H_hat - H) < 0.06, f"generator เพี้ยน: H={H} -> {H_hat:.3f}"


# ==================================================================
# 2) OU ESTIMATOR — ใจกลางของ PART นี้
# ==================================================================
def _hl_true(theta, dt=1.0):
    return np.log(2.0) / theta


def _mc_ou(n_obs, theta, n_rep=400, sigma=1.0, seed=RNG0):
    """Monte Carlo: เทียบ half-life ก่อน/หลัง Kendall correction"""
    hl_true = _hl_true(theta)
    raw, cor, adf_rej = [], [], 0
    for i in range(n_rep):
        x = gen_ou(n_obs, theta, 0.0, sigma, seed=seed + i)
        f0 = fit_ou(x, kendall_correct=False)
        f1 = fit_ou(x, kendall_correct=True)
        if np.isfinite(f0.half_life): raw.append(f0.half_life)
        if np.isfinite(f1.half_life): cor.append(f1.half_life)
        if f1.stationary: adf_rej += 1
    raw, cor = np.array(raw), np.array(cor)

    def stat(a):
        if len(a) == 0:
            return dict(bias=np.nan, bias_pct=np.nan, rmse=np.nan, med=np.nan)
        return dict(bias=a.mean() - hl_true,
                    bias_pct=100 * (a.mean() - hl_true) / hl_true,
                    rmse=np.sqrt(np.mean((a - hl_true)**2)),
                    med=np.median(a))
    return hl_true, stat(raw), stat(cor), adf_rej / n_rep


def test_ou_halflife_bias_table():
    """ผลหลัก: ตาราง bias/RMSE ของ half-life ก่อน-หลัง Kendall"""
    print("\n" + "="*92)
    print("OU HALF-LIFE RECOVERY  (400 reps ต่อเซลล์)")
    print("="*92)
    print(f"{'N':>5} {'theta':>7} {'HL_true':>8} | {'RAW bias%':>10} {'RAW rmse':>9} "
          f"| {'KEN bias%':>10} {'KEN rmse':>9} | {'ADF pwr':>8}")
    print("-"*92)
    rows = []
    for n_obs in (100, 200, 500, 1000):
        for theta in (0.0513, 0.1386, 0.3466):     # HL = 13.5, 5.0, 2.0
            hl, r, c, pwr = _mc_ou(n_obs, theta)
            rows.append((n_obs, theta, hl, r, c, pwr))
            print(f"{n_obs:5d} {theta:7.4f} {hl:8.2f} | {r['bias_pct']:9.1f}% "
                  f"{r['rmse']:9.3f} | {c['bias_pct']:9.1f}% {c['rmse']:9.3f} "
                  f"| {pwr:7.1%}")
    print("-"*92)
    print("หมายเหตุ: HL(phi)=ln2/(-ln phi) เป็นฟังก์ชันนูน -> Jensen ทำให้")
    print("          E[HL(phi_hat)] > HL(E[phi_hat]) ดังนั้นแก้ phi ให้ไม่เอนเอียง")
    print("          ก็ยัง 'ไม่' ทำให้ HL ไม่เอนเอียง  <-- ข้อจำกัดที่ต้องรู้")
    print("          => Kendall ตรวจที่ระดับ PHI เท่านั้น (ดู test_ou_phi_bias_*)")
    print("          => ที่ N<500 และ HL ยาว (theta<0.06) อย่าเชื่อค่า HL เชิงตัวเลข")

    # ยืนยัน: ที่ N เล็ก RAW ต้องประเมิน HL ต่ำกว่าจริงอย่างมีนัย
    n100 = [r for r in rows if r[0] == 100 and abs(r[1] - 0.0513) < 1e-6][0]
    assert n100[3]['bias_pct'] < -20, "ควรเห็น underestimate ชัดเจนที่ N=100"

    # Kendall ต้องลด |bias| ของ PHI ลงได้จริง (ไม่ใช่ของ HL — Jensen ครอบงำ)
    # ตรวจแบบตรงไปตรงมา: bias ของ phi ก่อน/หลัง correction
    theta = 0.0513
    phi_true = np.exp(-theta)
    raw_b, cor_b = [], []
    for i in range(400):
        x = gen_ou(100, theta, 0.0, 1.0, seed=RNG0 + i)
        f0 = fit_ou(x, kendall_correct=False)
        f1 = fit_ou(x, kendall_correct=True)
        if np.isfinite(f0.phi):
            raw_b.append(f0.phi - phi_true)
        if np.isfinite(f1.phi):
            cor_b.append(f1.phi - phi_true)
    raw_b, cor_b = np.mean(raw_b), np.mean(cor_b)
    print(f"\n  bias(phi) N=100 phi={phi_true:.4f}: RAW={raw_b:+.5f} "
          f"KENDALL={cor_b:+.5f}")
    assert abs(cor_b) < abs(raw_b), "Kendall ไม่ช่วยลด bias ของ phi"
    # และต้องไม่ over-correct จนกลายเป็นบวกก้อนใหญ่
    assert abs(cor_b) < 0.02, "Kendall over-correct (bias กลับด้านแรงเกินไป)"


def test_ou_phi_bias_matches_kendall_formula():
    """ตรวจสูตร bias ของ phi ด้วย Monte Carlo

    พบว่า: สูตรคลาสสิก Kendall(1954) -(1+3phi)/N UNDER-correct 10-39%
    และแย่ลงเมื่อ phi -> 1 (phi สูง = half-life ยาว = เคสที่ ou_signal ยิงจริง)
      phi=0.95 N=100: empirical -0.0478 vs theory -0.0385  (ratio 1.24)
      phi=0.99 N=200: empirical -0.0270 vs theory -0.0199  (ratio 1.36)

    พยายาม fit สูตรใหม่ -(a+b*phi)/N จาก MC grid -> OOS better rate 0%
    (overfit: a ติดลบ, correction กลับด้าน) => ไม่ใช้

    สรุป: คงสูตรคลาสสิก เพราะ (1) พิสูจน์ทางทฤษฎี (2) ลด |bias| ของ phi
    ได้ทุกกรณีที่ทดสอบ (12 เซลล์) แม้จะ under-correct บ้าง
    """
    print("\n=== ตรวจสูตร Kendall bias ===")
    print(f"{'phi':>6} {'N':>5} {'empirical':>12} {'classic':>11} "
          f"{'ratio':>8} {'|corr|<|raw|':>13}")
    print("-" * 62)
    all_better = True
    for phi_true, N in [(0.95, 100), (0.95, 200), (0.90, 100), (0.80, 200)]:
        theta = -np.log(phi_true)
        raw, cor = [], []
        for i in range(600):
            x = gen_ou(N, theta, 0.0, 1.0, seed=RNG0 + i)
            f0 = fit_ou(x, kendall_correct=False)
            f1 = fit_ou(x, kendall_correct=True)
            if np.isfinite(f0.phi):
                raw.append(f0.phi - phi_true)
            if np.isfinite(f1.phi):
                cor.append(f1.phi - phi_true)
        emp = np.mean(raw)
        classic = -(1 + 3 * phi_true) / N
        ratio = emp / classic
        better = abs(np.mean(cor)) < abs(emp)
        all_better &= better
        print(f"{phi_true:6.2f} {N:5d} {emp:+12.5f} {classic:+11.5f} "
              f"{ratio:8.3f} {'OK' if better else 'WORSE':>13}")
        # สูตรคลาสสิกต้องทำนายทิศทางถูก (เครื่องหมายตรง) และไม่เพี้ยนเกิน 2x
        assert 0.8 < ratio < 2.0, "สูตรคลาสสิกเพี้ยนเกินไป"
    assert all_better, "Kendall ต้องลด |bias| ของ phi ได้ทุกกรณี"


def test_ou_adf_type1_error_on_random_walk():
    """สำคัญที่สุด: random walk ต้องถูกปฏิเสธ ~alpha เท่านั้น (ไม่ใช่ mean reversion ปลอม)"""
    rng = np.random.default_rng(RNG0)
    false_pos = 0
    n_rep = 500
    for i in range(n_rep):
        rw = np.cumsum(rng.normal(0, 1, 250))
        if fit_ou(rw).stationary:
            false_pos += 1
    rate = false_pos / n_rep
    print(f"\n  ADF Type-I error บน random walk = {rate:.3%} (ตั้งไว้ 5%)")
    assert rate < 0.10, f"ADF gate รั่ว {rate:.1%} -> จะเจอ mean reversion ปลอม"


def test_ou_without_adf_gate_is_catastrophic():
    """แสดงว่าถ้าไม่มี ADF gate จะเลวร้ายแค่ไหน"""
    rng = np.random.default_rng(RNG0)
    hl = []
    for i in range(300):
        rw = np.cumsum(rng.normal(0, 1, 250))
        f = fit_ou(rw, kendall_correct=False)
        if np.isfinite(f.half_life):
            hl.append(f.half_life)
    hl = np.array(hl)
    in_range = np.mean((hl >= 2) & (hl <= 60))
    print(f"\n  random walk: มี half-life 'เทรดได้' (2-60) {in_range:.1%} ของครั้ง")
    print(f"     median HL = {np.median(hl):.1f} (ค่าจริง = อนันต์)")
    assert in_range > 0.10, "ถ้าไม่มี gate จะเห็น mean reversion ปลอมเยอะ"


def test_ou_signal_no_fire_on_random_walk():
    """สัญญาณจริง (มี gate) ต้องเงียบบน random walk"""
    rng = np.random.default_rng(RNG0)
    fires = 0
    for i in range(200):
        r = rng.normal(0, 0.01, 400)
        s, _ = ou_signal(to_df(r, seed=i))
        fires += (s != 0)
    print(f"\n  ou_signal ยิงบน random walk {fires}/200 = {fires/200:.1%}")
    assert fires / 200 < 0.12


def test_ou_signal_fires_on_true_ou():
    """power: ต้องยิงบน OU จริงที่ half-life อยู่ในช่วงเทรดได้"""
    fires = 0
    for i in range(200):
        x = gen_ou(400, theta=0.12, mu=np.log(100), sigma=0.02,
                   seed=RNG0 + i)              # HL ~ 5.8
        df = pd.DataFrame({'close': np.exp(x)})
        df['open'] = df['close'].shift(1).fillna(df['close'])
        df['high'] = df[['open', 'close']].max(1) * 1.001
        df['low'] = df[['open', 'close']].min(1) * 0.999
        s, _ = ou_signal(df)
        fires += (s != 0)
    print(f"  ou_signal ยิงบน OU จริง {fires}/200 = {fires/200:.1%}  (power)")
    assert fires / 200 > 0.20, "power ต่ำเกินไป"


# ==================================================================
# 3) HURST / DFA
# ==================================================================
def test_dfa_recovery_table():
    print("\n" + "="*72)
    print("DFA HURST RECOVERY  (200 reps)")
    print("="*72)
    print(f"{'H_true':>7} {'N':>6} {'mean':>8} {'bias':>8} {'sd':>7} {'RMSE':>7}")
    print("-"*72)
    worst = 0.0
    for H in (0.3, 0.4, 0.5, 0.6, 0.7):
        for N in (256, 512, 2048):
            est = [dfa_hurst(gen_fgn(N, H, seed=RNG0 + i)) for i in range(200)]
            est = np.array([e for e in est if np.isfinite(e)])
            b, sd = est.mean() - H, est.std()
            rmse = np.sqrt(b**2 + sd**2)
            worst = max(worst, abs(b))
            print(f"{H:7.2f} {N:6d} {est.mean():8.3f} {b:+8.3f} {sd:7.3f} {rmse:7.3f}")
    print("-"*72)
    assert worst < 0.10, f"DFA bias สูงสุด {worst:.3f} — เกินที่ยอมรับได้"


def test_hurst_band_calibration():
    """band=0.05 ให้ false-regime rate เท่าไรบน H=0.5 จริง"""
    for N in (256, 512):
        wrong = 0
        for i in range(300):
            x = gen_fgn(N, 0.5, seed=RNG0 + i)
            df = to_df(x * 0.01, seed=i)
            reg, _ = hurst_regime(df, window=min(N, 256))
            wrong += (reg != 0)
        print(f"\n  H=0.5 จริง N={N}: ตัดสินผิดเป็น trend/MR {wrong/300:.1%}")
        if N >= 512:
            assert wrong / 300 < 0.45, "band แคบเกิน -> regime กระพริบ"


def test_hurst_redundant_with_adx():
    """เช็คว่า Hurst ซ้ำกับ ADX แค่ไหน (Theorem 6)"""
    # เดิม import จาก mt5_core ซึ่งไม่มีในโปรเจกต์นี้ -> ใช้ ADX ภายในไฟล์แทน
    def adx(df, period=14):
        h, l, c = df['high'], df['low'], df['close']
        up = h.diff()
        dn = -l.diff()
        plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
        minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
        tr = pd.concat([h - l, (h - c.shift()).abs(),
                        (l - c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.ewm(alpha=1.0 / period, adjust=False).mean()
        pdi = 100 * pd.Series(plus_dm, index=df.index).ewm(
            alpha=1.0 / period, adjust=False).mean() / atr.replace(0, np.nan)
        mdi = 100 * pd.Series(minus_dm, index=df.index).ewm(
            alpha=1.0 / period, adjust=False).mean() / atr.replace(0, np.nan)
        dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
        return pd.DataFrame({'ADX': dx.ewm(alpha=1.0 / period,
                                           adjust=False).mean()})

    rng = np.random.default_rng(RNG0)
    H_vals, adx_vals = [], []
    for i in range(150):
        H = rng.uniform(0.3, 0.7)
        df = to_df(gen_fgn(400, H, seed=RNG0 + i) * 0.01, seed=i)
        _, h = hurst_regime(df, window=256)
        a = adx(df, 14)['ADX'].iloc[-1]
        if np.isfinite(h) and np.isfinite(a):
            H_vals.append(h); adx_vals.append(a)
    rho = np.corrcoef(H_vals, adx_vals)[0, 1]
    print(f"\n  corr(Hurst, ADX) = {rho:+.3f}")
    print("     |rho|>0.6 => นับข้อมูลซ้ำ ควรเก็บตัวเดียว")


# ==================================================================
# 4) BNS JUMP TEST
# ==================================================================
def test_bns_size_and_power():
    print("\n" + "="*78)
    print("BNS JUMP TEST — size (false positive) & power")
    print("="*78)
    print(f"{'window':>7} | {'size@z=3':>10} {'size@z=4':>10} | "
          f"{'power lam=.02':>14} {'power lam=.05':>14}")
    print("-"*78)
    for w in (30, 60, 120, 250):
        # size: ไม่มี jump
        rng = np.random.default_rng(RNG0)
        z_null = []
        for i in range(400):
            r = rng.normal(0, 0.01, w)
            z, _ = bns_jump_test(r)
            if np.isfinite(z): z_null.append(z)
        z_null = np.array(z_null)
        s3 = float((z_null > 3).mean()); s4 = float((z_null > 4).mean())

        pw = {}
        for lam in (0.02, 0.05):
            hits = 0
            for i in range(300):
                r, m = gen_jump_diffusion(w, 0.01, lam, 0.05, seed=RNG0 + i)
                if not m.any(): continue
                z, _ = bns_jump_test(r)
                hits += (np.isfinite(z) and z > 3)
            pw[lam] = hits / 300
        print(f"{w:7d} | {s3:10.2%} {s4:10.2%} | {pw[0.02]:13.1%} {pw[0.05]:13.1%}")
    print("-"*78)
    print("theory: P(Z>3)=0.13%, P(Z>4)=0.003% ภายใต้ null")
    print("ถ้า size >> theory แปลว่า asymptotic ยังไม่ทำงานที่ window นั้น")


def test_bns_recommended_window():
    """หา window เล็กสุดที่ size ยังคุมได้"""
    rng = np.random.default_rng(RNG0)
    ok_w = None
    for w in (30, 60, 120, 250, 500):
        z = [bns_jump_test(rng.normal(0, 0.01, w))[0] for _ in range(500)]
        z = np.array([v for v in z if np.isfinite(v)])
        if (z > 3).mean() < 0.01:
            ok_w = w; break
    print(f"\n  window เล็กสุดที่ size@z=3 < 1% คือ {ok_w}")
    print(f"     (de_core ตั้ง default window=60 — ปรับตามผลนี้)")
    assert ok_w is not None


# ==================================================================
# 5) PERMUTATION ENTROPY
# ==================================================================
def test_pe_finite_sample_bias():
    """PE ของ iid ไม่เท่ากับ 1 ที่ N จำกัด -> threshold 0.96 ต้อง calibrate

    พบว่า pe_max=0.96 คงที่ ปิดการเทรด 99.7% ของกรณี iid ที่ N=256
    (PE_null(256)=0.9872) => ต้อง calibrate ตาม N ด้วย pe_null_mean()
    """
    print("\n=== PE finite-sample bias (iid noise, order=4) ===")
    rng = np.random.default_rng(RNG0)
    for N in (128, 256, 512, 2048):
        v = [permutation_entropy(rng.normal(0, 1, N), order=4) for _ in range(200)]
        v = np.array(v)
        print(f"  N={N:5d}: mean={v.mean():.4f} sd={v.std():.4f} "
              f"p5={np.percentile(v,5):.4f}  pe_null_mean={pe_null_mean(N):.4f}")
    v256 = np.array([permutation_entropy(rng.normal(0, 1, 256), order=4)
                     for _ in range(300)])
    gate_kills = (v256 > 0.96).mean()
    print(f"\n  ที่ N=256 gate pe_max=0.96 (คงที่) ปิดการเทรด {gate_kills:.1%} ของกรณี iid")
    assert v256.mean() < 1.0

    # --- ตรวจว่า calibration ใหม่ไม่ปิดทุกอย่าง ---
    cal = pe_null_mean(256) + 3.0 * 0.005
    kills_cal = (v256 > cal).mean()
    print(f"  gate ที่ calibrate (pe_max={cal:.4f}) ปิดการเทรด {kills_cal:.1%}")
    assert kills_cal < 0.05, "gate ที่ calibrate ยังปิดมากเกินไป"
    # และต้องยังจับ deterministic chaos ได้
    x = np.empty(2000); x[0] = 0.4
    for i in range(1, 2000):
        x[i] = 3.99 * x[i-1] * (1 - x[i-1])
    pe_chaos = permutation_entropy(np.diff(x), order=4)
    print(f"  PE(logistic map)={pe_chaos:.4f} -> ยังต่ำกว่า gate {cal:.4f}: "
          f"{pe_chaos < cal}")
    assert pe_chaos < cal, "gate ที่ calibrate จับ chaos ไม่ได้"


def test_pe_detects_structure():
    """logistic map (deterministic chaos) ต้องได้ PE ต่ำกว่า iid ชัดเจน"""
    x = np.empty(2000); x[0] = 0.4
    for i in range(1, 2000):
        x[i] = 3.99 * x[i-1] * (1 - x[i-1])
    pe_chaos = permutation_entropy(np.diff(x), order=4)
    pe_iid = permutation_entropy(np.random.default_rng(1).normal(0, 1, 2000), order=4)
    print(f"\n  PE(logistic map)={pe_chaos:.4f}  PE(iid)={pe_iid:.4f}")
    assert pe_chaos < pe_iid - 0.05


# ==================================================================
# 6) MINIMUM DETECTABLE EFFECT
# ==================================================================
def mde_table(rr=2.0, alpha=0.05, power=0.80):
    z = stats.norm.ppf(1 - alpha/2) + stats.norm.ppf(power)
    print("\n" + "="*80)
    print(f"MINIMUM DETECTABLE EFFECT  (RR={rr}:1, alpha={alpha}, power={power:.0%})")
    print("="*80)
    print(f"{'win rate':>9} {'sigma_R':>9} | " +
          " ".join(f"{'N='+str(n):>9}" for n in (100, 500, 2000, 10000)))
    print("-"*80)
    for p in (0.30, 0.35, 0.40, 0.45):
        mu = p*rr - (1-p)
        var = p*(rr-mu)**2 + (1-p)*(-1-mu)**2
        sd = np.sqrt(var)
        cells = [f"{z*sd/np.sqrt(n):9.4f}" for n in (100, 500, 2000, 10000)]
        print(f"{p:9.2f} {sd:9.3f} | " + " ".join(cells))
    print("-"*80)
    print("อ่าน: ตัวเลขในตาราง = edge (หน่วย R) ที่เล็กที่สุดที่ 'เห็น' ได้")
    print("      edge จริงที่คาดไว้ 0.03-0.10 R => ต้องการ N หลักพันถึงหมื่น")
    print("      และต้องเป็น N_eff (หลังหักผลของ overlapping windows)")


def test_mde_report():
    mde_table()
    z = stats.norm.ppf(0.975) + stats.norm.ppf(0.80)
    p, rr = 0.40, 2.0
    mu = p*rr - (1-p)
    sd = np.sqrt(p*(rr-mu)**2 + (1-p)*(-1-mu)**2)
    n_need = (z*sd/0.05)**2
    print(f"\n  N ที่ต้องใช้เพื่อยืนยัน edge=0.05R : {n_need:,.0f} events")
    assert n_need > 5000


# ==================================================================
if __name__ == "__main__":
    tests = [(k, v) for k, v in list(globals().items())
             if k.startswith('test_') and callable(v)]
    ok, fail = 0, []
    for name, fn in tests:
        try:
            fn(); ok += 1; print(f"\n[PASS] {name}")
        except AssertionError as e:
            fail.append((name, str(e)[:160])); print(f"\n[FAIL] {name}")
        except Exception as e:
            fail.append((name, f"{type(e).__name__}: {e}")); print(f"\n[ERR ] {name}")
    print(f"\n{'='*80}\nรวม {len(tests)} | ผ่าน {ok} | ตก {len(fail)}\n{'='*80}")
    for n, m in fail:
        print(f"  {n}\n     -> {m}")