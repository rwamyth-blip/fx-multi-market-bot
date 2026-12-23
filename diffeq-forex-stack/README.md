# diffeq-forex-stack

**Unified DiffEq PDE/SDE signals + Regime Router + Quality Filter + Scorer**
Powered by Vihok AI

A research/validation stack that turns 32 differential-equation signal estimators
into EA-ready trading decisions, and proves (or rejects) their edge with null
calibration, walk-forward audits and a paper backtest.

It is designed to plug into the **FX Multi‑Market Bot – Version 1.0** EAs:

- `MPN_EA.py` (MarketPulse Nexus, magic `123456`)
- `FX5_EA.PY` / `FX5.py` (FX5 engine, magic `654321`)
- shared engine modules `diffEq_forex.py` and `difgeq_all_indicators.py`

> **Risk warning:** This is research software, not financial advice. Signals,
> backtests and calibration results do **not** guarantee future profit. Test on a
> demo account first and keep position sizing/risk controls inside the EA.

---

## Features

- **32 differential-equation signals** (`src/engines/diffeq_engine.py`):
  logistic growth, Lorenz chaos, delay differential, Black–Scholes PDE,
  geometric Brownian motion, heat equation, Ornstein–Uhlenbeck, Cox–Ingersoll–Ross,
  mass–spring, van der Pol, Merton jump diffusion, Heston, Heston PDE,
  stochastic-volatility jump, Fokker–Planck, Kuramoto–Sivashinsky, Cahn–Hilliard,
  Kuramoto network, wave equation, Schrödinger, Burgers, KdV, fractional diffusion,
  advection–diffusion, reaction–diffusion, Navier–Stokes, Euler, Poisson,
  Laplace, telegraph, 2-D Fokker–Planck and GARCH PDE.
- **Regime detection** (`trend`, `mean_reversion`, `volatile`, `chaos`, `unknown`)
  and per-regime signal routing (`configs/regimes.yaml`).
- **Quality filter** that keeps only signals with positive out-of-sample Sharpe
  from `reports/signal_audit.csv` (when present). The research pipeline uses it
  automatically; the live `EABridge` leaves it **off** by default so a
  synthetic-only audit cannot gate real trades (`use_quality_filter=True` to
  enable after auditing on real data).
- **Scorer** with configurable buy/sell thresholds (`configs/default.yaml`).
- **Validation**: null calibration with BH-FDR, threshold sweep, walk-forward
  signal audit, Monte Carlo, overfit checks, paper broker.
- **EA integration bridge** (`src/integration/ea_bridge.py`) returning the exact
  dict shape the EAs expect: `{'signal','decision','confidence',...}`.

---

## Requirements

- Python **3.10+** (developed/tested on 3.14)
- Windows with MetaTrader 5 only for live EA use; the stack itself runs cross-platform.

Install:

```powershell
cd diffeq-forex-stack
pip install -r requirements.txt
```

`requirements.txt` installs `numpy`, `pandas`, `pyyaml`, `scipy`, `pytest`.

---

## Quick start

Run from the `diffeq-forex-stack` folder so the `src` package resolves:

```powershell
cd diffeq-forex-stack
pip install -r requirements.txt

# Sanity-check all 32 signals on synthetic OHLC
python -m src.cli.validate_signals --synthetic

# Null calibration + threshold sweep (writes reports/)
python -m src.cli.calibrate --synthetic --n-perm 300

# Paper backtest through the full pipeline (writes reports/backtest_summary.json)
python -m src.cli.run_backtest --synthetic

# Unit tests
pytest -q
```

Expected confirmations:

- `validate_signals` prints one row per signal with `sharpe_oos` / `profit_factor` / `winrate`.
- `calibrate` prints the null-calibration table and
  `pass p<0.05: N/32 | pass FDR q<0.10: N/32`, then the threshold sweep.
- `run_backtest` prints a JSON summary (`trades`, `winrate`, `sharpe`, `max_dd`, ...).

