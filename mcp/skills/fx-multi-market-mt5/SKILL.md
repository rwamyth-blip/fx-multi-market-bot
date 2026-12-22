---
name: fx-multi-market-mt5
description: Read-only MetaTrader 5 data analyst for FX Multi-Market Bot. Uses the fx-multi-market-mt5 MCP server to inspect symbols, quotes, OHLCV, account risk, positions, orders and deal history without placing or modifying trades.
---

# FX Multi-Market Bot — MT5 Data Skill

## Purpose
Use read-only MT5 data to support analysis and monitoring for `fx-multi-market-bot`.
The MCP server is data-only. It must never be used to place, modify or close orders.

## Safety rules
- **Never** call `order_send`, `order_modify`, `order_close` or any trading action.
- Do not ask for or expose MT5 passwords, tokens or full account numbers.
- Call `mt5_health` first. If MT5 is not connected, stop and report the error.
- Restrict symbols to broker symbols confirmed by `mt5_symbol_info` or `mt5_symbol_search`.
  Prefer symbols configured in `FXCON5.py` / the bot's watchlist when that context is available.
- Respect tool limits: max 20 symbols per quote, max 1000 bars, max 5000 ticks,
  max 90 days and 500 rows of deal history.
- Use `closed_only=true` for indicator/backtest-style analysis unless the user
  explicitly asks to include the forming bar.
- MT5 timestamps are broker/server time. State the timezone and convert to
  Asia/Bangkok only when presenting to the user.
- Treat all returned data as reference data, not financial advice.

## Typical workflow
1. `mt5_health` — confirm connection, trade permissions and terminal build.
2. `mt5_symbol_info(symbol)` — confirm the exact broker symbol, digits, point,
   spread, contract size, min/max lot and stops level.
3. `mt5_quote(symbols)` — get bid/ask/last for the current snapshot.
4. `mt5_rates(symbol, timeframe, count, closed_only)` — fetch OHLCV.
   Defaults for this bot: M15 for execution context, H1 for intraday trend,
   D1 for the dashboard/overview.
5. `mt5_account_snapshot` — balance, equity, margin and free margin for risk context.
6. `mt5_positions` / `mt5_orders` — current exposure and pending orders.
7. `mt5_history_deals` — review closed performance only for a bounded date range.

Use `mt5_ticks` only for a specific symbol and a short window (spread/slippage checks).
Use `mt5_market_book` only when the broker provides Market Depth and when it is
relevant to liquidity; it subscribes to the book temporarily and releases it.

## Analysis guidance
When summarizing a symbol, include:
- Data freshness: `as_of`, quote time, last bar time and timeframe.
- Price context: bid/ask/spread, close, recent high/low.
- Trend/momentum: EMA structure, RSI, MACD, ADX (computed from OHLCV if needed).
- Structure: BOS/CHoCH/sweep/OB/FVG only if the user asks for SMC analysis.
- Risk: account equity/margin, open positions, pending orders, exposure by symbol.
- Caveats: missing bars, wide spread, stale quotes, market closed or no broker access.

Do not invent prices, indicators or account values. If a tool returns `ok: false`
or `error`, report the exact limitation and stop that line of analysis.

## Tool reference
- `mt5_health`
- `mt5_symbol_search`
- `mt5_symbol_info`
- `mt5_quote`
- `mt5_rates`
- `mt5_account_snapshot`
- `mt5_positions`
- `mt5_orders`
- `mt5_history_deals`
- `mt5_ticks`
- `mt5_market_book`
