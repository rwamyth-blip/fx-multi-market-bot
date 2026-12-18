"""
test_harness_calibration.py — Synthetic Ground-Truth Validator
==============================================================
จุดประสงค์: พิสูจน์ว่า "เครื่องมือวัด" (quantum_infogain harness) เที่ยงตรง
            ก่อนจะเชื่อคำตัดสินของมัน

เหตุผล: ถ้า harness มี bias/variance สูง คำตัดสิน KEEP/REJECT ก็ไร้ค่า
        เราจึงสร้างข้อมูลที่ "รู้คำตอบ" (ground truth) แล้วดูว่า harness
        ตอบตรงกับความจริงหรือไม่

การทดสอบ 7 ชุด:
  A) MI ESTIMATOR ACCURACY   — mi_miller_madow ตรงกับ MI จริงแค่ไหน
  B) NULL CALIBRATION        — เมื่อ MI=0 ต้อง reject ~95% (Type I error = 5%)
  C) POWER CURVE             — เมื่อ MI เพิ่มขึ้น ต้องจับได้มากขึ้น (monotone)
  D) AUTOCORR ROBUSTNESS     — circular-shift null กัน false positive
                               จาก autocorrelation ได้จริงไหม (เทียบ iid perm)
  E) EFFECTIVE N             — n_eff ลดลงตาม autocorrelation
  F) BH-FDR                  — คุม false discovery rate
  G) REGIME-SWITCHING        — harness ยังเที่ยงตรงเมื่อข้อมูลไม่ stationary
                               (Markov regime + GARCH + jumps)

รัน: python test_harness_calibration.py
"""
from __future__ import annotations
import sys
import os
import warnings
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from quantum_infogain import (mi_plug_in, mi_miller_madow, cmi,
                              circular_shift_null, effective_n, bh_fdr,
                              block_matched_control)
from synthetic_regimes import (gen_markov_regime, gen_garch_regime,
                               gen_jump_diffusion, gen_regime_pair,
                               gen_regime_series, regime_durations,
                               true_mi_mixture, _true_mi_binary)

# ==================================================================
# GROUND-TRUTH GENERATORS
# ==================================================================
def gen_binary_pair(n, p_flip, seed=0):
    """
    สร้าง (S, Y) ที่ MI รู้ค่าจริง
      S ~ Bernoulli(0.5)
      Y = S ถ้าไม่ flip, = 1-S ถ้า flip
      p_flip = 0.5 -> MI = 0 (independent)
      p_flip = 0.0 -> MI = ln2 = 0.6931 (deterministic)

    MI จริง = ln2 - H(p_flip)  โดย H = binary entropy
    """
    rng = np.random.default_rng(seed)
    s = rng.integers(0, 2, n)
    flip = rng.random(n) < p_flip
    y = np.where(flip, 1 - s, s)
    return s, y


def true_mi_binary(p_flip):
    """MI จริง (nats) ของคู่ binary symmetric channel"""
    if p_flip <= 0.0 or p_flip >= 1.0:
        return float(np.log(2))
    h = -(p_flip * np.log(p_flip) + (1 - p_flip) * np.log(1 - p_flip))
    return float(np.log(2) - h)


def gen_ar1_pair(n, rho, coupling, seed=0):
    """
    สร้างคู่ที่มี autocorrelation (จำลองสัญญาณที่ถูก forward-fill)
      x_t = rho*x_{t-1} + e_t
      y_t = sign(x_t) ผสม noise ตาม coupling
    ใช้ทดสอบว่า circular-shift null กัน false positive ได้จริง
    """
    rng = np.random.default_rng(seed)
    x = np.zeros(n)
    for t in range(1, n):
        x[t] = rho * x[t - 1] + rng.standard_normal()
    # y = x + noise ; coupling=0 -> independent
    y = coupling * x + rng.standard_normal(n)
    return np.sign(x).astype(int), np.sign(y).astype(int)


