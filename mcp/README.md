# FX Multi-Market Bot — Read-only MT5 MCP Server

This folder provides a **read-only** MCP server, tool schema and Skill Agent
configuration for inspecting MetaTrader 5 data used by `fx-multi-market-bot`.

The server never exposes `order_send`, `order_modify` or `order_close`.

## Requirements
- Windows with MetaTrader 5 terminal installed and logged in.
- Python 3.10+.
- Dependencies:
  ```powershell
  pip install -r mcp/requirements.txt
  ```
  `MetaTrader5` is the official MetaQuotes Python package and is Windows-only.

## Connection
The server attaches to the already-running MT5 terminal. If it is not logged in,
provide credentials using **one** of:

- Environment variables: `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER`
- `mt5.env` in the repository root:
  ```text
  MT5_LOGIN=12345678
  MT5_PASSWORD=your-password
  MT5_SERVER=YourBroker-Demo
  ```
- `mt5_config.json` in the repository root (same keys as the bot).

Optional: `MT5_PATH` (or `path` in `mt5_config.json`) for the terminal executable.
Never commit real credentials. `mt5.env` and `mt5_config.json` are ignored by the repo.

## Run the MCP server
```powershell
python mcp/mt5_server.py
```

Default transport is **stdio**. The server writes no logs to stdout so MCP
JSON-RPC stays valid.

## Register with an MCP client
Example (client-specific keys may differ):

```json
{
  "mcpServers": {
    "fx-multi-market-mt5": {
      "command": "python",
      "args": ["mcp/mt5_server.py"],
      "cwd": "D:\\path\\to\\fx-multi-market-bot"
    }
  }
}
```

## Tools
See [`tool_schema.json`](tool_schema.json) for the full input schema.

| Tool | Purpose |
|---|---|
| `mt5_health` | Connection, terminal build, trade permissions, last error |
| `mt5_symbol_search` | Search broker symbols |
| `mt5_symbol_info` | Point, digits, spread, contract size, lot limits, margins, swaps |
| `mt5_quote` | Bid/ask/last for up to 20 symbols |
| `mt5_rates` | OHLCV for M1–MN1, max 1000 bars |
| `mt5_account_snapshot` | Balance, equity, margin, free margin, leverage |
| `mt5_positions` | Open positions |
| `mt5_orders` | Pending orders |
| `mt5_history_deals` | Closed deals in a bounded date range |
| `mt5_ticks` | Bounded tick data for one symbol |
| `mt5_market_book` | Optional Market Depth snapshot |

## Skill Agent
The skill is in [`skills/fx-multi-market-mt5/SKILL.md`](skills/fx-multi-market-mt5/SKILL.md)
with a machine-readable manifest at [`skills/fx-multi-market-mt5/skill.json`](skills/fx-multi-market-mt5/skill.json).

For a DSH-style installation, copy the folder to the skills directory, for example:

```powershell
Copy-Item -Recurse mcp\skills\fx-multi-market-mt5 "$env:USERPROFILE\.dsh\skills\fx-multi-market-mt5"
```

Then point the MCP client at `mcp/mt5_server.py`.

## Data rules
- `closed_only=true` is the default for `mt5_rates`; set it to `false` to include
  the currently forming bar.
- `tick_volume` is tick count, not real traded volume; use `real_volume` when the
  broker supplies it.
- Account login is masked in responses.
- Deal history is limited to 90 days / 500 rows per call; tick data to 7 days /
  5000 ticks; quotes to 20 symbols.
- All timestamps come from MT5 server time and are also returned as UTC ISO-8601
  strings where available.
