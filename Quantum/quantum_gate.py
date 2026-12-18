"""
quantum_gate.py
หลักการ: quantum ไม่แก้ค่า indicator (ซึ่ง Lemma 1 พิสูจน์แล้วว่าถูกกลืน)
         แต่ไปแตะ 'การตัดสินใจ' -> multiplier / veto / threshold shift
สัญญา:
  - enabled=False  -> multiplier == 1.0 เป๊ะ (identity by construction)
  - ทุกค่าที่ bar t คำนวณจาก df[:t+1] เท่านั้น
"""
from __future__ import annotations
import warnings
import numpy as np
import pandas as pd
from dataclasses import dataclass, field

SIGNAL_NAMES = [
    'qpe', 'coherence_length', 'qbm_regime', 'superposition', 'tunneling',
    'quantum_walk', 'harmonic_oscillator', 'entanglement', 'decoherence',
    'quantum_phase', 'quantum_measurement', 'quantum_fluctuation',
    'quantum_annealing', 'grover_search',
]
_METHOD = {n: f'{n}_signal' for n in SIGNAL_NAMES}


# ==================================================================
# 1) CAUSAL EXTRACTION — หัวใจของทั้งระบบ
# ==================================================================
def extract_signals_causal(df, engine, names=None, warmup=100, stride=5,
                           on_error='warn'):
    """
    คืน DataFrame คอลัมน์ <name>_sig / <name>_conf  ที่ bar t
    ใช้ข้อมูล df[:t+1] เท่านั้น

    ต้นทุน : ~ (len(df)-warmup)/stride  engine calls ต่อสัญญาณ
    ข้อควรรู้: stride>1 => forward-fill => autocorrelation สูง
               ต้องใช้ circular-shift null ตอนทดสอบนัยสำคัญ (ดู PART B)
    """
    names = list(names or SIGNAL_NAMES)
    n = len(df)
    sig = {k: np.zeros(n) for k in names}
    cnf = {k: np.zeros(n) for k in names}
    err = {k: 0 for k in names}

    cur = {k: (0.0, 0.0) for k in names}
    for t in range(warmup, n):
        recompute = ((t - warmup) % stride == 0)
        if recompute:
            sub = df.iloc[:t + 1]
            for k in names:
                fn = getattr(engine, _METHOD[k], None)
                if fn is None:
                    err[k] += 1
                    cur[k] = (0.0, 0.0)
                    continue
                try:
                    s, c = fn(sub)
                    cur[k] = (float(s), float(c))
                except Exception as e:
                    err[k] += 1
                    cur[k] = (0.0, 0.0)
                    if on_error == 'raise':
                        raise
                    if on_error == 'warn' and err[k] == 1:
                        warnings.warn(f"[{k}] พังครั้งแรกที่ bar {t}: "
                                      f"{type(e).__name__}: {e}")
        for k in names:
            sig[k][t], cnf[k][t] = cur[k]

    out = pd.DataFrame(index=df.index)
    for k in names:
        out[f'{k}_sig'] = sig[k]
        out[f'{k}_conf'] = cnf[k]
    out.attrs['errors'] = err
    out.attrs['stride'] = stride
    out.attrs['warmup'] = warmup

    dead = [k for k, v in err.items() if v > 0]
    if dead:
        warnings.warn(f"สัญญาณที่เรียกไม่สำเร็จ (คืน 0 ตลอด): {dead}")
    return out


# ==================================================================
# 2) GATE
# ==================================================================
@dataclass
class GateConfig:
    enabled: bool = True
    weights: dict = field(default_factory=dict)   # name -> weight
    lo: float = 0.4                                # clamp multiplier
    hi: float = 1.8
    veto_below: float = 0.0                        # 0 = ไม่ veto
    require_conf: float = 0.0                      # conf ต่ำกว่านี้ถือว่าไม่มีสัญญาณ


@dataclass
class GateResult:
    multiplier: float
    veto: bool
    agree: float
    contributions: dict


def gate_at(panel_row, direction, cfg: GateConfig) -> GateResult:
    """
    direction: +1 = ตั้งใจ BUY, -1 = SELL
    คืน multiplier สำหรับ confidence/size — ไม่แตะค่า indicator
    """
    if not cfg.enabled or direction == 0:
        return GateResult(1.0, False, 0.0, {})

    num = den = 0.0
    contrib = {}
    for name, w in cfg.weights.items():
        s = float(panel_row.get(f'{name}_sig', 0.0))
        c = float(panel_row.get(f'{name}_conf', 0.0))
        if c < cfg.require_conf or s == 0.0:
            continue
        a = (1.0 if s * direction > 0 else -1.0) * c    # +1 เห็นด้วย / -1 ค้าน
        num += w * a
        den += abs(w)
        contrib[name] = round(w * a, 4)

    agree = 0.0 if den == 0 else num / den              # [-1, 1]
    mult = float(np.clip(1.0 + 0.5 * agree, cfg.lo, cfg.hi))
    veto = bool(cfg.veto_below > 0 and mult < cfg.veto_below)
    return GateResult(mult, veto, agree, contrib)


def gate_series(panel, direction_series, cfg: GateConfig):
    if not cfg.enabled:
        return pd.Series(1.0, index=panel.index)
    vals = np.ones(len(panel))
    d = np.asarray(direction_series)
    for i in range(len(panel)):
        vals[i] = gate_at(panel.iloc[i], int(np.sign(d[i])), cfg).multiplier
    return pd.Series(vals, index=panel.index)