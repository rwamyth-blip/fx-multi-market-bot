"""Root-level bridge to the validated ``diffeq-forex-stack`` pipeline.

The two EAs (``MPN_EA.py`` / ``FX5_EA.PY``) already import ``diffEq_forex`` and
``difgeq_all_indicators`` directly. This shim additionally exposes the stack's
regime-routed / quality-filtered decision so it can be used as an extra signal
source without changing the working directory::

    from ea_diffeq_bridge import EABridge, get_ea_signal
    bridge = EABridge()                      # stack engine (32 signals)
    result = bridge.decide(df_m1)            # {'signal','decision','confidence',...}

Both returned dicts have the same shape the EA external-signal aggregator reads.
"""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
_STACK = _ROOT / "diffeq-forex-stack"
if str(_STACK) not in sys.path:
    sys.path.insert(0, str(_STACK))

from src.integration.ea_bridge import (  # noqa: E402
    EABridge,
    get_ea_signal,
    get_ea_indicator_signal,
)

__all__ = ["EABridge", "get_ea_signal", "get_ea_indicator_signal"]
