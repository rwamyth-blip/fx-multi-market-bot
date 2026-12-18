"""
quantum_infogain.py
วัดว่า 14 สัญญาณมี 'ข้อมูล' จริงหรือแค่สะท้อนเทรนด์

เครื่องมือ:
  - Mutual Information + Miller-Madow debias
  - Circular-shift null  <-- สำคัญ: กัน false positive จาก autocorrelation
  - Conditional MI given regime  <-- ตัดผลของเทรนด์ออก
  - Matched-control bootstrap (block) -> edge เป็นหน่วย R
  - BH-FDR สำหรับ 14 การทดสอบพร้อมกัน
  - mRMR redundancy selection
  - Walk-forward stability
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from mt5_core import atr
from quantum_gate import SIGNAL_NAMES, extract_signals_causal


# ==================================================================
# 1) LABELS — triple barrier (เหมือนที่ใช้กับ candlestick)
# ==================================================================
def add_labels(df, horizon=12, tp_mult=2.0, sl_mult=1.0, spread_atr=0.03,
               atr_n=14):
    d = df.copy()
    d['ATR'] = atr(d, atr_n)
    h = d['high'].to_numpy(float); l = d['low'].to_numpy(float)
    c = d['close'].to_numpy(float); a = d['ATR'].to_numpy(float)
    n = len(c); rr = tp_mult / sl_mult; cost = spread_atr / sl_mult

    R_long = np.full(n, np.nan); R_short = np.full(n, np.nan)
    for i in range(n - horizon - 1):
        if not (a[i] > 0):
            continue
        e = c[i]
        for sign, store in ((1, R_long), (-1, R_short)):
            tp = e + sign * tp_mult * a[i]
            sl = e - sign * sl_mult * a[i]
            r = np.nan
            for j in range(i + 1, i + 1 + horizon):
                if sign > 0:
                    if l[j] <= sl: r = -1.0; break
                    if h[j] >= tp: r = rr;  break
                else:
                    if h[j] >= sl: r = -1.0; break
                    if l[j] <= tp: r = rr;  break
            if np.isnan(r):
                r = sign * (c[i + horizon] - e) / (sl_mult * a[i])
            store[i] = r - cost
    d['R_long'], d['R_short'] = R_long, R_short

    # regime = ตัวแปรควบคุม
    ef = d['close'].ewm(span=20, adjust=False).mean()
    es = d['close'].ewm(span=50, adjust=False).mean()
    slope = es.diff(5) / (d['ATR'] + 1e-9)
    reg = np.zeros(n, int)
    reg[((ef > es) & (slope > 0.15)).to_numpy()] = 1
    reg[((ef < es) & (slope < -0.15)).to_numpy()] = -1
    d['Regime'] = reg
    return d


# ==================================================================
# 2) MUTUAL INFORMATION
# ==================================================================
def _contingency(x, y):
    xs = np.unique(x); ys = np.unique(y)
    t = np.zeros((len(xs), len(ys)))
    xi = {v: i for i, v in enumerate(xs)}
    yi = {v: i for i, v in enumerate(ys)}
    for a, b in zip(x, y):
        t[xi[a], yi[b]] += 1
    return t

def mi_plug_in(x, y):
    """MI (nats) จากตารางความถี่"""
    t = _contingency(x, y)
    N = t.sum()
    if N == 0: return 0.0
    p = t / N
    px = p.sum(1, keepdims=True); py = p.sum(0, keepdims=True)
    with np.errstate(divide='ignore', invalid='ignore'):
        term = p * np.log(p / (px * py))
    return float(np.nansum(term))

def mi_miller_madow(x, y):
    """แก้ bias ~ (|X|-1)(|Y|-1)/(2N)"""
    mi = mi_plug_in(x, y)
    N = len(x)
    kx = len(np.unique(x)); ky = len(np.unique(y))
    return mi - (kx - 1) * (ky - 1) / (2.0 * max(N, 1))

def cmi(x, y, z):
    """I(X;Y|Z) = Σ_z p(z) I(X;Y|Z=z) — ตัดผลของ regime ออก"""
    total = 0.0; N = len(x)
    for zv in np.unique(z):
        m = (z == zv)
        if m.sum() < 30:
            continue
        total += (m.sum() / N) * mi_miller_madow(x[m], y[m])
    return float(total)


def circular_shift_null(x, y, stat_fn, n_perm=500, min_shift=50, seed=0):
    """
    null ที่ 'รักษา autocorrelation' ของทั้งสองอนุกรม
    -> จำเป็นมากเมื่อสัญญาณถูก forward-fill ด้วย stride
       (iid permutation จะให้ p-value เล็กปลอม ๆ)
    """
    rng = np.random.default_rng(seed)
    n = len(x)
    obs = stat_fn(x, y)
    null = np.empty(n_perm)
    for i in range(n_perm):
        k = rng.integers(min_shift, n - min_shift)
        null[i] = stat_fn(x, np.roll(y, k))
    p = float((null >= obs).mean())
    return obs, float(null.mean()), max(p, 1.0 / n_perm)


def effective_n(x, max_lag=50):
    """N_eff = N(1-ρ)/(1+ρ) จาก lag-1 autocorr — บอกว่า sample จริงเหลือเท่าไร"""
    x = np.asarray(x, float)
    x = x - x.mean()
    if np.allclose(x, 0):
        return 0
    denom = np.dot(x, x)
    rho = np.dot(x[1:], x[:-1]) / denom if denom > 0 else 0.0
    rho = float(np.clip(rho, -0.999, 0.999))
    return int(len(x) * (1 - rho) / (1 + rho))


# ==================================================================
# 3) MATCHED-CONTROL (block bootstrap)
# ==================================================================
def block_matched_control(mask, outcome, stratum, block=20, n_boot=1000, seed=1):
    rng = np.random.default_rng(seed)
    ok = np.isfinite(outcome)
    ev = np.where(ok & mask)[0]
    ct = np.where(ok & ~mask)[0]
    res = dict(n=len(ev), mean_R=np.nan, ctrl_R=np.nan, edge=np.nan, p=np.nan)
    if len(ev) < 30 or len(ct) < 30:
        return res

    res['mean_R'] = float(outcome[ev].mean())
    by_s = {s: ct[stratum[ct] == s] for s in np.unique(stratum[ct])}
    es, ec = np.unique(stratum[ev], return_counts=True)
    use = [(s, c) for s, c in zip(es, ec) if s in by_s and len(by_s[s]) > 0]
    if not use:
        return res

    tot = sum(c for _, c in use)
    boot = np.empty(n_boot)
    for b in range(n_boot):
        acc = 0.0
        for s, c in use:
            pool = by_s[s]
            nblk = max(1, c // block)
            picks = []
            for _ in range(nblk):
                st = rng.integers(0, max(1, len(pool) - block))
                picks.append(pool[st:st + block])
            v = outcome[np.concatenate(picks)][:c]
            acc += v.sum() + (c - len(v)) * outcome[pool].mean()
        boot[b] = acc / tot

    ctrl = float(boot.mean())
    diff = res['mean_R'] - ctrl
    res.update(ctrl_R=ctrl, edge=diff,
               p=max(float((np.abs(boot - ctrl) >= abs(diff)).mean()), 1 / n_boot))
    return res


def bh_fdr(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    idx = np.where(np.isfinite(p))[0]
    if not len(idx): return out
    order = idx[np.argsort(p[idx])]
    m = len(order); prev = 1.0
    for r in range(m - 1, -1, -1):
        prev = min(prev, p[order[r]] * m / (r + 1))
        out[order[r]] = min(prev, 1.0)
    return out


# ==================================================================
# 4) STUDY หลัก
# ==================================================================
def run_infogain_study(df, engine, names=None, warmup=150, stride=5,
                       horizon=12, tp_mult=2.0, sl_mult=1.0, spread_atr=0.03,
                       n_perm=400, n_boot=800, alpha=0.05, verbose=True):
    names = list(names or SIGNAL_NAMES)
    d = add_labels(df, horizon, tp_mult, sl_mult, spread_atr)
    panel = extract_signals_causal(d, engine, names, warmup, stride)

    valid = np.isfinite(d['R_long'].to_numpy()) & (np.arange(len(d)) >= warmup)
    reg = d['Regime'].to_numpy()[valid]
    Rl = d['R_long'].to_numpy()[valid]
    Rs = d['R_short'].to_numpy()[valid]

    vol = pd.qcut(d['ATR'].rank(method='first'), 4, labels=False,
                  duplicates='drop').fillna(-1).astype(int).to_numpy()[valid]
    stratum = (reg + 1) * 100 + vol

    rows = []
    for k in names:
        s = panel[f'{k}_sig'].to_numpy()[valid].astype(int)
        # outcome ตามทิศที่สัญญาณบอก
        R = np.where(s > 0, Rl, np.where(s < 0, Rs, np.nan))
        y = np.where(np.isfinite(R), (R > 0).astype(int), -1)

        m = (s != 0) & (y >= 0)
        if m.sum() < 50:
            rows.append(dict(signal=k, n=int(m.sum()), status='น้อยเกินไป'))
            continue

        mi, mi_null, p_mi = circular_shift_null(
            s[m], y[m], mi_miller_madow, n_perm=n_perm)
        cmi_reg = cmi(s[m], y[m], reg[m])
        mc = block_matched_control(m, np.where(np.isfinite(R), R, np.nan),
                                   stratum, n_boot=n_boot)
        rows.append(dict(
            signal=k, n=int(m.sum()), n_eff=effective_n(s),
            fire_rate=float(m.mean()),
            MI=mi, MI_null=mi_null, MI_net=mi - mi_null, p_MI=p_mi,
            CMI_given_regime=cmi_reg,
            win=float(y[m].mean()),
            edge_R=mc['edge'], p_edge=mc['p'],
            status='ok'))

    out = pd.DataFrame(rows)
    if 'p_MI' in out:
        out['q_MI'] = bh_fdr(out['p_MI'].values)
        out['q_edge'] = bh_fdr(out['p_edge'].values)
        out['KEEP'] = ((out['q_MI'] < alpha) & (out['q_edge'] < alpha) &
                       (out['edge_R'] > 0) & (out['CMI_given_regime'] > 0) &
                       (out['n_eff'] >= 30))
    out = out.sort_values('MI_net', ascending=False)

    if verbose:
        print(f"\n{'='*84}")
        print(f"INFORMATION GAIN | stride={stride} | horizon={horizon} | "
              f"เก็บ {int(out.get('KEEP', pd.Series(dtype=bool)).sum())}/{len(out)}")
        print('='*84)
        cols = [c for c in ['signal','n','n_eff','fire_rate','MI','MI_null',
                            'MI_net','CMI_given_regime','win','edge_R',
                            'q_MI','q_edge','KEEP'] if c in out.columns]
        print(out[cols].to_string(index=False,
              float_format=lambda v: f'{v:,.4f}'))
    return out, panel, d


# ==================================================================
# 5) REDUNDANCY — 14 สัญญาณอาจเป็นตัวเดียวกันในคราบต่างกัน
# ==================================================================
def redundancy_matrix(panel, names, warmup=150):
    names = list(names)
    M = pd.DataFrame(0.0, index=names, columns=names)
    S = {k: panel[f'{k}_sig'].to_numpy()[warmup:].astype(int) for k in names}
    for i, a in enumerate(names):
        for b in names[i:]:
            v = mi_miller_madow(S[a], S[b])
            M.loc[a, b] = M.loc[b, a] = max(v, 0.0)
    return M

def mrmr_select(study, redun, top_k=5):
    """เลือกสัญญาณที่ relevance สูง redundancy ต่ำ"""
    cand = study[study.get('KEEP', False) == True]['signal'].tolist() \
        if 'KEEP' in study else study['signal'].tolist()
    rel = study.set_index('signal')['MI_net'].to_dict()
    picked = []
    while cand and len(picked) < top_k:
        best, best_score = None, -np.inf
        for c in cand:
            red = np.mean([redun.loc[c, p] for p in picked]) if picked else 0.0
            sc = rel.get(c, 0.0) - red
            if sc > best_score:
                best, best_score = c, sc
        picked.append(best); cand.remove(best)
    return picked


# ==================================================================
# 6) WALK-FORWARD
# ==================================================================
def walk_forward_infogain(df, engine, n_splits=3, **kw):
    fold = len(df) // n_splits
    frames = []
    for k in range(n_splits):
        seg = df.iloc[k * fold:(k + 1) * fold]
        if len(seg) < 800:
            continue
        r, _, _ = run_infogain_study(seg, engine, verbose=False, **kw)
        r['fold'] = k
        frames.append(r)
    if not frames:
        return pd.DataFrame()
    wf = pd.concat(frames, ignore_index=True)
    agg = wf.groupby('signal').agg(
        folds=('fold', 'count'),
        MI_net=('MI_net', 'mean'),
        edge=('edge_R', 'mean'),
        consistency=('edge_R', lambda s: float((s > 0).mean())),
        keep_rate=('KEEP', 'mean') if 'KEEP' in wf else ('fold', 'size'),
    ).reset_index()
    agg['ROBUST'] = (agg['MI_net'] > 0) & (agg['edge'] > 0) & \
                    (agg['consistency'] >= 0.66)
    return agg.sort_values(['ROBUST', 'MI_net'], ascending=[False, False])


# ==================================================================
# 7) END-TO-END: gate ช่วยจริงไหม
# ==================================================================
def ablation_gate(d, panel, base_direction, cfg_on, cfg_off, min_mult=1.0):
    from quantum_gate import gate_series
    Rl = d['R_long'].to_numpy(); Rs = d['R_short'].to_numpy()
    base_R = np.where(base_direction > 0, Rl, np.where(base_direction < 0, Rs, np.nan))
    take = np.isfinite(base_R) & (base_direction != 0)

    m_on = gate_series(panel, base_direction, cfg_on).to_numpy()
    gated = take & (m_on >= min_mult)

    def stat(mask, w=None):
        r = base_R[mask]
        if len(r) == 0:
            return dict(n=0)
        ww = np.ones(len(r)) if w is None else w[mask]
        return dict(n=len(r), avg_R=float(np.average(r, weights=ww)),
                    total_R=float((r * ww).sum()),
                    win=float((r > 0).mean()))
    return pd.DataFrame([
        {'variant': 'baseline',    **stat(take)},
        {'variant': 'gate_filter', **stat(gated)},
        {'variant': 'gate_size',   **stat(take, m_on)},
    ])