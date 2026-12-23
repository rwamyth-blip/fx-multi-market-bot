import yaml
from pathlib import Path
from src.core.types import SignalBundle

_STACK_ROOT = Path(__file__).resolve().parents[2]


class RegimeRouter:
    def __init__(self, config_path="configs/regimes.yaml"):
        p = Path(config_path)
        if not p.is_absolute() and not p.exists():
            p = _STACK_ROOT / config_path
        with open(p, encoding="utf-8") as f:
            self.rules = yaml.safe_load(f) or {}

    def filter(self, bundle):
        allowed = self.rules.get(bundle.regime, {}).get("enabled", None)
        if allowed is None:
            return bundle
        return SignalBundle(
            {k: v for k, v in bundle.signals.items() if k in allowed},
            bundle.regime,
            bundle.timestamp,
        )
