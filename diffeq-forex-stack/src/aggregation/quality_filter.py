import pandas as pd
from pathlib import Path
from src.core.types import SignalBundle

_STACK_ROOT = Path(__file__).resolve().parents[2]


class QualityFilter:
    def __init__(self, audit_csv="reports/signal_audit.csv", min_sharpe=0.0):
        self.valid = set()
        p = Path(audit_csv)
        if not p.is_absolute() and not p.exists():
            p = _STACK_ROOT / audit_csv
        try:
            df = pd.read_csv(p)
            self.valid = set(df.loc[df["sharpe_oos"] > min_sharpe, "name"])
        except Exception:
            self.valid = set()

    def filter(self, bundle):
        if not self.valid:
            return bundle
        return SignalBundle(
            {k: v for k, v in bundle.signals.items() if k in self.valid},
            bundle.regime,
            bundle.timestamp,
        )
