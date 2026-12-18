"""
signal_info_harness.py — Harness วัด information gain ของสัญญาณ (causal + autocorr-safe)
=========================================================================================
วัตถุประสงค์ (จากแผน PART B):
  วัดว่าสัญญาณ (เช่น Layer-1 indicator / Layer-2 gated) "มีข้อมูลเกี่ยวกับ
  return อนาคต" จริงหรือไม่ — อย่างถูกต้องทางสถิติ:

  1) CAUSAL EXTRACTION : ค่าสัญญาณที่ bar t ต้องคำนวณจากข้อมูลถึง t เท่านั้น
     (expanding-window replay) — ไม่งั้น MI จะสูงปลอม ๆ เพราะสัญญาณรู้อนาคต
  2) CIRCULAR-SHIFT NULL: สัญญาณต่อเนื่องจาก expanding+stride มี autocorrelation
     สูง — permutation แบบ iid จะได้ p-value เล็กปลอม จึงใช้ null ที่รักษา
     โครงสร้าง autocorr ด้วย circular shift ของสัญญาณ (บวก random phase)
  3) CMI ต่อ regime     : MI รวมอาจมาจาก "เทรนด์ในคราบใหม่" -> วัดซ้ำเฉพาะใน
     regime เดียวกัน (high-vol vs low-vol) เพื่อแยกข้อมูลจริง
  4) EDGE               : ทิศทางทำเงิน (ถูกทิศ/ผิดทิศ) — MI บวกแต่ edge ลบ =
     มีข้อมูลแต่ทิศผิด
  5) CALIBRATION        : selftest ฝังสัญญาณที่รู้ค่า MI จริงลงในข้อมูลปลอม
     แล้วเช็คว่า harness วัดได้ตรง (กัน harness วัดเพี้ยนเอง)

เกณฑ์ตัดสิน (PART B):
  n_eff < 30            -> ลด stride/เพิ่มข้อมูล ก่อนสรุป
  MI_net <= 0           -> ทิ้ง (ไม่ต่างจาก null)
  MI_net > 0, CMI ~ 0   -> ทิ้ง (เทรนด์ในคราบใหม่)
  q_MI < .05, edge <= 0 -> กลับทิศ แล้วทดสอบซ้ำบนข้อมูลใหม่
  consistency < .66     -> ทิ้ง (ไม่เสถียรข้าม fold)
  redun[a,b] สูง        -> เก็บตัว MI_net สูงกว่า

สเกล MI: 3x2 table ที่มีทางปฏิบัติ = 0.005-0.02 nats; >0.1 = สงสัย look-ahead

รัน:
  python signal_info_harness.py            # demo บน synthetic
  python signal_info_harness.py --selftest # calibration test ของ harness เอง
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field, asdict
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

# -------------------------------------------------------------------
# ส่วน 1: entropy / MI utilities (discrete 3x2)
# -------------------------------------------------------------------
def _entropy(p: np.ndarray) -> float:
    p = p[p > 0]
    return float(-(p * np.log(p)).sum())


def mutual_info_2x3(table: np.ndarray) -> float:
    """MI (nats) ของตาราง contingency 2 แถว x 3 คอลัมน์ (หรือกลับกัน).

    table[i, j] = จำนวน (signal_state=i, future_move_bucket=j)
    """
    t = np.asarray(table, dtype=float)
    t = t / t.sum()
    p_x = t.sum(axis=1, keepdims=True)
    p_y = t.sum(axis=0, keepdims=True)
    indep = p_x * p_y
    nz = t > 0
    return float((t[nz] * np.log(t[nz] / indep[nz])).sum())


def bucket_returns(fwd_ret: np.ndarray, n_buckets: int = 2) -> np.ndarray:
    """แบ่ง return อนาคตเป็น up/down (2 buckets) ตาม median ของตัวอย่าง"""
    med = np.nanmedian(fwd_ret)
    return np.where(fwd_ret > med, 1, 0)


def effective_n(sig_disc: np.ndarray, max_lag: int = 100) -> int:
    """n_eff โดยประมาณ: n / (1 + 2*sum(rho_k)) ของสัญญาณ discrete.

    autocorrelation สูง -> จำนวน "ตัวอย่างอิสระ" จริงน้อยกว่า n มาก
    """
    x = sig_disc.astype(float)
    n = len(x)
    x = x - x.mean()
    denom = float(np.dot(x, x))
    if denom <= 0 or n < 10:
        return 0
    rho_sum = 0.0
    for k in range(1, min(max_lag, n // 2)):
        r = float(np.dot(x[:-k], x[k:])) / denom
        if abs(r) < 0.02:
            break
        rho_sum += r
    n_eff = int(max(1, round(n / (1 + 2 * rho_sum))))
    return n_eff


# -------------------------------------------------------------------
# ส่วน 2: causal extraction (expanding window + stride)
# -------------------------------------------------------------------
@dataclass
class ExtractionCfg:
    stride: int = 5           # ห่างกัน 5 bars ต่อการ sample หนึ่งจุด
    warmup: int = 60          # ตัดช่วง indicator ยังไม่พร้อม
    horizon: int = 5          # วัด return อนาคต 5 bars
    min_history: int = 60     # ประวัติน้อยสุดที่ยอมคำนวณสัญญาณ


def causal_extract(sig_fn: Callable[[pd.DataFrame], pd.Series],
                   df: pd.DataFrame,
                   cfg: ExtractionCfg = ExtractionCfg()) -> pd.Series:
    """คำนวณสัญญาณแบบ causal: ณ bar t ใช้ df.iloc[:t+1] เท่านั้น.

    คืน series ของ "สัญญาณ ณ จุดที่ sample" (เว้นตาม stride)
    """
    n = len(df)
    idxs = list(range(max(cfg.warmup, cfg.min_history), n - cfg.horizon, cfg.stride))
    out = pd.Series(index=[df.index[t] for t in idxs], dtype=float)
    for pos, t in enumerate(idxs):
        try:
            out.iloc[pos] = float(sig_fn(df.iloc[:t + 1]))
        except Exception:
            out.iloc[pos] = np.nan
    return out


# -------------------------------------------------------------------
# ส่วน 3: MI พร้อม null ที่รักษา autocorrelation
# -------------------------------------------------------------------
@dataclass
class MIResult:
    mi_raw: float          # MI ของ table จริง
    mi_null_mean: float    # เฉลี่ย MI ของ null (circular shift)
    mi_null_p95: float     # p95 ของ null
    mi_net: float          # mi_raw - mi_null_mean
    p_value: float         # สัดส่วน null >= raw (one-sided)
    n: int                 # จำนวน sample
    n_eff: int             # จำนวน sample อิสระโดยประมาณ
    edge: float            # ทิศทางทำเงิน (เฉลี่ย fwd_ret เมื่อ sig=up ลบ sig=down)
    edge_by_fold: List[float] = field(default_factory=list)
    cmi_by_regime: Dict[str, float] = field(default_factory=dict)
    verdict: str = ''
    notes: List[str] = field(default_factory=list)


def signal_mi_table(sig_disc: np.ndarray, y_disc: np.ndarray) -> np.ndarray:
    states = sorted(set(sig_disc.tolist()) | {0})
    states = [-1, 0, 1] if set(states) >= {-1, 0, 1} else states
    s_idx = {s: i for i, s in enumerate(states)}
    t = np.zeros((len(states), 2))
    for s, y in zip(sig_disc, y_disc):
        t[s_idx[s], int(y)] += 1
    # ตัดแถวว่าง
    t = t[t.sum(axis=1) > 0]
    return t


def measure_information(sig_disc: np.ndarray, fwd_ret: np.ndarray,
                        n_perm: int = 200, seed: int = 0,
                        horizon: int = 5) -> MIResult:
    """MI + circular-shift null + edge + regime CMI.

    sig_disc: สัญญาณ discrete (-1/0/+1) ณ จุด sample (causal แล้ว)
    fwd_ret : forward return horizon bars จากจุด sample เดียวกัน
    """
    rng = np.random.default_rng(seed)
    n = len(sig_disc)
    n_eff = effective_n(sig_disc)
    med = np.nanmedian(fwd_ret)
    y = (fwd_ret > med).astype(int)

    table = signal_mi_table(sig_disc, y)
    mi_raw = mutual_info_2x3(table)

    # null: circular shift สัญญาณ (รักษา autocorr ของสัญญาณ + marginal ของ y)
    null_mis = []
    for _ in range(n_perm):
        sh = rng.integers(1, n)
        s_shift = np.roll(sig_disc, sh)
        # ทิ้งตำแหน่งที่ shift พา "สัญญาณอนาคต" มาชน horizon
        valid = np.ones(n, dtype=bool)
        valid[:horizon] = False
        t_null = signal_mi_table(s_shift[valid], y[valid])
        null_mis.append(mutual_info_2x3(t_null))
    null_arr = np.array(null_mis)
    mi_null_mean = float(null_arr.mean())
    p_value = float((null_arr >= mi_raw).mean())

    # edge: ทิศทางทำเงิน เฉลี่ย fwd_ret เมื่อสัญญาณบอกขึ้น ลบ ตอนบอกลง
    up_mask = sig_disc == 1
    dn_mask = sig_disc == -1
    edge = float(np.nanmean(fwd_ret[up_mask]) - np.nanmean(fwd_ret[dn_mask])) \
        if (up_mask.any() and dn_mask.any()) else 0.0

    res = MIResult(mi_raw=mi_raw, mi_null_mean=mi_null_mean,
                   mi_null_p95=float(np.quantile(null_arr, 0.95)),
                   mi_net=mi_raw - mi_null_mean, p_value=p_value,
                   n=n, n_eff=n_eff, edge=edge)

    # regime CMI: แบ่ง high/low vol จาก rolling std ของ fwd_ret (past vol proxy)
    # ใช้ absolute fwd_ret เป็น proxy แบบง่าย (เกณฑ์เดิมของแผน: MI ใน regime เดียว)
    med_vol = np.nanmedian(np.abs(fwd_ret))
    for name, mask in (('low_vol', np.abs(fwd_ret) <= med_vol),
                       ('high_vol', np.abs(fwd_ret) > med_vol)):
        if mask.sum() >= 30 and len(set(sig_disc[mask])) >= 2:
            t_r = signal_mi_table(sig_disc[mask], y[mask])
            res.cmi_by_regime[name] = mutual_info_2x3(t_r)
        else:
            res.cmi_by_regime[name] = float('nan')
    cmi_vals = [v for v in res.cmi_by_regime.values() if np.isfinite(v)]
    res.verdict, res.notes = decide(res, cmi_max=max(cmi_vals) if cmi_vals else 0.0)
    return res


def decide(res: MIResult, cmi_max: float) -> Tuple[str, List[str]]:
    """เกณฑ์ตัดสินใจตามตาราง PART B"""
    notes: List[str] = []
    # เพดาน MI: 3x2 table ที่ดีจริง ~0.005-0.02 nats — เกิน 0.1 = สงสัย look-ahead
    if res.mi_raw > 0.1:
        notes.append(f"MI_raw={res.mi_raw:.3f} > 0.1: สงสัย look-ahead ทันที "
                     "(ตลาดไม่ใจดีขนาดนั้น)")
        return 'SUSPECT_LOOKAHEAD', notes
    if res.n_eff < 30:
        notes.append(f"n_eff={res.n_eff} < 30: ลด stride หรือเพิ่มข้อมูลก่อนสรุป")
    if res.mi_net <= 0:
        return 'DROP_NO_INFO', notes
    if cmi_max <= 0.0005:
        notes.append("CMI~0: สัญญาณ = เทรนด์ในคราบใหม่ ทิ้ง (EMA ตรงถูกกว่า)")
        return 'DROP_TREND_ONLY', notes
    if res.p_value < 0.05 and res.edge <= 0:
        notes.append("MI>0 แต่ edge<=0: มีข้อมูลแต่ทิศผิด — กลับทิศแล้วทดสอบซ้ำ")
        return 'TRY_INVERT', notes
    if res.p_value >= 0.05:
        notes.append(f"p={res.p_value:.3f} ไม่แตกต่าง null ที่รักษา autocorr")
        return 'DROP_NOT_SIGNIFICANT', notes
    if res.n_eff < 30:
        return 'INCONCLUSIVE_LOW_NEFF', notes
    return 'KEEP', notes


# -------------------------------------------------------------------
# ส่วน 4: redundancy (สัญญาณคู่ไหนซ้ำกัน)
# -------------------------------------------------------------------
def redundancy(sig_a: np.ndarray, sig_b: np.ndarray) -> float:
    """MI(signal_a, signal_b) — สูง = สองตัวบอกอย่างเดียวกัน"""
    t = np.zeros((3, 3))
    for a, b in zip(sig_a, sig_b):
        t[int(a) + 1, int(b) + 1] += 1
    return mutual_info_2x3(t)


# -------------------------------------------------------------------
# ส่วน 5: consistency ข้าม fold (walk-forward 4 folds)
# -------------------------------------------------------------------
def consistency_across_folds(sig_fn: Callable[[pd.DataFrame], pd.Series],
                             df: pd.DataFrame,
                             cfg: ExtractionCfg = ExtractionCfg(),
                             n_folds: int = 4) -> Tuple[float, List[float]]:
    """แบ่งข้อมูลเป็น folds (ตามเวลา) เก็บ sign(MI_net*edge) ต่อ fold.

    consistency = สัดส่วน fold ที่ทิศสอดคล้องกับเสียงข้างมาก
    """
    n = len(df)
    fold_len = n // n_folds
    edges = []
    for f in range(n_folds):
        seg = df.iloc[f * fold_len:(f + 1) * fold_len]
        if len(seg) < cfg.warmup + cfg.horizon + 40:
            continue
        sig = causal_extract(sig_fn, seg, cfg)
        fr = forward_returns(seg, cfg.horizon).reindex(sig.index)
        m = (~sig.isna() & ~fr.isna()).values
        if m.sum() < 20:
            continue
        sd = discretize_signal(sig[m].values)
        r = measure_information(sd, fr[m].values, n_perm=100)
        edges.append(r.edge)
    if len(edges) < 3:
        return float('nan'), edges
    maj = np.sign(np.median(edges))
    agree = sum(1 for e in edges if np.sign(e) == maj) / len(edges)
    return agree, edges


def forward_returns(df: pd.DataFrame, horizon: int) -> pd.Series:
    """future return = close(t+h)/close(t) - 1 (ห้ามใช้ในการสร้างสัญญาณ!)"""
    return df['close'].shift(-horizon) / df['close'] - 1.0


def discretize_signal(vals: np.ndarray, thr: float = 0.0) -> np.ndarray:
    """ตัดสัญญาณเป็น -1/0/+1 — ถ้าเป็น -1/0/+1 อยู่แล้วก็ปล่อยผ่าน"""
    u = set(np.unique(vals[~np.isnan(vals)]).tolist())
    if u <= {-1, 0, 1}:
        return vals.astype(int)
    return np.where(vals > thr, 1, np.where(vals < -thr, -1, 0))


# -------------------------------------------------------------------
# ส่วน 6: pipeline หลัก ต่อสัญญาณ
# -------------------------------------------------------------------
@dataclass
class SignalReport:
    name: str
    mi: MIResult
    consistency: float
    edges_by_fold: List[float]
    verdict: str

    def summary(self) -> str:
        r = self.mi
        lines = [
            f"== {self.name} ==",
            f"  MI_raw={r.mi_raw:.4f}  null_mean={r.mi_null_mean:.4f}  "
            f"MI_net={r.mi_net:+.4f}  p={r.p_value:.3f}",
            f"  n={r.n}  n_eff={r.n_eff}  edge={r.edge:+.5f}",
        ]
        for k, v in r.cmi_by_regime.items():
            lines.append(f"  CMI[{k}]={v:.4f}" if np.isfinite(v)
                         else f"  CMI[{k}]=n/a")
        lines.append(f"  consistency={self.consistency:.2f} "
                     f"(fold edges: {['%.5f' % e for e in self.edges_by_fold]})")
        lines.append(f"  VERDICT: {self.verdict}")
        for nt in r.notes:
            lines.append(f"    - {nt}")
        return '\n'.join(lines)


def evaluate_signal(sig_fn: Callable[[pd.DataFrame], pd.Series],
                    df: pd.DataFrame,
                    cfg: ExtractionCfg = ExtractionCfg(),
                    n_perm: int = 200, seed: int = 0) -> SignalReport:
    """วัดสัญญาณหนึ่งตัว: causal extract -> MI/null/edge/CMI -> consistency"""
    sig = causal_extract(sig_fn, df, cfg)
    fr = forward_returns(df, cfg.horizon).reindex(sig.index)
    m = (~sig.isna() & ~fr.isna()).values
    if m.sum() < 30:
        rep = SignalReport(name='?', mi=MIResult(0, 0, 0, 0, 1, m.sum(), 0, 0),
                           consistency=float('nan'), edges_by_fold=[],
                           verdict='INCONCLUSIVE_TOO_FEW_SAMPLES')
        rep.name = getattr(sig_fn, '__name__', '?')
        return rep
    sig_d = discretize_signal(sig[m].values)
    r = measure_information(sig_d, fr[m].values, n_perm=n_perm, seed=seed,
                            horizon=cfg.horizon)
    cons, edges = consistency_across_folds(sig_fn, df, cfg)
    name = getattr(sig_fn, '__name__', '?')
    v = r.verdict
    if v == 'KEEP' and (np.isnan(cons) or cons < 0.66):
        v = 'DROP_UNSTABLE'
    return SignalReport(name=name, mi=r, consistency=cons,
                        edges_by_fold=edges, verdict=v)


# -------------------------------------------------------------------
# ส่วน 7: CALIBRATION selftest — กัน harness วัดเพี้ยนเอง
# -------------------------------------------------------------------
def _synthetic_with_signal(n: int = 4000, seed: int = 1,
                           mi_strength: float = 0.001) -> pd.DataFrame:
    """สร้างข้อมูลปลอมที่ 'รู้คำตอบ': close(t+1) ถูกดันด้วย state(t).

    state เป็น Markov (-1/0/+1) ที่เห็นได้จาก sig proxy -> MI จริง ~ ที่ตั้ง
    harness ต้องวัดเจอ (KEEP) และบนข้อมูล random ต้องไม่เจอ (DROP)
    mi_strength=0.001 -> MI วัดได้ ~0.02 nats (ย่าน practical)
    """
    rng = np.random.default_rng(seed)
    state = np.zeros(n, dtype=int)
    for t in range(1, n):
        # Markov: มีโอกาสคง state + กลับเป็นระยะ
        if rng.random() < 0.90:
            state[t] = state[t - 1]
        else:
            state[t] = rng.choice([-1, 0, 1])
    # noise ที่ทำให้ MI ไม่เต็มร้อย
    obs = state + rng.normal(0, 1.0, n)          # สัญญาณที่สังเกตได้ (noisy)
    drift = mi_strength * state                   # ดันราคาด้วย state จริง
    noise = rng.normal(0, 0.004, n)
    ret = noise + drift
    close = 100 * np.exp(np.cumsum(ret))
    df = pd.DataFrame({
        'open': close * (1 + rng.normal(0, 1e-4, n)),
        'high': close * (1 + np.abs(rng.normal(0, 5e-4, n))),
        'low': close * (1 - np.abs(rng.normal(0, 5e-4, n))),
        'close': close,
        'volume': rng.integers(1000, 2000, n).astype(float),
        '_true_state': state.astype(float),
    }, index=pd.date_range('2026-01-01', periods=n, freq='5min'))
    return df


def selftest(verbose: bool = True) -> bool:
    """3 เคส: (A) สัญญาณจริงต้องเจอ (B) random ต้องไม่เจอ (C) ตัวชี้วัด n_eff ต้องสมเหตุผล"""
    ok_all = True

    # (A) ข้อมูลที่มี signal ฝังจริง -> ต้องเจอ
    #    sig_fn ได้รับ subset ของ df ถึง t เท่านั้น — อ่าน state จาก subset
    #    (ถ้าอ่าน global series จะกลายเป็น look-ahead เอง เช่นเคส C)
    df_sig = _synthetic_with_signal(seed=1)
    rng_a = np.random.default_rng(77)

    def sig_known(d: pd.DataFrame) -> float:
        # สัญญาณที่สังเกตได้ = state จริงใน subset + noise
        noisy = d['_true_state'].iloc[-1] + rng_a.normal(0, 0.6)
        return 1.0 if noisy > 0.4 else (-1.0 if noisy < -0.4 else 0.0)

    rep = evaluate_signal(sig_known, df_sig, ExtractionCfg(stride=2, warmup=80))
    if verbose:
        print(rep.summary())
    ok_all &= rep.mi.n >= 200
    ok_all &= rep.verdict in ('KEEP', 'TRY_INVERT', 'DROP_UNSTABLE')
    # MI ต้องไม่แตกเป็นเท่าของเพดาน 0.1 (harness ไม่หลอกว่าเจอ MI มหาศาล)
    ok_all &= rep.mi.mi_raw < 0.1

    # (B) ข้อมูล random ล้วน -> ต้อง DROP
    rng = np.random.default_rng(9)
    n = 3000
    ret = rng.normal(0, 0.004, n)
    close = 100 * np.exp(np.cumsum(ret))
    df_r = pd.DataFrame({
        'open': close, 'high': close * 1.0005, 'low': close * 0.9995,
        'close': close, 'volume': rng.integers(1000, 2000, n).astype(float),
    }, index=pd.date_range('2026-01-01', periods=n, freq='5min'))
    rnd = pd.Series(rng.choice([-1, 0, 1], n), index=df_r.index)

    def sig_rand(d: pd.DataFrame) -> float:
        return float(rnd.iloc[len(d) - 1])

    rep_r = evaluate_signal(sig_rand, df_r, ExtractionCfg(stride=2, warmup=80))
    if verbose:
        print(rep_r.summary())
    ok_all &= rep_r.verdict.startswith('DROP') or rep_r.mi.mi_net <= 0

    # (C) look-ahead detector: สัญญาณที่รู้อนาคตต้องโดน SUSPECT_LOOKAHEAD
    #    รูปแบบ look-ahead จริง: sig_fn ปิดทับ df ด้วย closure ที่อ่าน full data
    #    (เช่น normalize ด้วย full-sample mean หรืออ่าน shift(-h) จาก df เต็ม)
    full_close = df_r['close'].copy()
    full_fwd = full_close.shift(-5) / full_close - 1.0   # อนาคตของทั้ง dataset

    def sig_cheat(d: pd.DataFrame) -> float:
        t = d.index[-1]
        v = full_fwd.loc[t]                 # อ่านอนาคต (โกงโดยตั้งใจ)
        return float(np.sign(v)) if np.isfinite(v) else 0.0

    rep_c = evaluate_signal(sig_cheat, df_r, ExtractionCfg(stride=2, warmup=80))
    if verbose:
        print(rep_c.summary())
    # harness ต้อง flag ว่า MI เกินเพดานปกติ -> นี่คือ look-ahead signature
    ok_all &= rep_c.mi.mi_raw > 0.1

    if verbose:
        print(f"\nSELFTEST: {'PASS' if ok_all else 'FAIL'}")
    return ok_all


# -------------------------------------------------------------------
# ส่วน 8: demo บนสัญญาณ Layer 1 ของเรา (ไม่ใช่คำแนะนำเทรด)
# -------------------------------------------------------------------
def demo():
    import mt5_core as core
    rng = np.random.default_rng(3)
    n = 3000
    # synthetic ที่มี trend regime สลับ (สมจริงกว่า random walk)
    regime = np.repeat(rng.choice([-1, 1], n // 50 + 1), 50)[:n]
    ret = 0.0008 * regime + rng.normal(0, 0.003, n)
    close = 100 * np.exp(np.cumsum(ret))
    df = pd.DataFrame({
        'open': close, 'high': close * 1.0006, 'low': close * 0.9994,
        'close': close, 'volume': rng.integers(800, 2200, n).astype(float),
    }, index=pd.date_range('2026-01-01', periods=n, freq='5min'))
    cfg = ExtractionCfg(stride=3, warmup=80, horizon=5)

    sigs = {
        'rsi_oversold': lambda d: -pd.Series(
            np.where(core.rsi(d, 14) < 30, 1,
                     np.where(core.rsi(d, 14) > 70, -1, 0)),
            index=d.index).iloc[-1],
        'macd_cross': lambda d: np.sign(
            core.macd(d)['MACD'].iloc[-1] - core.macd(d)['Signal'].iloc[-1]),
        'obv_ema20': lambda d: np.sign(
            core.obv(d).iloc[-1] - core.obv(d).ewm(span=20).mean().iloc[-1]),
        'adx_trend': lambda d: (1 if core.adx(d)['+DI'].iloc[-1] >
                                core.adx(d)['-DI'].iloc[-1] else -1)
                                * (core.adx(d)['ADX'].iloc[-1] > 25),
        'close_vs_ema50': lambda d: np.sign(
            d['close'].iloc[-1] - d['close'].ewm(span=50).mean().iloc[-1]),
    }
    reports = []
    for name, fn in sigs.items():
        rep = evaluate_signal(fn, df, cfg, n_perm=200, seed=42)
        rep.name = name
        reports.append(rep)
    for r in reports:
        print(r.summary())
        print()
    # redundancy
    names = list(sigs)
    print('== redundancy (MI between signals, >0.9 = ซ้ำ) ==')
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a = causal_extract(sigs[names[i]], df, cfg)
            b = causal_extract(sigs[names[j]], df, cfg)
            common = a.index.intersection(b.index)
            ra = measure_information(discretize_signal(a[common].values),
                                     forward_returns(df, cfg.horizon)
                                     .reindex(common).values, n_perm=50)
            rb = measure_information(discretize_signal(b[common].values),
                                     forward_returns(df, cfg.horizon)
                                     .reindex(common).values, n_perm=50)
            red = redundancy(discretize_signal(a[common].values),
                             discretize_signal(b[common].values))
            if red > 0.9:
                keep = names[i] if ra.mi.mi_net >= rb.mi.mi_net else names[j]
                print(f"  {names[i]} x {names[j]}: redun={red:.2f} "
                      f"-> เก็บ '{keep}'")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args()
    if args.selftest:
        ok = selftest()
        raise SystemExit(0 if ok else 1)
    demo()