# ==================================================================
# A) MI ESTIMATOR ACCURACY
# ==================================================================
def test_mi_estimator_accuracy(verbose=True):
    """mi_miller_madow ต้องใกล้ MI จริง และ bias ต้องลดเมื่อ N โต

    หมายเหตุ: ที่ N ใหญ่ bias ของทั้ง plug-in และ MM ต่างก็ ~0
              การเทียบที่ N ใหญ่จึงเป็น noise -> ต้องเทียบที่ N เล็ก
              ซึ่งเป็นจุดที่ debias มีค่าจริง
    """
    if verbose:
        print("\n" + "=" * 78)
        print("A) MI ESTIMATOR ACCURACY — mi_miller_madow vs ค่าจริง")
        print("=" * 78)
        print(f"{'p_flip':>8} {'MI_true':>9} {'N':>7} {'MI_plug':>9} "
              f"{'MI_MM':>9} {'bias_plug':>10} {'bias_MM':>9}")
        print("-" * 78)

    rows = []
    for p_flip in (0.5, 0.4, 0.3, 0.2, 0.1, 0.0):
        mi_true = true_mi_binary(p_flip)
        for n in (50, 100, 200, 1000, 5000):
            plug, mm = [], []
            for rep in range(50):
                s, y = gen_binary_pair(n, p_flip, seed=1000 * rep + n)
                plug.append(mi_plug_in(s, y))
                mm.append(mi_miller_madow(s, y))
            bp = np.mean(plug) - mi_true
            bm = np.mean(mm) - mi_true
            rows.append(dict(p_flip=p_flip, mi_true=mi_true, n=n,
                             plug=np.mean(plug), mm=np.mean(mm),
                             bias_plug=bp, bias_mm=bm))
            if verbose:
                print(f"{p_flip:>8.2f} {mi_true:>9.4f} {n:>7} "
                      f"{np.mean(plug):>9.4f} {np.mean(mm):>9.4f} "
                      f"{bp:>+10.4f} {bm:>+9.4f}")

    df = pd.DataFrame(rows)

    # เกณฑ์ 1: ที่ N เล็ก (50) MM ต้องลด |bias| โดยเฉลี่ยทั้ง grid
    #   หมายเหตุ: MM เป็น first-order correction = (kx-1)(ky-1)/(2N) = 0.5/N
    #   - เมื่อ plug-in bias เป็นบวก (p_flip สูง) MM หักออก -> ดีขึ้น
    #   - เมื่อ plug-in bias เป็นลบ (p_flip=0, MI=ln2 ใกล้ saturation)
    #     MM หักเกิน -> แย่ลงเล็กน้อย
    #   นี่คือข้อจำกัดที่รู้กันของ Miller-Madow ไม่ใช่ bug
    #   สิ่งที่รับประกันได้คือ "ลด bias โดยเฉลี่ย" ไม่ใช่ "ทุก cell"
    small = df[df['n'] == 50]
    mean_abs_plug = small['bias_plug'].abs().mean()
    mean_abs_mm = small['bias_mm'].abs().mean()
    ok_small = mean_abs_mm < mean_abs_plug
    n_better = int((small['bias_mm'].abs() < small['bias_plug'].abs()).sum())
    if verbose:
        print(f"\n  ที่ N=50: |bias| เฉลี่ย plug-in={mean_abs_plug:.5f} -> "
              f"MM={mean_abs_mm:.5f}  (ลดลง "
              f"{100*(1-mean_abs_mm/mean_abs_plug):.0f}%)")
        print(f"  จำนวน cell ที่ MM ดีกว่า: {n_better}/{len(small)}")

    # เกณฑ์ 2: bias ของ MM ต้องลดลงเมื่อ N โต (ที่ p_flip=0.5, MI_true=0)
    indep = df[df['p_flip'] == 0.5].sort_values('n')
    ok_shrink = abs(indep['bias_mm'].iloc[-1]) < abs(indep['bias_mm'].iloc[0])

    # เกณฑ์ 3: ที่ N ใหญ่ MM ต้องแม่นจริง (|bias| < 0.005)
    big = df[df['n'] == 5000]
    ok_accurate = (big['bias_mm'].abs() < 0.005).all()

    if verbose:
        print(f"  [{'PASS' if ok_small else 'FAIL'}] MM ลด |bias| เฉลี่ย "
              f"ที่ N=50")
        print(f"  [{'PASS' if ok_shrink else 'FAIL'}] bias ลดลงเมื่อ N โต "
              f"(p_flip=0.5: {indep['bias_mm'].iloc[0]:+.5f} -> "
              f"{indep['bias_mm'].iloc[-1]:+.5f})")
        print(f"  [{'PASS' if ok_accurate else 'FAIL'}] |bias_MM| < 0.005 "
              f"ที่ N=5000")
    return ok_small and ok_shrink and ok_accurate, df


