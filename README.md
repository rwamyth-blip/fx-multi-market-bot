# FX Multi‑Market Bot — Version 1.0

**English** | [ไทย](README.th.md)

A Windows / MetaTrader 5 multi-market trading system with two selectable engines:

- **FX5 Engine** (`FX5_EA.PY` + `FXCON5.py`) — magic **654321**
- **MPN / MarketPulse Nexus Engine** (`MPN_EA.py` + `MPN_CONFIG.py`) — magic **123456**

Both engines can run at the same time because they use separate magic numbers, ports, and dashboard instances.

> **Risk warning:** Trading forex, gold, crypto, stocks, and indices involves substantial risk of loss. This software is provided **as-is** for research and automation purposes. It is **not financial advice**. Test on a demo account first and never risk money you cannot afford to lose.

---

## What's new in 1.0.1

- Candlestick scanner now bridges to `fx-candlestick-system-v1` (`fx_candlestick`):
  42 classical patterns + 3-candle sequences, reliability/confluence scoring,
  trend/volatility/volume filters, backtest and null calibration.
- `candlestick_scanner5.py` accepts lowercase (`open/high/low/close`) and
  uppercase OHLC columns (fixes the FX5.py scanner fallback).
- `FX5_EA.PY` and `MPN_EA.py` blend the candlestick signal
  (`use_candlestick_ea`, `candlestick_ea_weight`, `candlestick_min_reliability`).
- Added `get_ea_candlestick_signal()`, JSON signal bridge
  (`publish_ea_signal` / `load_ea_signal`) and `run_v1_pipeline()`.

---

## DiffEq / difgeq integration with the EAs

- **`diffeq-forex-stack/`** — validated 32-signal PDE/SDE research stack
  (regime router, quality filter, scorer, null calibration, paper backtest).
  See [diffeq-forex-stack/README.md](diffeq-forex-stack/README.md) for install,
  CLI usage and the EA bridge.
- **`diffEq_forex.py`** — `DiffEqForexEngine`, used by both EAs through
  `compute_weighted_score(df)` (and the `get_ea_signal(df)` alias). It returns
  `{'signal', 'decision', 'confidence', 'total_score', ...}`.
- **`difgeq_all_indicators.py`** — `QuantumAllIndicators` now exposes
  `get_all_signals()`, `compute_weighted_score()` and `get_ea_signal()`. Both
  EAs add it as an external confirmation source when `use_diffeq_indicators` is
  `True` (default) and `use_external_signals` is enabled.
- **`ea_diffeq_bridge.py`** — root-level shim exposing the stack pipeline
  (`EABridge`, `get_ea_signal`, `get_ea_indicator_signal`) to the EAs.

```python
from ea_diffeq_bridge import EABridge
result = EABridge().decide(df_m1)   # {'signal','decision','confidence',...}
```

---

## Features

- Multi-market symbol registry: Forex, Gold/Commodities, Crypto, Thai/US/JP/HK/EU/India stocks and indices
- Two independent trading engines with separate magic numbers
- Two dashboard instances with grouped symbol selection by market/category
- Risk controls: risk per trade, maximum lot, maximum positions, same-direction limit, no pyramiding
- Entry filters: confidence threshold, higher-timeframe EMA trend filter (FX5), configurable SMC requirements (BOS/CHOCH, OB/FVG, liquidity sweep)
- Exit management: ATR-based SL/TP, partial profit at 1R + breakeven, optional trailing and reversal exit
- Legacy candlestick/SMC evaluator and weighted engine blending
- Yahoo Finance stock watchlists (`YfinanceImport.py`)
- AI Bridge integration (optional, disabled by default)
- Runtime health checks, dashboard, and launcher scripts

---

## Requirements

- **Windows 10/11**
- **MetaTrader 5** terminal, logged in to a broker account
- **Python 3.10+** (developed with Python 3.14)
- A broker that offers the symbols you want to trade

