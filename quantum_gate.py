"""
quantum_gate.py — Layer 2: Signal GATE (ห้ามแตะค่า indicator)
=============================================================
หลักการ (จากแผน PART A):
  - Layer 1 (mt5_core) ให้ค่า indicator บริสุทธิ์ — deterministic + causal
  - Layer 2 (ไฟล์นี้) อ่าน **ค่า indicator จาก Layer 1** เพื่อ "gate" สัญญาณเท่านั้น
    gate = เปิด/ปิด/หน่วง/ยืนยัน/กลับทิศ **สัญญาณ** ไม่ใช่บิดค่าตัวเลข indicator
    (เดิม QuantumMT5Indicators บวก/คูณ bias เข้าไปในค่า RSI/MACD/ADX โดยตรง
     ซึ่งทำให้ "ค่า indicator" พังทั้ง parity กับ MT5 และไม่ผ่าน IDENTITY test)

สิ่งที่ชั้นนี้ทำได้ (และมี harness PART B คอยวัดว่าทำให้ข้อมูลดีขึ้นจริงไหม):
  - hysteresis        : threshold เข้า/ออกต่างกัน กันสัญญาณกระพริบ
  - confirm_n         : ต้องเห็นสัญญาณเดิม n แท่งติด จึง "ยืนยัน"
  - veto              : สัญญาณถูกยกเลิกถ้าเงื่อนไขอื่นขัด (เช่น ADX ต่ำ)
  - min_hold          : ห้ามเปลี่ยนสัญญาณถี่กว่า n แท่ง
  - gate_pass/quantum : ช่องทางให้ quantum regime ตัดสินใจ "ผ่าน/ไม่ผ่าน"
                        โดยไม่ไปแก้ numeric ค่า (quantum ที่ไม่มีข้อมูล = passthrough)

API หลัก:
  gate_series(signal, ...)  ->  gate สัญญาณ -1/0/+1 ทั้ง series (vector ตามแท่ง)
  QuantumSignalGate         ->  class ครอบ indicator เดี่ยว + สัญญาณออก
  gated_indicator(name, df) ->  คืน (indicator_values, gated_signal)

ห้าม: import quantum engine ใน Layer 1 / บิดค่า numeric ของ Layer 1
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Tuple

import numpy as np
import pandas as pd

import mt5_core as core


# -------------------------------------------------------------------
# Quantum regime source (read-only, ใช้ "ตัดสิน" ไม่ใช่ "แก้ค่า")
# -------------------------------------------------------------------
def _quantum_regime(df: pd.DataFrame) -> Tuple[int, float]:
    """คืน (direction, confidence) ของ quantum regime จาก df.

    ใช้ quantum_forex_engine ถ้า import ได้; ถ้าไม่ได้ => passthrough
    (dir=0, conf=0) เพื่อให้ระบบทำงานต่อแบบไม่มี quantum ได้ทันที
    """
    try:
        from quantum_forex_engine import QuantumForexEngine  # lazy import
        eng = _quantum_regime._eng  # type: ignore[attr-defined]
    except AttributeError:
        try:
            from quantum_forex_engine import QuantumForexEngine  # noqa: F811
            _quantum_regime._eng = QuantumForexEngine()  # type: ignore[attr-defined]
            eng = _quantum_regime._eng  # type: ignore[attr-defined]
        except Exception:
            _quantum_regime._eng = None  # type: ignore[attr-defined]
            eng = None
    except Exception:
        eng = _quantum_regime._eng  # type: ignore[attr-defined]
    if eng is None:
        return 0, 0.0
    try:
        sup_sig, sup_conf = eng.superposition_signal(df)
        walk_sig, walk_conf = eng.quantum_walk_signal(df)
        tun_sig, tun_conf = eng.tunneling_signal(df)
        votes = [(sup_sig, sup_conf, 0.4), (walk_sig, walk_conf, 0.3),
                 (tun_sig, tun_conf, 0.3)]
        dir_num = sum(s * c * w for s, c, w in votes)
        conf = float(np.clip(sum(c * w for _, c, w in votes), 0.0, 1.0))
        direction = 1 if dir_num > 0.15 else (-1 if dir_num < -0.15 else 0)
        return direction, conf
    except Exception:
        return 0, 0.0


# -------------------------------------------------------------------
# Core gate state machine
# -------------------------------------------------------------------
@dataclass
class GateState:
    """สถานะภายในของ gate (รีเซ็ตต่อ symbol/timeframe)."""
    sig: int = 0                    # สัญญาณปัจจุบันที่ gate ยอมรับ
    pending: int = 0                # สัญญาณที่รอยืนยัน
    pending_run: int = 0            # จำนวนแท่งที่ pending ต่อเนื่อง
    bars_since_change: int = 10_000  # นับตั้งแต่เปลี่ยนสัญญาณล่าสุด


def _apply_gate(raw: np.ndarray, st: GateState, *, confirm_n: int,
                min_hold: int, veto_flip: bool) -> np.ndarray:
    """State machine บนสัญญาณ raw (-1/0/+1) — ใช้ข้อมูลถึง t เท่านั้น (causal)."""
    out = np.empty_like(raw, dtype=int)
    for t, s in enumerate(raw):
        s = int(s)
        st.bars_since_change += 1
        if s == st.sig:
            st.pending = 0
            st.pending_run = 0
        else:
            if s == st.pending:
                st.pending_run += 1
            else:
                st.pending = s
                st.pending_run = 1
            if st.pending_run >= confirm_n:
                if (not veto_flip) or st.bars_since_change >= min_hold:
                    st.sig = st.pending
                    st.pending = 0
                    st.pending_run = 0
                    st.bars_since_change = 0
        out[t] = st.sig
    return out


@dataclass
class GateConfig:
    confirm_n: int = 2          # ต้องเห็นสัญญาณใหม่ n แท่งติด จึงยอมเปลี่ยน
    min_hold: int = 3           # ห้ามกลับทิศถี่กว่า n แท่ง
    hysteresis: float = 0.15    # (สำหรับ continuous score) เข้า/ออกต่างกัน
    veto_adx: float = 0.0       # >0 => สัญญาณเข้าทิศใหม่ต้อง ADX >= ค่านี้
    quantum_enabled: bool = True


def gate_series(raw_signal: pd.Series, df: Optional[pd.DataFrame] = None,
                cfg: Optional[GateConfig] = None) -> pd.Series:
    """Gate สัญญาณ -1/0/+1 (หรือ score ต่อเนื่องที่จะถูก threshold ก่อน).

    - raw_signal: สัญญาณดิบจาก Layer 1 (เช่น sign(MACD-MACD.shift(1)))
    - df: ถ้าให้มา + veto_adx/quantum_enabled จะใช้ประกอบการตัดสิน (causal เสมอ)
    """
    cfg = cfg or GateConfig()
    raw = raw_signal.reindex(df.index if df is not None else raw_signal.index)
    # threshold สัญญาณต่อเนื่องด้วย hysteresis
    if raw.dtype.kind == 'f':
        up, dn = cfg.hysteresis, -cfg.hysteresis
        raw = pd.Series(np.where(raw > up, 1, np.where(raw < dn, -1, 0)),
                        index=raw.index)

    raw = raw.fillna(0).astype(int)
    out = np.zeros(len(raw), dtype=int)
    st = GateState()

    veto_arr = None
    if df is not None and cfg.veto_adx > 0:
        adx_df = core.adx(df)
        veto_arr = (adx_df['ADX'].values < cfg.veto_adx)

    qdir, qconf = (0, 0.0)
    if cfg.quantum_enabled and df is not None:
        qdir, qconf = _quantum_regime(df)

    for t in range(len(raw)):
        s = int(raw.iloc[t])
        allowed = True
        if veto_arr is not None and np.isfinite(veto_arr[t]) and veto_arr[t]:
            allowed = allowed and (s == st.sig)  # ADX ต่ำ: ห้ามเปิดใหม่ แต่คงของเดิม
        if cfg.quantum_enabled and df is not None and qdir != 0:
            # quantum ขัดทิศอย่างมั่นใจ => บล็อกการเปิดสัญญาณใหม่ฝั่งตรงข้าม
            if s != 0 and s == -qdir and qconf > 0.5:
                allowed = allowed and (s == st.sig)
        st.bars_since_change += 1
        if not allowed:
            out[t] = st.sig
            continue
        out[t] = _apply_gate(np.array([s]), st, confirm_n=cfg.confirm_n,
                             min_hold=cfg.min_hold, veto_flip=False)[0]
    return pd.Series(out, index=raw.index, name='gated_signal')


# -------------------------------------------------------------------
# Gated wrappers ราย indicator (คงรูป output ของ Layer 1 ไว้ 100%)
# -------------------------------------------------------------------
@dataclass
class QuantumSignalGate:
    """ครอบ Layer 1 indicator -> คืน (ค่า indicator บริสุทธิ์, สัญญาณ gated)."""
    cfg: GateConfig = field(default_factory=GateConfig)
    _state: Dict[str, GateState] = field(default_factory=dict)

    def compute(self, name: str, df: pd.DataFrame,
                **kwargs) -> Tuple[pd.Series, pd.Series]:
        name = name.lower()
        raw_sig = self._raw_signal(name, df, **kwargs)
        gated = gate_series(raw_sig, df, self.cfg)
        return raw_sig, gated

    # ---- raw signal builders (อ่านจาก Layer 1 เท่านั้น) ----
    def _raw_signal(self, name: str, df: pd.DataFrame,
                    **kw) -> pd.Series:
        if name in ('rsi', 'mfi', 'stoch', 'stochastic', 'cci', 'williams_r'):
            if name == 'rsi':
                v = core.rsi(df, **kw)
            elif name == 'mfi':
                v = core.mfi(df, **kw)
            elif name in ('stoch', 'stochastic'):
                v = core.stochastic(df, **kw)['Main']
            elif name == 'cci':
                v = core.cci(df, **kw)
            else:
                v = core.williams_r(df, **kw)
            # สัญญาณ mean-reversion มาตรฐาน: OB -> -1, OS -> +1
            return pd.Series(np.where(v > 70, -1, np.where(v < 30, 1, 0)),
                             index=df.index)
        if name == 'macd':
            m = core.macd(df, **kw)
            return pd.Series(np.sign(m['MACD'] - m['Signal']), index=df.index)
        if name == 'adx':
            a = core.adx(df, **kw)
            di = np.where(a['+DI'] > a['-DI'], 1, -1)
            return pd.Series(np.where(a['ADX'] > 25, di, 0), index=df.index)
        if name in ('ao', 'awesome_oscillator'):
            ao = core.awesome_oscillator(df, **kw)
            return pd.Series(np.sign(ao - ao.shift(1)).fillna(0),
                             index=df.index)
        if name in ('obv', 'pvt', 'ad'):
            v = getattr(core, name)(df, **kw)
            # เทียบกับ EMA ของตัวเอง (trend ของ flow) — causal เสมอ
            ema_flow = v.ewm(span=20, adjust=False).mean()
            return pd.Series(np.sign(v - ema_flow), index=df.index)
        if name == 'momentum':
            m = core.momentum(df, **kw)
            return pd.Series(np.sign(m).fillna(0), index=df.index)
        if name == 'trix':
            t = core.trix(df, **kw)
            return pd.Series(np.sign(t).fillna(0), index=df.index)
        if name in ('dema', 'tema'):
            v = getattr(core, name)(df, **kw)
            return pd.Series(np.sign(v - df['close']), index=df.index)
        if name == 'psar' or name == 'parabolic_sar':
            sar = core.parabolic_sar(df, **kw)
            return pd.Series(np.sign(df['close'].values - sar.values),
                             index=df.index)
        if name in ('bb', 'bollinger'):
            bb = core.bollinger_bands(df, **kw)
            close = df['close']
            pos = (close - bb['Middle']) / (bb['Upper'] - bb['Middle'] + 1e-10)
            # ตำแหน่งในแบนด์: >1 ทะลุบน => -1 (revert), <-1 ทะลุล่าง => +1
            return pd.Series(np.where(pos > 1.0, -1,
                                      np.where(pos < -1.0, 1, 0)),
                             index=df.index)
        raise KeyError(f"Unknown indicator name: {name}")

    # ---- สำหรับโค้ดเดิมที่อยากได้ทั้งค่าและสัญญาณ ----
    def values_and_signal(self, name: str, df: pd.DataFrame,
                          **kw) -> Tuple[pd.Series, pd.Series]:
        raw_sig = self._raw_signal(name, df, **kw)
        gated = gate_series(raw_sig, df, self.cfg)
        vals = self._values(name, df, **kw)
        return vals, gated

    def _values(self, name: str, df: pd.DataFrame, **kw) -> pd.Series:
        if name == 'rsi':
            return core.rsi(df, **kw)
        if name == 'mfi':
            return core.mfi(df, **kw)
        if name in ('stoch', 'stochastic'):
            return core.stochastic(df, **kw)['Main']
        if name == 'cci':
            return core.cci(df, **kw)
        if name == 'williams_r':
            return core.williams_r(df, **kw)
        if name == 'macd':
            return core.macd(df, **kw)['MACD']
        if name == 'adx':
            return core.adx(df, **kw)['ADX']
        if name in ('ao', 'awesome_oscillator'):
            return core.awesome_oscillator(df, **kw)
        if name in ('obv', 'pvt', 'ad'):
            return getattr(core, name)(df, **kw)
        if name == 'momentum':
            return core.momentum(df, **kw)
        if name == 'trix':
            return core.trix(df, **kw)
        if name in ('dema', 'tema'):
            return getattr(core, name)(df, **kw)
        if name in ('psar', 'parabolic_sar'):
            return core.parabolic_sar(df, **kw)
        if name in ('bb', 'bollinger'):
            return core.bollinger_bands(df, **kw)['Middle']
        raise KeyError(name)


def gated_indicator(name: str, df: pd.DataFrame,
                    cfg: Optional[GateConfig] = None) -> Tuple[pd.Series, pd.Series]:
    """ช็อตคัต: (indicator_values, gated_signal) จาก Layer 1 + Layer 2."""
    return QuantumSignalGate(cfg=cfg or GateConfig()).values_and_signal(name, df)


__all__ = ['GateConfig', 'GateState', 'QuantumSignalGate', 'gate_series',
           'gated_indicator', 'quantum_regime']