# ==================================================================
# B) NULL CALIBRATION — Type I error
# ==================================================================
def test_null_calibration(verbose=True, n_rep=200, n=1000, n_perm=200):
    """
    เมื่อ MI=0 จริง (p_flip=0.5) p-value ต้อง uniform
    -> reject ที่ alpha=0.05 ควรได้ ~5% (ไม่เกิน 10%)
    """
    if verbose:
        print("\n" + "=" * 78)
        print("B) NULL CALIBRATION — Type I error เมื่อ MI=0 จริง")
        print("=" * 78)

    pvals = []
    for rep in range(n_rep):
        s, y = gen_binary_pair(n, 0.5, seed=7000 + rep)
        _, _, p = circular_shift_null(s, y, mi_miller_madow,
                                      n_perm=n_perm, min_shift=50, seed=rep)
        pvals.append(p)
    pvals = np.array(pvals)

    for alpha in (0.01, 0.05, 0.10):
        rate = float((pvals < alpha).mean())
        # binomial 95% CI คร่าว ๆ
        se = np.sqrt(alpha * (1 - alpha) / n_rep)
        lo, hi = alpha - 1.96 * se, alpha + 1.96 * se
        ok = lo <= rate <= hi
        if verbose:
            print(f"  alpha={alpha:.2f} -> reject rate={rate:.3f} "
                  f"(คาด {alpha:.2f}, 95%CI [{lo:.3f},{hi:.3f}]) "
                  f"[{'PASS' if ok else 'FAIL'}]")

    # p-value ควร uniform: KS test แบบ manual (ไม่พึ่ง scipy)
    pv = np.sort(pvals)
    ecdf = np.arange(1, len(pv) + 1) / len(pv)
    ks = float(np.max(np.abs(ecdf - pv)))
    ks_crit = 1.36 / np.sqrt(len(pv))          # alpha=0.05
    ok_ks = ks < ks_crit
    if verbose:
        print(f"\n  KS statistic={ks:.4f} (critical={ks_crit:.4f}) "
              f"[{'PASS' if ok_ks else 'FAIL'}] p-value ~ Uniform(0,1)")
    return ok_ks, pvals