Install dependencies:

```powershell
cd "FX Multi‑Market Bot – Version 1.0"
python -m pip install -r requirements.txt
```

`requirements_linux.txt` is provided for non-MT5 components, but live trading requires Windows and the `MetaTrader5` package.

---

## Quick Start

### 1. Configure MT5 credentials

Copy an example file and fill in your own values:

```powershell
Copy-Item mt5.env.example mt5.env
notepad mt5.env
```

or

```powershell
Copy-Item mt5_config.example.json mt5_config.json
notepad mt5_config.json
```

These files are git-ignored. Never commit real login details.

### 2. Optional: configure the AI API key

AI is disabled by default. To enable it, create `ai.env`:

```env
VIHOKAI_API_KEY=your_key_here
```

and set `fx5_pro_mode: True` and `fx5_ai_enabled: True` in the relevant config.

### 3. Start the system

**FX5 instance (magic 654321):**

```powershell
.\FX5 System Launcher.bat
```

- Dashboard: http://localhost:9105/Dashboard.html
- Data WebSocket: `ws://localhost:9106`
- Command WebSocket: `ws://localhost:9182`
- Control API: http://localhost:9010/status

**MPN / BlueSigma instance (magic 123456):**

```powershell
.\BlueSigma Installation.bat
```

- Dashboard: http://localhost:9115/Dashboard.html
- Data WebSocket: `ws://localhost:9116`
- Command WebSocket: `ws://localhost:9192`

### 4. Verify before live use

```powershell
python -c "import FXCON5 as f; print(f.CONFIG['magic'], len(f.CONFIG['symbols']))"
python -c "import MPN_CONFIG as m; print(m.CONFIG['magic'], len(m.CONFIG['symbols']))"
```

Restart the EA after changing any config file.

---

## Instance Separation

| Item | FX5 Instance | MPN Instance |
|---|---|---|
| EA | `FX5_EA.PY` | `MPN_EA.py` |
| Config | `FXCON5.py` | `MPN_CONFIG.py` |
| Magic | **654321** | **123456** |
| Launcher | `FX5 System Launcher.bat` | `BlueSigma Installation.bat` |
| HTTP | 9105 | 9115 |
| Data WS | 9106 | 9116 |
| Command WS | 9182 | 9192 |
| Dashboard config source | `FX5_DASH_CONFIG=FXCON5.py` | `FX5_DASH_CONFIG=MPN_CONFIG.py` |

Running both engines at the same time doubles total exposure. Each engine counts only its own magic and its own position limits.

---

## Default Risk Settings (Version 1.0)

| Setting | Value |
|---|---|
| Risk per trade | 0.5% of equity |
| Risk per XAU trade | 0.5% |
| Risk per crypto trade | 0.3% (FX5) |
| Max lot per order | 0.5 |
| Crypto max lot | 0.05 (FX5) |
| Max positions | 5 |
| Max positions per symbol | 1 |
| Max positions same direction | 2 |
| Pyramiding | Disabled |
| Min confidence | 50% (Medium profile) |
| Weighted score thresholds | ±5 |
| Candle min reliability | Moderate |
| Risk/Reward | 1.5 |
| Partial profit | Enabled (close half at 1R + breakeven) |
| Higher-timeframe filter (FX5) | M15 EMA20/EMA50 |

These are safety-oriented defaults, not a guarantee of profitability. Review them before using a real account.

---

## Repository Structure