Use real data instead of `--synthetic` by passing `--csv path\to\ohlc.csv`
(columns: `open, high, low, close`, optional `volume`).

> **Note:** the synthetic series is intentionally regime-switching. Null
> calibration keeps only signals that are statistically distinguishable from
> circularly-shifted luck; a low pass count is a finding, not an error.

---

## Project structure

```text
diffeq-forex-stack/
├─ README.md
├─ requirements.txt
├─ pyproject.toml
├─ configs/
│  ├─ default.yaml          # scorer thresholds / risk
│  ├─ regimes.yaml          # signal allow-list per market regime
│  ├─ brokers.yaml
│  └─ validation.yaml
├─ src/
│  ├─ engines/
│  │  ├─ diffeq_engine.py   # 32 PDE/SDE signals + DiffEqProvider
│  │  ├─ regime_detector.py
│  │  ├─ flowfx_adapter.py  # placeholder FlowFX adapter
│  │  └─ ml_direction.py    # placeholder ML direction interface
│  ├─ aggregation/
│  │  ├─ scorer.py
│  │  ├─ regime_router.py
│  │  └─ quality_filter.py
│  ├─ validation/
│  │  ├─ null_calibration.py
│  │  ├─ walk_forward.py
│  │  ├─ metrics.py
│  │  ├─ monte_carlo.py
│  │  └─ overfit_checks.py
│  ├─ execution/
│  │  ├─ paper_broker.py
│  │  ├─ mt5_broker.py      # adapter stub
│  │  └─ order.py
│  ├─ data/
│  │  ├─ loader.py          # load_ohlc / synthetic_ohlc
│  │  ├─ resampler.py
│  │  └─ providers/         # csv / mt5 / oanda stubs
│  ├─ risk/
│  │  ├─ guardrails.py
│  │  └─ position_sizer.py
│  ├─ integration/
│  │  └─ ea_bridge.py       # MPN_EA.py / FX5_EA.PY / FX5.py adapter
│  ├─ core/
│  │  ├─ types.py           # Signal, SignalBundle, Decision, Regime
│  │  ├─ config.py
│  │  └─ registry.py
│  └─ cli/
│     ├─ validate_signals.py
│     ├─ calibrate.py
│     ├─ run_backtest.py
│     └─ run_live.py        # live loop placeholder
├─ tests/
├─ notebooks/
└─ reports/
```

---

## CLI reference

| Command | Purpose |
|---|---|
| `python -m src.cli.validate_signals --synthetic` | Per-signal walk-forward audit → `reports/signal_audit.csv` |
| `python -m src.cli.calibrate --synthetic --n-perm 300` | Null calibration + threshold sweep → `reports/null_calibration.csv`, `reports/threshold_sweep.csv` |
| `python -m src.cli.run_backtest --synthetic` | Full pipeline paper backtest → `reports/backtest_summary.json` |
| `python -m src.cli.run_live --help` | Live loop entry point (placeholder) |

Common args: `--csv <path>` to use real OHLC instead of synthetic;
`--horizon 5` (future-return horizon); `--n-perm` (permutation count).

---

## EA integration

The bridge converts the stack pipeline into the dict the EAs already consume:

```python
from ea_diffeq_bridge import EABridge

bridge = EABridge()                 # 32-signal stack engine + regimes + quality
result = bridge.decide(df_m1)       # df needs a 'close' column
# {'signal': 1|0|-1, 'decision': 'BUY'|'SELL'|'HOLD',
#  'confidence': 0..100, 'total_score': float, 'regime': 'trend', ...}
```

or from inside the stack:

```python
from src.integration.ea_bridge import EABridge, get_ea_signal
result = get_ea_signal(df_m1)
```

`EABridge` accepts `engine=`, `use_router=`, `use_quality_filter=` (default
`False`), `buy_threshold=` and `sell_threshold=`.

### How the EAs use the shared modules

- `MPN_EA.py` and `FX5_EA.PY` call
  `diffeq_engine.compute_weighted_score(df)` every scan and blend the decision
  into their external-signal aggregator (`get_external_signal`).
