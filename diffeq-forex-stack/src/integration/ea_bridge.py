"""EA integration bridge for the diffeq-forex-stack.

Turns the validated research pipeline

    DiffEqProvider -> RegimeDetector -> RegimeRouter -> QualityFilter -> Scorer

into the dict format that ``MPN_EA.py`` / ``FX5_EA.PY`` / ``FX5.py`` already
expect from a signal engine::

    {"signal": 1 | 0 | -1,
     "decision": "BUY" | "SELL" | "HOLD",
     "confidence": 0..100,
     "total_score": float,
     "regime": str,
     "reasons": {...}}

The bridge also wraps the shared ``difgeq_all_indicators.QuantumAllIndicators``
module (located in the parent project folder) so the classical indicator layer
can be blended by the EAs as an additional confirmation source.

Nothing in this module opens orders: it only produces signals. Risk, sizing
and execution stay inside the EA.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

STACK_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = STACK_ROOT.parent

# The shared EA modules (diffEq_forex.py, difgeq_all_indicators.py, ...) live
# one level above the stack. Make them importable from any working directory.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.aggregation.quality_filter import QualityFilter  # noqa: E402
from src.aggregation.regime_router import RegimeRouter  # noqa: E402
from src.aggregation.scorer import Scorer  # noqa: E402
from src.engines.diffeq_engine import DiffEqForexEngine, DiffEqProvider  # noqa: E402
from src.engines.regime_detector import RegimeDetector  # noqa: E402


def _hold(reason: str) -> Dict[str, Any]:
    return {
        "signal": 0,
        "decision": "HOLD",
        "confidence": 0.0,
        "total_score": 0.0,
        "regime": "unknown",
        "reasons": {"reason": reason},
    }


def decision_to_ea(decision, regime: str = "unknown") -> Dict[str, Any]:
    """Convert a ``core.types.Decision`` into an EA-friendly dict."""
    action = getattr(decision, "action", "HOLD")
    return {
        "signal": 1 if action == "BUY" else -1 if action == "SELL" else 0,
        "decision": action,
        "confidence": float(getattr(decision, "confidence", 0.0) or 0.0),
        "total_score": float(getattr(decision, "score", 0.0) or 0.0),
        "regime": regime,
        "reasons": dict(getattr(decision, "reasons", {}) or {}),
    }


class EABridge:
    """Drop-in signal producer for the FX Multi-Market EAs.

    Parameters
    ----------
    engine:
        Optional ``DiffEqForexEngine`` instance. Defaults to the stack engine
        (the full 32-signal implementation validated by ``calibrate``).
    use_router / use_quality_filter:
        Toggle the regime router and the quality filter. The quality filter
        only excludes signals when ``reports/signal_audit.csv`` exists and is
        enabled (default off for live EA use so a synthetic-only audit cannot
        silently gate real trades; pass ``use_quality_filter=True`` after
        generating the audit on real data).
    buy_threshold / sell_threshold:
        Scorer thresholds on the weighted score (same defaults as the stack).
    """

    def __init__(
        self,
        engine: Optional[DiffEqForexEngine] = None,
        use_router: bool = True,
        use_quality_filter: bool = False,
        buy_threshold: float = 0.25,
        sell_threshold: float = -0.25,
    ) -> None:
        self.provider = DiffEqProvider(engine=engine) if engine is not None else DiffEqProvider()
        self.detector = RegimeDetector()
        self.router = (
            RegimeRouter(str(STACK_ROOT / "configs" / "regimes.yaml")) if use_router else None
        )
        self.qf = (
            QualityFilter(str(STACK_ROOT / "reports" / "signal_audit.csv"))
            if use_quality_filter
            else None
        )
        self.scorer = Scorer(buy_threshold=buy_threshold, sell_threshold=sell_threshold)

    @property
    def engine(self) -> DiffEqForexEngine:
        return self.provider.engine

    def decide(self, df, min_confidence: Optional[float] = None) -> Dict[str, Any]:
        """Return the EA signal dict for one OHLC DataFrame (needs a close column)."""
        if df is None or len(df) < 60:
            return _hold("insufficient_data")
        try:
            bundle = self.provider.get_bundle(df)
            regime = self.detector.detect(df)
            bundle.regime = regime
            if self.router is not None:
                bundle = self.router.filter(bundle)
            if self.qf is not None:
                bundle = self.qf.filter(bundle)
            decision = self.scorer.decide(bundle)
        except Exception as exc:  # never let an analyzer break the EA loop
            out = _hold("analyzer_error")
            out["reasons"]["error"] = str(exc)
            return out

        out = decision_to_ea(decision, regime)
        if min_confidence is not None and out["signal"] != 0 and out["confidence"] < min_confidence:
            out["signal"] = 0
            out["decision"] = "HOLD"
            out["reasons"]["filtered"] = "min_confidence"
        return out

    # Name the EAs already use on their engines.
    def get_ea_signal(self, df, min_confidence: Optional[float] = None) -> Dict[str, Any]:
        return self.decide(df, min_confidence=min_confidence)

    # Alias matching QuantumForexEngine / DiffEqForexEngine naming.
    def compute_weighted_score(self, df, min_confidence: Optional[float] = None) -> Dict[str, Any]:
        return self.decide(df, min_confidence=min_confidence)

    def detailed_signals(self, df) -> Dict[str, Any]:
        """Return raw per-signal direction/confidence for diagnostics."""
        try:
            raw = self.provider.engine.get_all_signals(df)
        except Exception as exc:
            return {"error": str(exc), "signals": {}}
        return {
            "signals": {
                name: {"signal": int(sig), "confidence": float(conf)}
                for name, (sig, conf) in raw.items()
            }
        }


_default_bridge: Optional[EABridge] = None


def _get_bridge() -> EABridge:
    global _default_bridge
    if _default_bridge is None:
        _default_bridge = EABridge()
    return _default_bridge


def get_ea_signal(df, min_confidence: Optional[float] = None) -> Dict[str, Any]:
    """Module-level convenience: ``get_ea_signal(df)`` -> EA dict."""
    return _get_bridge().decide(df, min_confidence=min_confidence)


def get_ea_indicator_signal(df, codes=None, engine=None) -> Dict[str, Any]:
    """EA signal from the shared ``difgeq_all_indicators`` module.

    Returns the same dict shape as :func:`get_ea_signal` so both can be blended
    by the EA's external-signal aggregator.
    """
    try:
        if engine is None:
            from difgeq_all_indicators import QuantumAllIndicators

            engine = QuantumAllIndicators()
        return engine.compute_weighted_score(df, codes=codes)
    except Exception as exc:
        return {
            "signal": 0,
            "decision": "HOLD",
            "confidence": 0.0,
            "total_score": 0.0,
            "signals": {},
            "error": str(exc),
        }
