"""Read-only MetaTrader 5 MCP server for FX Multi-Market Bot.

Run (stdio):
    python mcp/mt5_server.py

The server never calls order_send / order_modify / order_close. It exposes
read-only account, symbol, quote, OHLCV, tick, market-book and history data to
an MCP client / Skill Agent.

IMPORTANT: stdout is reserved for MCP stdio JSON-RPC. This file deliberately
does not print to stdout; connection errors are returned as tool results.
"""
from __future__ import annotations

import atexit
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:  # MCP 2.x
    from mcp.server.mcpserver import MCPServer
except Exception:  # MCP 1.x fallback
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore

try:
    import MetaTrader5 as mt5  # type: ignore
    MT5_AVAILABLE = True
    MT5_IMPORT_ERROR = ""
except Exception as exc:  # pragma: no cover - non-Windows / missing package
    mt5 = None  # type: ignore
    MT5_AVAILABLE = False
    MT5_IMPORT_ERROR = f"{type(exc).__name__}: {exc}"

ROOT = Path(__file__).resolve().parents[1]
_LOCK = threading.Lock()
_CONNECT_LOCK = threading.Lock()
_CONNECTED = False

TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1", "MN1")
MAX_QUOTE_SYMBOLS = 20
MAX_RATES_BARS = 1000
MAX_TICKS = 5000
MAX_HISTORY_DEALS = 500
MAX_HISTORY_DAYS = 90
MAX_TICK_DAYS = 7

TERMINAL_CANDIDATES = [
    r"C:\Program Files\MetaTrader 5 IC Markets Global\terminal64.exe",
    r"C:\Program Files\MetaTrader 5\terminal64.exe",
    r"C:\Program Files (x86)\MetaTrader 5\terminal.exe",
    r"C:\Program Files\MetaTrader 5\terminal.exe",
    r"C:\Program Files (x86)\MetaTrader 5\terminal64.exe",
]


# ---------------------------------------------------------------------------
# Quiet MT5 connection helpers (no stdout, no credential logging)
# ---------------------------------------------------------------------------

def _load_env_quiet() -> None:
    """Load mt5.env without printing; real environment variables win."""
    env_path = ROOT / "mt5.env"
    if not env_path.is_file():
        return
    try:
        for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    except OSError:
        pass


def _load_config_quiet() -> Dict[str, Any]:
    cfg_path = ROOT / "mt5_config.json"
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _credentials() -> Dict[str, Any]:
    _load_env_quiet()
    login = os.getenv("MT5_LOGIN")
    password = os.getenv("MT5_PASSWORD")
    server = os.getenv("MT5_SERVER")
    if login and password and server:
        try:
            return {"login": int(login), "password": password, "server": server}
        except ValueError:
            pass
    cfg = _load_config_quiet()
    if cfg.get("login") and cfg.get("password") and cfg.get("server"):
        try:
            return {
                "login": int(cfg["login"]),
                "password": str(cfg["password"]),
                "server": str(cfg["server"]),
            }
        except (TypeError, ValueError):
            pass
    return {}


def _terminal_path() -> Optional[str]:
    _load_env_quiet()
    explicit = os.getenv("MT5_PATH") or _load_config_quiet().get("path")
    if explicit and Path(str(explicit)).is_file():
        return str(explicit)
    for candidate in TERMINAL_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    return None


def _connected_now() -> bool:
    if not MT5_AVAILABLE:
        return False
    try:
        return mt5.terminal_info() is not None and mt5.account_info() is not None
    except Exception:
        return False


def _ensure_connected() -> bool:
    """Attach to an already-running terminal, or initialize with creds."""
    global _CONNECTED
    if not MT5_AVAILABLE:
        return False
    if _connected_now():
        _CONNECTED = True
        return True
    with _CONNECT_LOCK:
        if _connected_now():
            _CONNECTED = True
            return True
        try:
            if mt5.initialize():
                _CONNECTED = True
                return True
        except Exception:
            pass
        creds = _credentials()
        path = _terminal_path()
        if creds:
            try:
                ok = mt5.initialize(
                    path,
                    login=int(creds["login"]),
                    password=str(creds["password"]),
                    server=str(creds["server"]),
                    timeout=60000,
                )
            except Exception:
                ok = False
            if ok:
                _CONNECTED = True
                return True
        _CONNECTED = False
        return False