- Both also call `QuantumAllIndicators` from `difgeq_all_indicators.py` as an
  additional confirmation source when `use_diffeq_indicators` is `True`
  (default). It contributes the average direction of 14 classical indicators
  (`RSI`, `STO`, `MACD`, `MACDH`, `MOM`, `WILLR`, `TRIX`, `BB_PERCENT_B`,
  `CCI`, `MFI`, `OBV`, `AO`, `PPO`, `D_MACD`).
- `FX5.py` uses `DiffEqForexEngine.compute_weighted_score(df)` directly in its
  weighted score combination (`use_diffeq`, `weight_diffeq`,
  `diffeq_confidence_min`).
- `diffEq_forex.py` also exposes `get_ea_signal(df)` and includes `'signal'` in
  `compute_weighted_score(df)` for convenience.

### Config switches

In `MPN_CONFIG.py` / `FXCON5.py`:

```python
"use_external_signals": True,     # master switch for external analyzers
"use_diffeq": True,               # DiffEq engine
"use_diffeq_indicators": True,    # difgeq_all_indicators confirmation source
```

The stack itself needs no config change; thresholds live in `configs/default.yaml`.

---

## Signal interface

Every engine exposes:

```python
get_all_signals(df) -> {name: (direction, confidence)}
# direction in {-1, 0, 1}; confidence in [0, 1]
```

and `signal_weights` (a dict summing to 1). The provider wraps that into
`SignalBundle`:

```python
from src.engines.diffeq_engine import DiffEqProvider
bundle = DiffEqProvider().get_bundle(df)   # bundle.signals[name] -> Signal
```

`Signal` fields: `name`, `direction`, `confidence`, `weight`, `meta`.

---

## Regime routing

`configs/regimes.yaml` maps each regime name to the signals allowed to vote:

```yaml
trend: {enabled: [logistic_growth, lorenz_chaos, delay_differential, ...]}
mean_reversion: {enabled: [ornstein_uhlenbeck, cox_ingersoll_ross, ...]}
volatile: {enabled: [heston, heston_pde, stochastic_volatility_jump, ...]}
chaos: {enabled: [lorenz_chaos, kuramoto_sivashinsky, ...]}
unknown: {enabled: []}
```

`RegimeDetector` classifies the recent window; `RegimeRouter` drops signals not
in the allow-list. Edit this file to tune which models vote in which regime.

---

## Interpreting the reports

- **`null_calibration.csv`** — per signal: `n_trades`, `winrate`, `sharpe`,
  `profit_factor`, `null_sharpe_mean/95`, `p_value`, `q_value_fdr`,
  `pass_p05`, `pass_fdr10`. `p_value` is the permutation probability of getting
  a Sharpe at least this good by chance.
- **`threshold_sweep.csv`** — equal-weight score threshold vs trades / winrate /
  Sharpe / expectancy.
- **`signal_audit.csv`** — out-of-sample Sharpe per signal; feeds `QualityFilter`.
- **`backtest_summary.json`** — paper-broker trade count, winrate, profit factor,
  Sharpe, max drawdown and total return.

Keep only signals and thresholds that survive out-of-sample and null tests before
trusting them live.

---

## Troubleshooting

- **`ModuleNotFoundError: No module named 'src'`** — run the commands from the
  `diffeq-forex-stack` folder (or add it to `PYTHONPATH`).
- **`python` not found** — use your environment's `py -3` / venv interpreter.
- **Bridge returns HOLD for every call** — check `regime`; `unknown` has an empty
  allow-list, and `confidence` must clear the EA threshold. Inspect
  `bridge.detailed_signals(df)` and `bridge.decide(df)['reasons']`.
- **Empty quality filter** — `reports/signal_audit.csv` is missing; the filter
  is skipped (all signals vote) until you run `validate_signals`.
- **Slow calibration** — reduce `--n-perm` (e.g. `50`) or shorten the series.

---

**Version:** 0.2.0 · Powered by Vihok AI
