"""QuantumMT5Indicators.py — compatibility shim
เปลี่ยนพฤติกรรม: indicator = MT5 เป๊ะเสมอ (ไม่มี quantum ปน)
ใครอยากได้ quantum ให้ใช้ quantum_gate ชั้นบน"""
from mt5_core import *            # noqa: F401,F403
import warnings

def _deprecated(name):
    warnings.warn(f"{name}: quantum ถูกย้ายไป quantum_gate แล้ว "
                  f"ค่าที่คืนตอนนี้ = MT5 มาตรฐาน (ดู Lemma 1 ว่าทำไม)",
                  DeprecationWarning, stacklevel=2)