# ==================================================================
# C) POWER CURVE — monotonicity
# ==================================================================
def test_power_curve(verbose=True, n_rep=60, n=1000, n_perm=200):
    """
    เมื่อ MI จริงเพิ่มขึ้น อัตราการ reject ต้องเพิ่มขึ้น (monotone)
    และต้องถึง 100% ที่ MI สูง
    """
    if verbose:
        print("\n" + "=" * 78)
        print("C) POWER CURVE — จับสัญญาณได้มากขึ้นเมื่อ MI จริงสูงขึ้น")
        print("=" * 78)
        print(f"{'p_flip':>8} {'MI_true':>9} {'power@0.05':>12} {'MI_net':>9}")
        print("-" * 78)

    rows = []
    for p_flip in (0.5, 0.45, 0.4, 0.35, 0.3, 0.2, 0.1):
        mi_true = true_mi_binary(p_flip)
        rej, nets = 0, []
        for rep in range(n_rep):
            s, y = gen_binary_pair(n, p_flip, seed=9000 + rep)
            obs, null_mu, p = circular_shift_null(
                s, y, mi_miller_madow, n_perm=n_perm, min_shift=50, seed=rep)
            rej += (p < 0.05)
            nets.append(obs - null_mu)
        power = rej / n_rep
        rows.append(dict(p_flip=p_flip, mi_true=mi_true, power=power,
                         mi_net=float(np.mean(nets))))
        if verbose:
            print(f"{p_flip:>8.2f} {mi_true:>9.4f} {power:>12.3f} "
                  f"{np.mean(nets):>9.4f}")

    df = pd.DataFrame(rows)
    # monotone: power ต้องไม่ลดลงเมื่อ MI_true เพิ่ม (ยอมให้ noise เล็กน้อย)
    d = df.sort_values('mi_true')
    diffs = np.diff(d['power'].to_numpy())
    ok_mono = (diffs >= -0.10).all()
    ok_high = d['power'].iloc[-1] >= 0.95
    ok_low = d[d['p_flip'] == 0.5]['power'].iloc[0] <= 0.15
    if verbose:
        print(f"\n  [{'PASS' if ok_mono else 'FAIL'}] power เพิ่มขึ้นแบบ monotone")
        print(f"  [{'PASS' if ok_high else 'FAIL'}] power >= 0.95 ที่ MI สูงสุด "
              f"({d['power'].iloc[-1]:.3f})")
        print(f"  [{'PASS' if ok_low else 'FAIL'}] power <= 0.15 ที่ MI=0 "
              f"({d[d['p_flip']==0.5]['power'].iloc[0]:.3f})")
    return ok_mono and ok_high and ok_low, df


# ==================================================================
# D) AUTOCORRELATION ROBUSTNESS
# ==================================================================
def test_autocorr_robustness(verbose=True, n_rep=100, n=1000, n_perm=200):
    """
    หัวใจ: เมื่อสัญญาณมี autocorrelation สูง (rho=0.95) แต่ MI=0 จริง
      - iid permutation  -> false positive สูง (พิสูจน์ว่าทำไมต้องใช้ circular)
      - circular shift   -> false positive ~5% (ถูกต้อง)
    """
    if verbose:
        print("\n" + "=" * 78)
        print("D) AUTOCORR ROBUSTNESS — circular-shift vs iid permutation")
        print("=" * 78)
        print("   สัญญาณ AR(1) rho=0.95, coupling=0 (MI=0 จริง)")
        print(f"{'method':>18} {'reject@0.05':>13} {'verdict':>10}")
        print("-" * 78)

    def iid_perm_null(x, y, stat_fn, n_perm=200, seed=0):
        rng = np.random.default_rng(seed)
        obs = stat_fn(x, y)
        null = np.array([stat_fn(x, rng.permutation(y)) for _ in range(n_perm)])
        return obs, float(null.mean()), max(float((null >= obs).mean()),
                                            1.0 / n_perm)

    res = {}
    for label, fn in (('iid permutation', iid_perm_null),
                      ('circular shift', circular_shift_null)):
        rej = 0
        for rep in range(n_rep):
            s, y = gen_ar1_pair(n, 0.95, 0.0, seed=11000 + rep)
            _, _, p = fn(s, y, mi_miller_madow, n_perm=n_perm, seed=rep)
            rej += (p < 0.05)
        res[label] = rej / n_rep
        if verbose:
            v = 'OK' if res[label] <= 0.15 else 'INFLATED'
            print(f"{label:>18} {res[label]:>13.3f} {v:>10}")

    ok = res['circular shift'] <= 0.15
    if verbose:
        print(f"\n  [{'PASS' if ok else 'FAIL'}] circular-shift ควบคุม "
              f"false positive ได้ (<=0.15)")
        if res['iid permutation'] > res['circular shift']:
            print(f"  ℹ️  iid permutation ให้ false positive สูงกว่า "
                  f"({res['iid permutation']:.3f} vs {res['circular shift']:.3f})")
            print(f"      -> ยืนยันว่าจำเป็นต้องใช้ circular-shift null")
    return ok, res


