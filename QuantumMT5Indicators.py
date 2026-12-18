# QuantumMT5Indicators.py - SHIM (API 2-Layer)
# Layer 1: mt5_core.py (pure MT5, no quantum) | Layer 2: quantum_gate.py (gate only)
# ชื่อเดิม (rsi/macd/...) คืนค่าบริสุทธิ์จาก Layer 1 เสมอ - quantum gate ทำงานผ่าน QuantumSignalGate
from mt5_core import (
    sma, ema, smma, lwma, ma_on_array, highest, lowest, pick_volume_col,
    rsi, macd, bollinger_bands, stochastic, adx, awesome_oscillator, cci,
    mfi, obv, pvt, parabolic_sar, zigzag, momentum, trix, accelerator,
    ad, dema, tema, williams_r,
)
from quantum_gate import GateConfig, QuantumSignalGate, gate_series, gated_indicator

try:
    from quantum_forex_engine import QuantumForexEngine
    _HAS_ENGINE = True
except Exception:
    _HAS_ENGINE = False

_quantum_engine = None
if _HAS_ENGINE:
    try:
        _quantum_engine = QuantumForexEngine()
    except Exception:
        _quantum_engine = None


def _get_quantum_regime_bias(df):
    # (compat) เดิมเอาไปบวกใส่ค่า indicator - ตอนนี้คืน regime*conf ไว้ใช้แบบ gate เท่านั้น
    try:
        from quantum_gate import _quantum_regime
        direction, conf = _quantum_regime(df)
        return direction * conf
    except Exception:
        return 0.0


def _get_quantum_volatility_factor(df):
    # (compat) ไม่มีการบิด volatility ในค่า indicator อีกต่อไป
    return 1.0


__all__ = [
    'sma', 'ema', 'smma', 'lwma', 'ma_on_array', 'highest', 'lowest',
    'pick_volume_col', 'rsi', 'macd', 'bollinger_bands', 'stochastic',
    'adx', 'awesome_oscillator', 'cci', 'mfi', 'obv', 'pvt',
    'parabolic_sar', 'zigzag', 'momentum', 'trix', 'accelerator', 'ad',
    'dema', 'tema', 'williams_r', 'GateConfig', 'QuantumSignalGate',
    'gate_series', 'gated_indicator',
    '_get_quantum_regime_bias', '_get_quantum_volatility_factor',
]