def _shutdown() -> None:
    if MT5_AVAILABLE:
        try:
            mt5.shutdown()
        except Exception:
            pass


atexit.register(_shutdown)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ok(data: Any = None, **extra: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "ok": True,
        "source": "mt5",
        "as_of": _now_iso(),
        "data": data,
        "error": None,
    }
    out.update(extra)
    return out


def _error(message: str, **extra: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "ok": False,
        "source": "mt5",
        "as_of": _now_iso(),
        "data": None,
        "error": message,
    }
    out.update(extra)
    return out


def _last_error() -> Any:
    if not MT5_AVAILABLE:
        return MT5_IMPORT_ERROR
    try:
        return mt5.last_error()
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"


def _attr(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    return getattr(obj, name, default)


def _mask_login(login: Any) -> str:
    text = str(login or "")
    if len(text) <= 2:
        return "*" * len(text)
    return "*" * (len(text) - 2) + text[-2:]


def _time_iso(value: Any) -> Optional[str]:
    try:
        if value is None:
            return None
        return datetime.fromtimestamp(int(value), tz=timezone.utc).isoformat()
    except Exception:
        return None


def _parse_dt(value: str) -> datetime:
    """Parse ISO-8601. Aware values are converted to naive UTC for MT5."""
    dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _record_dict(row: Any, fields: Optional[List[str]] = None) -> Dict[str, Any]:
    dtype = getattr(row, "dtype", None)
    names = fields or list(getattr(dtype, "names", None) or [])
    out: Dict[str, Any] = {}
    for name in names:
        try:
            value = row[name]
            if hasattr(value, "item"):
                value = value.item()
            out[name] = value
        except Exception:
            out[name] = None
    return out


def _select(symbol: str) -> bool:
    try:
        return bool(mt5.symbol_select(symbol, True))
    except Exception:
        return False


def _tf(timeframe: str) -> Optional[int]:
    name = str(timeframe or "").upper()
    if name not in TIMEFRAMES:
        return None
    return getattr(mt5, f"TIMEFRAME_{name}", None)


# ---------------------------------------------------------------------------
# MCP server + read-only tools
# ---------------------------------------------------------------------------

server = MCPServer(
    "fx-multi-market-mt5",
    instructions=(
        "Read-only MetaTrader 5 data server for FX Multi-Market Bot. "
        "It never places, modifies or closes orders. Use symbol info, quotes, "
        "OHLCV bars, account snapshots, positions, orders and deal history to "
        "support analysis. Treat all returned data as reference data, not as "
        "financial advice."
    ),
)


@server.tool(
    name="mt5_health",
    description="Check MT5 connection, terminal build, trading permissions and last error.",
)
def mt5_health() -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    with _LOCK:
        ok = _ensure_connected()
        ti = _attr(mt5, "terminal_info")() if MT5_AVAILABLE else None
        acc = mt5.account_info() if ok else None
        return _ok(
            {
                "connected": ok,
                "account_connected": acc is not None,
                "trade_allowed": _attr(ti, "trade_allowed"),
                "trade_expert": _attr(ti, "trade_expert"),
                "tradeapi_disabled": _attr(ti, "tradeapi_disabled"),
                "build": _attr(ti, "build"),
                "maxbars": _attr(ti, "maxbars"),
                "account_masked": _mask_login(_attr(acc, "login")),
                "server": _attr(acc, "server"),
                "trade_mode": _attr(acc, "trade_mode"),
                "last_error": _last_error(),
            },
            transport="stdio",
        ) if ok else _error(
            "Cannot connect to MT5 terminal. Open MT5, log in, or set MT5_LOGIN/MT5_PASSWORD/MT5_SERVER or mt5.env.",
            last_error=_last_error(),
        )


@server.tool(
    name="mt5_symbol_search",
    description="Search broker symbols by code or description (read-only, capped).",
)
def mt5_symbol_search(query: str = "", limit: int = 20) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    limit = max(1, min(int(limit or 20), 50))
    needle = str(query or "").strip().lower()
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        try:
            symbols = mt5.symbols_get() or []
        except Exception as exc:
            return _error(f"symbols_get failed: {exc}")
        rows: List[Dict[str, Any]] = []
        for sym in symbols:
            name = str(_attr(sym, "name", "") or "")
            description = str(_attr(sym, "description", "") or "")
            if needle and needle not in name.lower() and needle not in description.lower():
                continue
            rows.append(
                {
                    "name": name,
                    "description": description,
                    "path": _attr(sym, "path"),
                    "point": _attr(sym, "point"),
                    "digits": _attr(sym, "digits"),
                    "spread": _attr(sym, "spread"),
                }
            )
            if len(rows) >= limit:
                break
        return _ok(rows, query=query, limit=limit, returned=len(rows))


@server.tool(
    name="mt5_symbol_info",
    description="Get contract/spread/volume/tick metadata for one MT5 symbol.",
)
def mt5_symbol_info(symbol: str) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    symbol = str(symbol or "").strip()
    if not symbol:
        return _error("symbol is required")
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        _select(symbol)
        info = mt5.symbol_info(symbol)
        if info is None:
            return _error(f"symbol not found or unavailable: {symbol}", last_error=_last_error())
        fields = [
            "name", "description", "path", "point", "digits", "spread", "spread_float",
            "trade_contract_size", "tick_size", "tick_value", "tick_value_profit",
            "volume_min", "volume_max", "volume_step", "volume_real", "trade_mode",
            "trade_allowed", "stops_level", "freeze_level", "filling_mode",
            "currency_base", "currency_profit", "currency_margin", "margin_initial",
            "margin_maintenance", "swap_long", "swap_short", "swap_mode",
            "swap_rollover3days", "session_deals", "session_buy_orders", "session_sell_orders",
            "expiration_mode", "expiration_time", "trade_exemode",
        ]
        data = {field: _attr(info, field) for field in fields if hasattr(info, field)}
        return _ok(data, symbol=symbol)


@server.tool(
    name="mt5_quote",
    description="Get latest bid/ask/last quote for up to 20 symbols.",
)
def mt5_quote(symbols: List[str]) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    if not isinstance(symbols, list) or not symbols:
        return _error("symbols must be a non-empty array")
    if len(symbols) > MAX_QUOTE_SYMBOLS:
        return _error(f"too many symbols (max {MAX_QUOTE_SYMBOLS})")
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        quotes: List[Dict[str, Any]] = []
        for raw in symbols:
            symbol = str(raw or "").strip()
            if not symbol:
                continue
            _select(symbol)
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                quotes.append({"symbol": symbol, "error": "no tick data"})
                continue
            quotes.append(
                {
                    "symbol": symbol,
                    "time": _attr(tick, "time"),
                    "time_iso": _time_iso(_attr(tick, "time")),
                    "time_msc": _attr(tick, "time_msc"),
                    "bid": _attr(tick, "bid"),
                    "ask": _attr(tick, "ask"),
                    "last": _attr(tick, "last"),
                    "volume": _attr(tick, "volume"),
                    "volume_real": _attr(tick, "volume_real"),
                    "flags": _attr(tick, "flags"),
                    "error": None,
                }
            )
        return _ok(quotes, returned=len(quotes))


@server.tool(
    name="mt5_rates",
    description="Get OHLCV bars. timeframe=M1/M5/M15/M30/H1/H4/D1/W1/MN1, count<=1000, closed_only defaults true.",
)
def mt5_rates(
    symbol: str,
    timeframe: str = "M15",
    count: int = 200,
    closed_only: bool = True,
) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    symbol = str(symbol or "").strip()
    if not symbol:
        return _error("symbol is required")
    tf = _tf(timeframe)
    if tf is None:
        return _error(f"unsupported timeframe: {timeframe}; use one of {TIMEFRAMES}")
    count = max(1, min(int(count or 200), MAX_RATES_BARS))
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        _select(symbol)
        start_pos = 1 if closed_only else 0
        try:
            rates = mt5.copy_rates_from_pos(symbol, tf, start_pos, count)
        except Exception as exc:
            return _error(f"copy_rates_from_pos failed: {exc}")
        if rates is None or len(rates) == 0:
            return _error(f"no rates for {symbol} {timeframe}", last_error=_last_error())
        rows = [_record_dict(row) for row in rates]
        for row in rows:
            row["time_iso"] = _time_iso(row.get("time"))
        return _ok(
            rows,
            symbol=symbol,
            timeframe=str(timeframe).upper(),
            count=len(rows),
            closed_only=bool(closed_only),
            first_time_iso=rows[0].get("time_iso"),
            last_time_iso=rows[-1].get("time_iso"),
        )


@server.tool(
    name="mt5_account_snapshot",
    description="Get read-only account balance, equity, margin, free margin, leverage and permissions.",
)
def mt5_account_snapshot() -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        acc = mt5.account_info()
        if acc is None:
            return _error("account_info returned None", last_error=_last_error())
        fields = [
            "balance", "equity", "margin", "margin_free", "margin_level", "profit",
            "credit", "currency", "leverage", "trade_mode", "trade_allowed",
            "trade_expert", "server", "login",
        ]
        data = {field: _attr(acc, field) for field in fields if hasattr(acc, field)}
        if "login" in data:
            data["login"] = _mask_login(data["login"])
        return _ok(data)


@server.tool(
    name="mt5_positions",
    description="List open positions (read-only). Optional symbol filter.",
)
def mt5_positions(symbol: Optional[str] = None) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        try:
            positions = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
        except Exception as exc:
            return _error(f"positions_get failed: {exc}")
        rows = []
        for pos in positions or []:
            rows.append(
                {
                    "ticket": _attr(pos, "ticket"),
                    "time": _attr(pos, "time"),
                    "time_iso": _time_iso(_attr(pos, "time")),
                    "symbol": _attr(pos, "symbol"),
                    "type": _attr(pos, "type"),
                    "volume": _attr(pos, "volume"),
                    "price_open": _attr(pos, "price_open"),
                    "sl": _attr(pos, "sl"),
                    "tp": _attr(pos, "tp"),
                    "price_current": _attr(pos, "price_current"),
                    "swap": _attr(pos, "swap"),
                    "profit": _attr(pos, "profit"),
                    "magic": _attr(pos, "magic"),
                    "comment": _attr(pos, "comment"),
                    "identifier": _attr(pos, "identifier"),
                }
            )
        return _ok(rows, count=len(rows), symbol=symbol)


@server.tool(
    name="mt5_orders",
    description="List pending orders (read-only). Optional symbol filter.",
)
def mt5_orders(symbol: Optional[str] = None) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        try:
            orders = mt5.orders_get(symbol=symbol) if symbol else mt5.orders_get()
        except Exception as exc:
            return _error(f"orders_get failed: {exc}")
        rows = []
        for order in orders or []:
            rows.append(
                {
                    "ticket": _attr(order, "ticket"),
                    "time_setup": _attr(order, "time_setup"),
                    "time_setup_iso": _time_iso(_attr(order, "time_setup")),
                    "symbol": _attr(order, "symbol"),
                    "type": _attr(order, "type"),
                    "state": _attr(order, "state"),
                    "volume_initial": _attr(order, "volume_initial"),
                    "volume_current": _attr(order, "volume_current"),
                    "price_open": _attr(order, "price_open"),
                    "sl": _attr(order, "sl"),
                    "tp": _attr(order, "tp"),
                    "price_current": _attr(order, "price_current"),
                    "magic": _attr(order, "magic"),
                    "comment": _attr(order, "comment"),
                }
            )
        return _ok(rows, count=len(rows), symbol=symbol)


@server.tool(
    name="mt5_history_deals",
    description="List closed deal history in a bounded date range (max 90 days / 500 rows).",
)
def mt5_history_deals(
    from_iso: str,
    to_iso: str,
    limit: int = 100,
) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    try:
        from_dt = _parse_dt(from_iso)
        to_dt = _parse_dt(to_iso)
    except Exception as exc:
        return _error(f"invalid date (use ISO-8601): {exc}")
    if to_dt < from_dt:
        return _error("to_iso must be after from_iso")
    if to_dt - from_dt > timedelta(days=MAX_HISTORY_DAYS):
        return _error(f"date range too large (max {MAX_HISTORY_DAYS} days)")
    limit = max(1, min(int(limit or 100), MAX_HISTORY_DEALS))
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        try:
            deals = mt5.history_deals_get(from_dt, to_dt)
        except Exception as exc:
            return _error(f"history_deals_get failed: {exc}")
        rows = []
        for deal in (deals or [])[-limit:]:
            rows.append(
                {
                    "ticket": _attr(deal, "ticket"),
                    "order": _attr(deal, "order"),
                    "time": _attr(deal, "time"),
                    "time_iso": _time_iso(_attr(deal, "time")),
                    "type": _attr(deal, "type"),
                    "entry": _attr(deal, "entry"),
                    "magic": _attr(deal, "magic"),
                    "position_id": _attr(deal, "position_id"),
                    "reason": _attr(deal, "reason"),
                    "volume": _attr(deal, "volume"),
                    "price": _attr(deal, "price"),
                    "commission": _attr(deal, "commission"),
                    "swap": _attr(deal, "swap"),
                    "profit": _attr(deal, "profit"),
                    "fee": _attr(deal, "fee"),
                    "symbol": _attr(deal, "symbol"),
                    "comment": _attr(deal, "comment"),
                }
            )
        return _ok(
            rows,
            count=len(rows),
            from_iso=from_dt.isoformat(),
            to_iso=to_dt.isoformat(),
            limit=limit,
        )


@server.tool(
    name="mt5_ticks",
    description="Get tick data for one symbol. Use from_iso and optional to_iso; capped at 5000 ticks / 7 days.",
)
def mt5_ticks(
    symbol: str,
    from_iso: str,
    to_iso: Optional[str] = None,
    count: int = 100,
) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    symbol = str(symbol or "").strip()
    if not symbol:
        return _error("symbol is required")
    try:
        from_dt = _parse_dt(from_iso)
        to_dt = _parse_dt(to_iso) if to_iso else None
    except Exception as exc:
        return _error(f"invalid date (use ISO-8601): {exc}")
    if to_dt is not None and to_dt < from_dt:
        return _error("to_iso must be after from_iso")
    if to_dt is not None and to_dt - from_dt > timedelta(days=MAX_TICK_DAYS):
        return _error(f"tick range too large (max {MAX_TICK_DAYS} days)")
    count = max(1, min(int(count or 100), MAX_TICKS))
    flags = getattr(mt5, "COPY_TICKS_ALL", 0)
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        _select(symbol)
        try:
            if to_dt is not None:
                ticks = mt5.copy_ticks_range(symbol, from_dt, to_dt, flags)
                if ticks is not None and len(ticks) > count:
                    ticks = ticks[-count:]
            else:
                ticks = mt5.copy_ticks_from(symbol, from_dt, count, flags)
        except Exception as exc:
            return _error(f"copy_ticks failed: {exc}")
        if ticks is None or len(ticks) == 0:
            return _error(f"no ticks for {symbol}", last_error=_last_error())
        rows = [_record_dict(row) for row in ticks]
        for row in rows:
            row["time_iso"] = _time_iso(row.get("time"))
        return _ok(rows, symbol=symbol, count=len(rows), from_iso=from_dt.isoformat(), to_iso=to_dt.isoformat() if to_dt else None)


@server.tool(
    name="mt5_market_book",
    description="Snapshot Market Depth (top 100 bids/asks) for one symbol. Adds/releases the book subscription.",
)
def mt5_market_book(symbol: str) -> Dict[str, Any]:
    if not MT5_AVAILABLE:
        return _error(f"MetaTrader5 package unavailable: {MT5_IMPORT_ERROR}")
    symbol = str(symbol or "").strip()
    if not symbol:
        return _error("symbol is required")
    with _LOCK:
        if not _ensure_connected():
            return _error("MT5 is not connected.", last_error=_last_error())
        _select(symbol)
        added = False
        try:
            added = bool(mt5.market_book_add(symbol))
            book = mt5.market_book_get(symbol) if added else None
            if book is None:
                return _error(f"no market book for {symbol}", last_error=_last_error())
            bids: List[Dict[str, Any]] = []
            asks: List[Dict[str, Any]] = []
            for row in book:
                item = {
                    "type": _attr(row, "type"),
                    "price": _attr(row, "price"),
                    "volume": _attr(row, "volume"),
                    "price_real": _attr(row, "price_real"),
                }
                if _attr(row, "type") == getattr(mt5, "BOOK_TYPE_BUY", 2):
                    bids.append(item)
                else:
                    asks.append(item)
            return _ok(
                {"bids": bids[:100], "asks": asks[:100]},
                symbol=symbol,
                bid_levels=len(bids),
                ask_levels=len(asks),
            )
        except Exception as exc:
            return _error(f"market_book failed: {exc}")
        finally:
            if added:
                try:
                    mt5.market_book_release(symbol)
                except Exception:
                    pass


if __name__ == "__main__":
    server.run(transport="stdio")