# ==================================================================
# E) EFFECTIVE N
# ==================================================================
def test_effective_n(verbose=True):
    """n_eff ต้องลดลงเมื่อ autocorrelation สูงขึ้น"""
    if verbose:
        print("\n" + "=" * 78)
        print("E) EFFECTIVE N — ลดลงตาม autocorrelation")
        print("=" * 78)
        print(f"{'rho':>8} {'n_eff':>10} {'ratio':>9}")
        print("-" * 78)

    rows = []
    for rho in (0.0, 0.3, 0.6, 0.9, 0.95, 0.99):
        s, _ = gen_ar1_pair(2000, rho, 0.0, seed=42)
        ne = effective_n(s)
        rows.append(dict(rho=rho, n_eff=ne, ratio=ne / 2000))
        if verbose:
            print(f"{rho:>8.2f} {ne:>10} {ne/2000:>9.3f}")

    df = pd.DataFrame(rows)
    ok = (df['n_eff'].diff().dropna() <= 0).all()
    if verbose:
        print(f"\n  [{'PASS' if ok else 'FAIL'}] n_eff ลดลงแบบ monotone "
              f"เมื่อ rho เพิ่ม")
    return ok, df


# ==================================================================
# F) BH-FDR
# ==================================================================
def test_bh_fdr(verbose=True):
    """BH-FDR ต้องคุม false discovery rate ได้"""
    if verbose:
        print("\n" + "=" * 78)
        print("F) BH-FDR — คุม false discovery rate")
        print("=" * 78)

    rng = np.random.default_rng(0)
    m, n_sig = 100, 20
    p = rng.uniform(0, 1, m)
    p[:n_sig] = rng.uniform(0, 0.001, n_sig)     # 20 ตัวจริง
    q = bh_fdr(p)
    # ตัวที่ p เล็กมากต้องถูก reject
    ok_detect = (q[:n_sig] < 0.05).all()
    # ตัวที่ p ใหญ่ต้องไม่ถูก reject
    ok_reject = (q[n_sig:] >= 0.05).all()
    if verbose:
        print(f"  ตรวจพบสัญญาณจริง {int((q[:n_sig]<0.05).sum())}/{n_sig}")
        print(f"  false positive {int((q[n_sig:]<0.05).sum())}/{m-n_sig}")
        print(f"\n  [{'PASS' if ok_detect else 'FAIL'}] จับสัญญาณจริงได้ครบ")
        print(f"  [{'PASS' if ok_reject else 'FAIL'}] ไม่มี false positive")
    return ok_detect and ok_reject, q