```text
FX Multi‑Market Bot – Version 1.0/
├─ FX5 System Launcher.bat        # FX5 instance launcher
├─ BlueSigma Installation.bat     # MPN instance launcher
├─ FX5.py / FX5_EA.PY             # FX5 engine and library
├─ FXCON5.py                      # FX5 configuration
├─ MPN_EA.py                      # MPN trading engine
├─ MPN.py                         # SmartMoneyEA / SMC engine
├─ MPN_CONFIG.py                  # MPN configuration
├─ diffEq_forex.py                # DiffEqForexEngine (32 PDE/SDE signals)
├─ difgeq_all_indicators.py       # QuantumAllIndicators (classical indicators)
├─ ea_diffeq_bridge.py            # stack -> EA signal bridge
├─ diffeq-forex-stack/            # validated DiffEq research stack (see its README)
├─ YfinanceImport.py              # Stock watchlists (TH/US)
├─ dashboard_server_v5.py         # WebSocket dashboard server
├─ Dashboard.html                 # Dashboard UI
├─ fx5_control_server.py          # Start/stop control API
├─ mt5_credentials.py             # MT5 connection helper
├─ symbols_master.json            # Multi-market symbol database
├─ requirements.txt               # Windows dependencies
├─ requirements_linux.txt         # Non-MT5 dependencies
├─ mt5.env.example                # MT5 credential template
├─ mt5_config.example.json        # MT5 config template
├─ MANUAL_FXCON5.md               # FXCON5 manual (Thai)
├─ MANUAL_MPN_CONFIG.md           # MPN_CONFIG manual (Thai)
├─ CONFIG_AUDIT_REPORT.md         # Config vs EA audit report
├─ mcp/                           # Read-only MT5 MCP server, tool schema and Skill Agent config
├─ mockups/                       # Static UI mockups (MT5 Connection / Credentials)
├─ analyze/                       # AI hub / worker / AI server sources
├─ Debugdiff/                     # Differential-equation research stack
├─ Quantum/                       # Quantum helper modules
└─ VihokAI_Symbol_Database v1.0/  # Symbol database helper routes
```

---

## Configuration Documentation

- [FXCON5 Manual (Thai)](MANUAL_FXCON5.md)
- [MPN_CONFIG Manual (Thai)](MANUAL_MPN_CONFIG.md)
- [Config Audit Report (Thai)](CONFIG_AUDIT_REPORT.md)

Key points from the audit:

- `MPN_EA.py` trades only `CONFIG["symbols"]` (27 Forex/Gold symbols). The extra stock/index entries in `symbols_config` are used by the dashboard and FX5.
- Legacy candlestick/SMC scoring keys in `MPN_CONFIG.py` are **not consumed by MPN_EA**; they remain for FX5 compatibility.
- `use_risk_based_sizing` is informational in the current EA code; both EAs size positions by risk.
- `max_positions_total` and `max_positions_per_symbol` are not read directly by the current EAs; the effective controls are `max_positions`, `pyramid`, and `max_positions_same_direction`.

---

## MCP / Skill Agent (Read-only MT5)

The `mcp/` folder contains a read-only MetaTrader 5 MCP server for an AI Skill Agent:

- `mcp/mt5_server.py` — MCP tools for health, symbols, quotes, OHLCV, account, positions, orders, deal history, ticks and Market Depth.
- `mcp/tool_schema.json` — machine-readable tool schema.
- `mcp/skills/fx-multi-market-mt5/SKILL.md` — Skill Agent instructions.
- `mcp/README.md` — setup, Windows/MT5 connection, and MCP client registration.

The server does not expose `order_send`, `order_modify` or `order_close`. Start MT5 and log in first, then run:

```powershell
pip install -r mcp/requirements.txt
python mcp/mt5_server.py
```

---

## Security

Never commit:

- `.env`, `ai.env`, `mt5.env`
- `mt5_config.json` or any file with real MT5 credentials
- `bot_states/`, `DATA/`, logs, or account history

The repository `.gitignore` excludes these files. If a secret is ever exposed, rotate it immediately.

---

## Disclaimer

This project is a trading automation tool, not a promise of profit. Market conditions, broker execution, spreads, slippage, and connectivity can cause losses. You are responsible for testing, monitoring, and complying with the laws and broker rules that apply to you.

**Version:** 1.0.1