# ==================================================================
# G) REGIME-SWITCHING ROBUSTNESS
# ==================================================================
def test_regime_switching(verbose=True, n_rep=40, n=4000, n_perm=200):
    """
    หัวใจ: ข้อมูลจริงไม่ stationary — มี regime switching + GARCH + jumps
    ทดสอบ 4 ข้อ:

      G1) Markov chain ถูกต้อง — ความยาว regime เฉลี่ยต้อง > 5 แท่ง
          (ถ้าสลับทุกแท่ง = ไม่ใช่ regime จริง)

      G2) GARCH ให้ volatility clustering — AC1(|r|) > 0
          และ bear vol > bull vol (asymmetry เหมือนตลาดจริง)

      G3) circular_shift_null ยัง calibrate ได้บนข้อมูล regime-switching
          เมื่อ MI=0 จริง -> false positive <= 0.15
          (นี่คือข้อที่อันตรายที่สุด: null สมมติ stationarity)

      G4) CMI_given_regime ตรวจจับ "สัญญาณกระจุกตัวใน regime เดียว" ได้
          - สร้างคู่ที่ MI จริง = 0 ใน chop/bear, > 0 ใน bull
          - CMI ต้องเข้าใกล้ค่าจริง sum_r w_r * MI_r
          - และต้อง > MI marginal (เพราะ mixing เจือจาง MI)
          ⚠️ นี่คือกับดัก: CMI สูงไม่ได้แปลว่าดี แปลว่าสัญญาณเปราะบาง
    """
    if verbose:
        print("\n" + "=" * 78)
        print("G) REGIME-SWITCHING ROBUSTNESS — ข้อมูลไม่ stationary")
        print("=" * 78)

    ok_all = True

    # ---------- G1: Markov chain ----------
    lab = gen_markov_regime(n, seed=1)
    durs = regime_durations(lab)
    avg_dur = float(np.mean([d[2] for d in durs]))
    ok_g1 = avg_dur > 5.0
    ok_all &= ok_g1
    if verbose:
        print(f"\n  G1) Markov regime: {len(durs)} blocks, "
              f"ความยาวเฉลี่ย={avg_dur:.1f} แท่ง")
        for r in (0, 1, -1):
            m = (lab == r)
            print(f"      regime {r:>2}: {m.sum():>5} แท่ง "
                  f"({100*m.mean():.1f}%)")
        print(f"  [{'PASS' if ok_g1 else 'FAIL'}] ความยาว regime เฉลี่ย > 5")

    # ---------- G2: GARCH clustering ----------
    stats = {}
    for reg in (1, 0, -1):
        r, _ = gen_garch_regime(n, regime=reg, seed=2)
        a = np.abs(r - r.mean())
        stats[reg] = dict(std=float(r.std()),
                          ac1=float(np.corrcoef(a[1:], a[:-1])[0, 1]))
    ok_g2a = all(s['ac1'] > 0 for s in stats.values())
    ok_g2b = stats[-1]['std'] > stats[1]['std']      # bear vol > bull vol
    ok_g2 = ok_g2a and ok_g2b
    ok_all &= ok_g2
    if verbose:
        print(f"\n  G2) GARCH(1,1) volatility clustering")
        for reg in (1, 0, -1):
            print(f"      regime {reg:>2}: std={stats[reg]['std']:.5f} "
                  f"AC1(|r|)={stats[reg]['ac1']:+.3f}")
        print(f"  [{'PASS' if ok_g2a else 'FAIL'}] AC1(|r|) > 0 ทุก regime "
              f"(clustering)")
        print(f"  [{'PASS' if ok_g2b else 'FAIL'}] bear vol > bull vol "
              f"({stats[-1]['std']:.5f} > {stats[1]['std']:.5f})")

    # ---------- G3: null calibration บน regime-switching data ----------
    # MI=0 จริงทุก regime (p_flip=0.5) แต่ x มี autocorr สูง (rho=0.95)
    # -> นี่คือจุดที่อันตรายที่สุด: circular-shift null สมมติ stationarity
    #    ถ้า autocorr สูงมาก การ shift จะยังรักษาโครงสร้างไว้ได้หรือไม่
    # ทดสอบ 2 ระดับ: rho=0.0 (ง่าย) และ rho=0.95 (โหด)
    g3 = {}
    for rho in (0.0, 0.95):
        rej = 0
        for rep in range(n_rep):
            x, y, _, _ = gen_regime_pair(
                n, p_flip_by_regime={1: 0.5, 0: 0.5, -1: 0.5},
                seed=20000 + rep, rho=rho)
            _, _, p = circular_shift_null(x, y, mi_miller_madow,
                                          n_perm=n_perm, min_shift=50,
                                          seed=rep)
            rej += (p < 0.05)
        g3[rho] = rej / n_rep
    ok_g3 = all(v <= 0.15 for v in g3.values())
    ok_all &= ok_g3
    if verbose:
        print(f"\n  G3) circular-shift null บน regime-switching data "
              f"(MI=0 จริง, n_rep={n_rep})")
        for rho, v in g3.items():
            tag = 'ง่าย' if rho == 0.0 else 'โหด (autocorr สูง)'
            print(f"      rho={rho:.2f} [{tag:>18}]: "
                  f"false positive @0.05 = {v:.3f}")
        print(f"  [{'PASS' if ok_g3 else 'FAIL'}] false positive <= 0.15 "
              f"ทั้งสองระดับ")

    # ---------- G4: CMI ตรวจจับ regime-localized signal ----------
    x, y, tmi, labels = gen_regime_pair(n * 5, seed=4)
    mi_marg = mi_miller_madow(x, y)
    cmi_reg = cmi(x, y, labels)
    # ค่าจริง: sum_r w_r * MI_r
    w = {int(r): float((labels == r).mean()) for r in np.unique(labels)}
    true_cmi = sum(w[int(r)] * tmi[int(r)] for r in np.unique(labels))
    err_cmi = abs(cmi_reg - true_cmi)
    ok_g4a = err_cmi < 0.02                       # CMI แม่น
    ok_g4b = cmi_reg > mi_marg                    # mixing เจือจาง MI
    ok_g4 = ok_g4a and ok_g4b
    ok_all &= ok_g4
    if verbose:
        print(f"\n  G4) CMI_given_regime — สัญญาณกระจุกตัวใน regime เดียว")
        print(f"      true MI per regime: "
              f"{{{', '.join(f'{k}: {v:.4f}' for k, v in tmi.items())}}}")
        print(f"      weights: "
              f"{{{', '.join(f'{k}: {v:.3f}' for k, v in w.items())}}}")
        print(f"      MI marginal = {mi_marg:.4f}")
        print(f"      CMI|regime  = {cmi_reg:.4f}  (จริง {true_cmi:.4f}, "
              f"err {err_cmi:.4f})")
        print(f"  [{'PASS' if ok_g4a else 'FAIL'}] CMI ตรงกับค่าจริง "
              f"(err < 0.02)")
        print(f"  [{'PASS' if ok_g4b else 'FAIL'}] CMI > MI marginal "
              f"(mixing เจือจาง MI)")
        print(f"      ⚠️  CMI สูงไม่ได้แปลว่าดี — แปลว่าสัญญาณเปราะบาง")
        print(f"          (หายทันทีที่ regime เปลี่ยน)")

    return ok_all, dict(avg_dur=avg_dur, garch=stats, fp_rate=g3,
                        mi_marg=mi_marg, cmi=cmi_reg, true_cmi=true_cmi)


# ==================================================================
# MAIN
# ==================================================================
def main():
    print("=" * 78)
    print("SYNTHETIC GROUND-TRUTH VALIDATOR — ตรวจความเที่ยงตรงของ harness")
    print("=" * 78)
    print("เป้าหมาย: พิสูจน์ว่าเครื่องมือวัดเชื่อถือได้ ก่อนเชื่อคำตัดสิน KEEP/REJECT")

    results = {}
    results['A_mi_accuracy'], _ = test_mi_estimator_accuracy()
    results['B_null_calib'], _ = test_null_calibration()
    results['C_power_curve'], _ = test_power_curve()
    results['D_autocorr'], _ = test_autocorr_robustness()
    results['E_effective_n'], _ = test_effective_n()
    results['F_bh_fdr'], _ = test_bh_fdr()
    results['G_regime_switch'], _ = test_regime_switching()

    print("\n" + "=" * 78)
    print("สรุปผล CALIBRATION")
    print("=" * 78)
    for k, v in results.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    n_pass = sum(results.values())
    print("-" * 78)
    print(f"รวม {len(results)} | ผ่าน {n_pass} | ตก {len(results)-n_pass}")
    print("=" * 78)
    if n_pass == len(results):
        print("✅ HARNESS เที่ยงตรง — เชื่อคำตัดสิน KEEP/REJECT ได้")
    else:
        print("❌ HARNESS ยังไม่เที่ยงตรง — ห้ามเชื่อคำตัดสินก่อนแก้")
    return 0 if n_pass == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
