# dashboard_server_v5.py - Enhanced Multi-Market Dashboard Server
# Now includes Harmonic3 PRO signals integration
# Supports MPN_EA (Pure MPN) and displays Harmonic patterns

import asyncio
import json
import logging
import sys
import os
import traceback
from pathlib import Path
from datetime import datetime, timedelta
import websockets
import websockets.exceptions
import pandas as pd
import numpy as np

# คอนโซล Windows ภาษาไทย (cp874) เข้ารหัส emoji ไม่ได้ → log พัง/ยิง exception
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Enable basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Suppress most websockets logging to avoid noisy handshake errors
logging.getLogger('websockets.server').setLevel(logging.CRITICAL)
logging.getLogger('websockets.asyncio.server').setLevel(logging.CRITICAL)
logging.getLogger('websockets.protocol').setLevel(logging.CRITICAL)

# ============================================================
# Utility: Convert numpy/pandas types to Python primitives
# ============================================================
def make_serializable(obj):
    """
    Recursively convert numpy/pandas objects to JSON-serializable types.
    Handles: np.integer, np.floating, np.bool_, np.ndarray,
             pd.Series, pd.DataFrame, dict, list, tuple.
    """
    # Numpy integers
    if isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    # Numpy floats
    if isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    # Numpy booleans
    if isinstance(obj, np.bool_):
        return bool(obj)
    # Numpy arrays
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    # Pandas Series
    if isinstance(obj, pd.Series):
        return obj.to_list()
    # Pandas DataFrame
    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient='records')
    # Pandas Timestamp
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    # Python datetime
    if isinstance(obj, datetime):
        return obj.isoformat()
    # Dictionaries
    if isinstance(obj, dict):
        return {k: make_serializable(v) for k, v in obj.items()}
    # Lists / tuples
    if isinstance(obj, (list, tuple)):
        return [make_serializable(i) for i in obj]
    # Any object with .item() method (fallback for numpy scalars)
    if hasattr(obj, 'item'):
        return make_serializable(obj.item())
    # All other types (str, int, float, bool, None) are already serializable
    return obj

# ------------------------------------------------------------
# Import Harmonic3 PRO
# ------------------------------------------------------------
try:
    from Harmonic3_PRO import Harmonic3PRO
    HARMONIC_AVAILABLE = True
    logger.info("Harmonic3 PRO loaded successfully")
except ImportError as e:
    HARMONIC_AVAILABLE = False
    logger.warning(f"Harmonic3 PRO not available: {e}")

# ------------------------------------------------------------
# Auto-detect config: default FXCON5.py (source of truth ตัวเดียวกับ FX5.py)
# ตั้ง env FX5_DASH_CONFIG=MPN_CONFIG.py เพื่อแยก instance ที่ 2 (magic 123456)
# ------------------------------------------------------------
SYMBOLS_CONFIG = {}
ASSET_PARAMS = {}
GLOBAL_DIRECTION = "PER_SYMBOL"
CONFIG = {}
MAGIC = 123456  # default
_SYMBOL_GROUPS_SRC = None

config_path_mpn = Path(__file__).parent / "MPN_CONFIG.py"
config_path_fx4s = Path(__file__).parent / "FX4S_CONFIG.py"
config_path_fxcon5 = Path(__file__).parent / "FXCON5.py"
_prefer_mpn = os.environ.get("FX5_DASH_CONFIG", "").strip().lower().startswith("mpn")


def _load_config_file(path, module_name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if _prefer_mpn:
    _config_order = [(config_path_mpn, "mpn_config"),
                     (config_path_fxcon5, "fxcon"),
                     (config_path_fx4s, "fx4s_config")]
else:
    _config_order = [(config_path_fxcon5, "fxcon"),
                     (config_path_mpn, "mpn_config"),
                     (config_path_fx4s, "fx4s_config")]

for _cfg_path, _cfg_name in _config_order:
    if not _cfg_path.exists():
        continue
    try:
        _cfg_mod = _load_config_file(_cfg_path, _cfg_name)
        if _cfg_name == "fxcon":
            SYMBOLS_CONFIG = getattr(_cfg_mod, 'SYMBOLS_CONFIG', {})
            ASSET_PARAMS = getattr(_cfg_mod, 'ASSET_PARAMS', {})
            GLOBAL_DIRECTION = getattr(_cfg_mod, 'GLOBAL_DIRECTION', 'PER_SYMBOL')
            CONFIG = getattr(_cfg_mod, 'CONFIG', {})
            MAGIC = CONFIG.get("magic", 123456)
            _groups_fn = getattr(_cfg_mod, 'get_symbol_groups', None)
            if callable(_groups_fn):
                _SYMBOL_GROUPS_SRC = _groups_fn
            logger.info(f"Loaded FXCON5.py: {len(SYMBOLS_CONFIG)} symbols, magic={MAGIC}")
        elif _cfg_name == "mpn_config":
            CONFIG = getattr(_cfg_mod, 'CONFIG', {})
            # MPN_CONFIG has proper multi-market SYMBOLS_CONFIG (derived from
            # symbols_config + MT5 symbols) — use it instead of forcing forex.
            SYMBOLS_CONFIG = getattr(_cfg_mod, 'SYMBOLS_CONFIG', {}) or {
                sym: {"type": "forex", "direction": "BOTH", "data_source": "mt5"}
                for sym in CONFIG.get("symbols", [])
            }
            ASSET_PARAMS = getattr(_cfg_mod, 'ASSET_PARAMS', {})
            GLOBAL_DIRECTION = getattr(_cfg_mod, 'GLOBAL_DIRECTION', 'PER_SYMBOL')
            MAGIC = CONFIG.get("magic", 123456)
            logger.info(f"Loaded MPN_CONFIG.py: {len(SYMBOLS_CONFIG)} symbols, magic={MAGIC}")
        else:
            CONFIG = getattr(_cfg_mod, 'CONFIG', {})
            SYMBOLS_CONFIG = {sym: {"type": "forex", "direction": "BOTH", "data_source": "mt5"} for sym in CONFIG.get("symbols", [])}
            MAGIC = CONFIG.get("magic", 123456)
            logger.info(f"Loaded FX4S_CONFIG.py: {len(SYMBOLS_CONFIG)} symbols, magic={MAGIC}")
        break
    except Exception as e:
        logger.error(f"Error loading {_cfg_path.name}: {e}")

if not SYMBOLS_CONFIG:
    logger.warning("No config file found. Using fallback symbols.")
    SYMBOLS_CONFIG = {
        "EURUSD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
        "GBPUSD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    }

SYMBOLS = list(SYMBOLS_CONFIG.keys())

# ------------------------------------------------------------
# MT5 Initialization (only if needed)
# ------------------------------------------------------------
MT5_AVAILABLE = False
try:
    import MetaTrader5 as mt5
    if mt5.initialize():
        MT5_AVAILABLE = True
        logger.info("MT5 initialized successfully")
    else:
        # Terminal may not be running yet: use the same credential-aware connector
        # that MPN_EA/FX5_EA use, which can start the terminal and log in.
        logger.warning("Direct MT5 initialization failed; trying mt5_credentials.connect()")
        try:
            from mt5_credentials import connect as _mt5_connect
            MT5_AVAILABLE = bool(_mt5_connect())
            if MT5_AVAILABLE:
                logger.info("MT5 initialized via mt5_credentials.connect()")
        except Exception as exc:
            logger.warning(f"mt5_credentials.connect failed: {exc}")
except Exception as e:
    logger.warning(f"MT5 not available ({e})")

# Drop MT5-sourced symbols the broker does not offer, so the dashboard never shows
# synthetic prices for them. Symbols with data_source="yfinance" (หุ้น/index) are
# NEVER filtered by the broker — a broker without stock CFDs must still show them.
if MT5_AVAILABLE:
    _mt5_symbols = [sym for sym in SYMBOLS
                    if SYMBOLS_CONFIG.get(sym, {}).get("data_source", "mt5") == "mt5"]
    _missing = [sym for sym in _mt5_symbols if mt5.symbol_info(sym) is None]
    if _missing:
        logger.warning("Symbols not offered by this broker, removed: %s", ", ".join(_missing))
    SYMBOLS = [sym for sym in SYMBOLS if sym not in _missing]
    for _sym in _missing:
        SYMBOLS_CONFIG.pop(_sym, None)
    logger.info("%d symbols available for the dashboard", len(SYMBOLS))


_MARKET_LABELS = {
    "TH": "หุ้นไทย (SET)", "US": "หุ้นสหรัฐอเมริกา (US)", "JP": "ญี่ปุ่น (TSE)",
    "HK": "ฮ่องกง (HKEX)", "KR": "เกาหลีใต้ (KRX)", "CN": "จีน (SSE/SZSE)",
    "UK": "อังกฤษ (LSE)", "DE": "เยอรมนี (XETRA)", "FR": "ฝรั่งเศส (Euronext)",
    "NL": "เนเธอร์แลนด์", "CH": "สวิตเซอร์แลนด์", "IN": "อินเดีย (NSE/BSE)",
    "FX": "Forex", "COMMODITY": "Commodities", "CRYPTO": "Cryptocurrency",
    "OTHER": "อื่น ๆ",
}
_SUFFIX_MARKET = (
    (".BK", "TH"), (".T", "JP"), (".HK", "HK"), (".KS", "KR"), (".KQ", "KR"),
    (".SS", "CN"), (".SZ", "CN"), (".L", "UK"), (".DE", "DE"), (".PA", "FR"),
    (".AS", "NL"), (".SW", "CH"), (".NS", "IN"),
)
_INDEX_MARKET = {
    "^N225": "JP", "^HSI": "HK", "^GSPC": "US", "^KS11": "KR", "^KQ11": "KR",
    "^FTSE": "UK", "^FTMC": "UK", "^GDAXI": "DE", "^MDAXI": "DE",
    "^TECDAX": "DE", "^FCHI": "FR", "^N100": "FR", "^NSEI": "IN",
    "^BSESN": "IN", "^NSEBANK": "IN", "^STOXX50E": "OTHER", "DAX": "DE",
}


def _infer_market(sym, cfg):
    """เดาตลาดเมื่อ config ไม่มี metadata (เช่น MPN_CONFIG)"""
    if cfg.get("market"):
        return cfg["market"]
    asset_type = cfg.get("type", "forex")
    if asset_type == "forex":
        return "FX"
    if asset_type == "commodity":
        return "COMMODITY"
    if asset_type == "crypto":
        return "CRYPTO"
    if sym in _INDEX_MARKET:
        return _INDEX_MARKET[sym]
    if sym.startswith("^"):
        return "OTHER"
    for suffix, market in _SUFFIX_MARKET:
        if sym.endswith(suffix):
            return market
    return "US" if asset_type == "stock" else "OTHER"


def build_symbol_groups():
    """จัดกลุ่ม symbol ตามตลาด -> หมวดหมู่หุ้น สำหรับส่งให้ Dashboard"""
    allowed = set(SYMBOLS)
    if callable(_SYMBOL_GROUPS_SRC):
        try:
            return _SYMBOL_GROUPS_SRC(allowed_symbols=allowed)
        except Exception as exc:
            logger.warning(f"get_symbol_groups failed, using flat groups: {exc}")
    groups = {}
    for sym in SYMBOLS:
        cfg = SYMBOLS_CONFIG.get(sym, {}) or {}
        market = _infer_market(sym, cfg)
        asset_type = cfg.get("type", "forex")
        cat_id = cfg.get("category") or asset_type or "other"
        if cfg.get("category_name"):
            cat_name = cfg["category_name"]
        elif asset_type == "index":
            cat_name = "ดัชนี"
        elif asset_type == "stock":
            cat_name = "หุ้น"
        elif asset_type == "forex":
            cat_name = "Forex"
        elif asset_type == "commodity":
            cat_name = "Commodity"
        elif asset_type == "crypto":
            cat_name = "Crypto"
        else:
            cat_name = cat_id
        bucket = groups.setdefault(market, {
            "market": market, "label": _MARKET_LABELS.get(market, market),
            "categories": {}})
        cat = bucket["categories"].setdefault(
            cat_id, {"id": cat_id, "label": cat_name, "symbols": []})
        cat["symbols"].append(sym)
    return [
        {"market": m, "label": b["label"],
         "categories": list(b["categories"].values())}
        for m, b in groups.items()
    ]


SYMBOL_GROUPS = build_symbol_groups()
logger.info("Dashboard symbol groups: %s",
            ", ".join(f"{g['label']}={sum(len(c['symbols']) for c in g['categories'])}"
                      for g in SYMBOL_GROUPS))

# ------------------------------------------------------------
# Yahoo Finance (for stocks/indices)
# ------------------------------------------------------------
try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    YF_AVAILABLE = False
    logger.warning("yfinance not installed, stocks/indices will use synthetic data")

# Timeframe mapping (minutes for synthetic data, and interval strings for yfinance)
TIMEFRAMES = {
    "M1": 1,
    "M5": 5,
    "M15": 15,
    "M30": 30,
    "H1": 60,
    "H4": 240,
    "D1": 1440,
    "W1": 10080,
}

# ------------------------------------------------------------
# Data fetching functions
# ------------------------------------------------------------
def fetch_ohlcv_mt5(symbol, tf_name, bars=100):
    if not MT5_AVAILABLE:
        return None
    tf_map = {
        "M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30, "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1, "W1": mt5.TIMEFRAME_W1, "MN1": mt5.TIMEFRAME_MN1
    }
    tf = tf_map.get(tf_name, mt5.TIMEFRAME_M1)
    rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
    if rates is None or len(rates) == 0:
        return None
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s').apply(lambda x: x.isoformat())
    df = df[['time', 'open', 'high', 'low', 'close']]
    for col in ['open', 'high', 'low', 'close']:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)
    return df.to_dict('records')

def fetch_ohlcv_yfinance(symbol, tf_name, bars=100):
    if not YF_AVAILABLE:
        return None
    interval_map = {
        "M1": "1m", "M5": "5m", "M15": "15m", "M30": "30m",
        "H1": "60m", "H4": "1h", "D1": "1d", "W1": "1wk"
    }
    interval = interval_map.get(tf_name, "1d")
    minutes = TIMEFRAMES.get(tf_name, 60)
    total_minutes = bars * minutes
    if total_minutes <= 1440:
        period = "1d"
    elif total_minutes <= 7200:
        period = "5d"
    elif total_minutes <= 43200:
        period = "1mo"
    elif total_minutes <= 129600:
        period = "3mo"
    else:
        period = "6mo"
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)
        if df.empty:
            return None
        df = df.reset_index()
        # yfinance ใช้คอลัมน์ index เป็น "Date" สำหรับแท่งรายวัน และ "Datetime"
        # สำหรับแท่ง intraday — ต้องรองรับทั้งสองแบบ ไม่งั้น D1/W1 จะดึงไม่ได้
        df.rename(columns={
            'Datetime': 'time', 'Date': 'time',
            'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close'
        }, inplace=True)
        if 'time' not in df.columns:
            return None
        time_series = pd.to_datetime(df['time'], errors='coerce')
        if getattr(time_series.dt, 'tz', None) is not None:
            time_series = time_series.dt.tz_localize(None)
        df['time'] = time_series.apply(lambda x: x.isoformat() if pd.notna(x) else None)
        df = df[['time', 'open', 'high', 'low', 'close']].tail(bars)
        return df.to_dict('records')
    except Exception as e:
        logger.debug(f"{symbol}: {e}")
        return None

def fetch_ohlcv_synthetic(symbol, tf_name, bars=100):
    base = 3300 if 'XAU' in symbol else (150 if 'JPY' in symbol else 1.08)
    seed = (hash(symbol + tf_name) + int(datetime.now().timestamp() // 30)) % 10000
    np.random.seed(seed)
    arr = []
    t = datetime.now()
    minute = TIMEFRAMES.get(tf_name, 5)
    for i in range(bars):
        change = np.random.normal(0, base * 0.002)
        base += change
        t -= timedelta(minutes=minute)
        decimals = 2 if 'JPY' in symbol else (2 if 'XAU' in symbol else 5)
        arr.append({
            'time': t.isoformat(),
            'open': round(base - change*0.3, decimals),
            'high': round(base + abs(change)*0.5, decimals),
            'low': round(base - abs(change)*0.5, decimals),
            'close': round(base, decimals)
        })
    return arr[::-1]

_missing_logged: set = set()

def fetch_ohlcv(symbol, tf_name, bars=100):
    """คืน OHLCV จริงเท่านั้น คืน [] เมื่อดึงไม่ได้ (ไม่สร้างข้อมูลสังเคราะห์)
    เดิม fallback ไป synthetic ทำให้ dashboard แสดงราคาปลอมของ symbol ที่ broker ไม่มี"""
    cfg = SYMBOLS_CONFIG.get(symbol, {"data_source": "mt5"})
    source = cfg.get("data_source", "mt5")
    if source == "mt5":
        data = fetch_ohlcv_mt5(symbol, tf_name, bars)
        if data:
            return data
        if symbol not in _missing_logged:
            logger.warning(f"No MT5 data for {symbol}; dashboard will show it as unavailable")
            _missing_logged.add(symbol)
        return []
    if source == "yfinance":
        data = fetch_ohlcv_yfinance(symbol, tf_name, bars)
        if data:
            return data
        if symbol not in _missing_logged:
            logger.warning(f"No yfinance data for {symbol}; dashboard will show it as unavailable")
            _missing_logged.add(symbol)
        return []
    # source == "synthetic" เท่านั้นที่สร้างข้อมูลจำลองโดยเจตนา
    return fetch_ohlcv_synthetic(symbol, tf_name, bars)

# ------------------------------------------------------------
# Indicator calculations (RSI, MACD)
# ------------------------------------------------------------
def compute_rsi(close, period=14):
    if len(close) < period + 1:
        return [50] * len(close)
    delta = np.diff(close)
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)
    avg_gain = np.convolve(gain, np.ones(period) / period, mode='valid')
    avg_loss = np.convolve(loss, np.ones(period) / period, mode='valid')
    rs = avg_gain / (avg_loss + 1e-10)
    rsi = 100 - (100 / (1 + rs))
    rsi_full = np.full(len(close), 50.0)
    rsi_full[period:] = rsi
    return rsi_full.tolist()

def compute_macd(close, fast=12, slow=26, signal=9):
    close_arr = np.array(close)
    ema_fast = pd.Series(close_arr).ewm(span=fast, adjust=False).mean()
    ema_slow = pd.Series(close_arr).ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    macd_signal = macd_line.ewm(span=signal, adjust=False).mean()
    macd_hist = macd_line - macd_signal
    return macd_line.tolist(), macd_signal.tolist(), macd_hist.tolist()

# ------------------------------------------------------------
# Positions & Account info (MT5)
# ------------------------------------------------------------
def get_positions():
    if not MT5_AVAILABLE:
        return []
    positions = mt5.positions_get()
    if positions is None:
        return []
    return [{
        "symbol": p.symbol,
        "type": "BUY" if p.type == 0 else "SELL",
        "volume": p.volume,
        "price_open": p.price_open,
        "price_current": p.price_current,
        "profit": round(p.profit, 2),
        "time": datetime.fromtimestamp(p.time).strftime('%H:%M')
    } for p in positions if p.magic == MAGIC]

def get_account_info():
    if not MT5_AVAILABLE:
        return {"balance": 10000, "equity": 10000, "profit": 0, "margin": 0, "free_margin": 10000, "leverage": 100}
    acc = mt5.account_info()
    if acc is None:
        return {"balance": 0, "equity": 0, "profit": 0, "margin": 0, "free_margin": 0, "leverage": 0}
    return {
        "login": acc.login,
        "server": acc.server,
        "currency": acc.currency,
        "name": acc.name,
        "balance": round(acc.balance, 2),
        "equity": round(acc.equity, 2),
        "profit": round(acc.profit, 2),
        "margin": round(acc.margin, 2),
        "free_margin": round(acc.margin_free, 2),
        "leverage": acc.leverage
    }

# ------------------------------------------------------------
# Harmonic3 PRO Integration
# ------------------------------------------------------------
harmonic_signals_cache = {}
harmonic_last_update = 0
harmonic = None

if HARMONIC_AVAILABLE:
    try:
        harmonic = Harmonic3PRO()
        logger.info("Harmonic3 PRO instance created")
    except Exception as e:
        logger.error(f"Failed to create Harmonic3PRO instance: {e}")
        harmonic = None

async def update_harmonic_signals():
    """Periodically analyze all symbols with Harmonic3 PRO and update cache"""
    global harmonic_signals_cache, harmonic_last_update
    if harmonic is None:
        logger.warning("Harmonic3 PRO not available, skipping updates")
        return

    while True:
        try:
            # วิเคราะห์เฉพาะ symbol ที่มี client subscribe อยู่ (ไม่ยิง yfinance
            # ทั้ง watchlist หลายร้อยตัวทุก 10 วินาที — กัน rate limit/ค้าง)
            active_symbols = {
                sub.get("symbol") for sub in subscriptions.values()
                if isinstance(sub, dict) and sub.get("symbol")
            }
            if not active_symbols:
                await asyncio.sleep(5)
                continue
            new_cache = dict(harmonic_signals_cache)
            for symbol in active_symbols:
                # Use M15 timeframe for harmonic analysis (can be adjusted)
                ohlcv_data = fetch_ohlcv(symbol, "M15", 200)
                if ohlcv_data is None or len(ohlcv_data) < 20:
                    continue

                # Convert to DataFrame with datetime index
                df = pd.DataFrame(ohlcv_data)
                df['time'] = pd.to_datetime(df['time'])
                df.set_index('time', inplace=True)
                df = df[['open', 'high', 'low', 'close']]

                # Run Harmonic3 PRO analysis
                try:
                    result = harmonic.analyze(df)
                    # Extract relevant fields
                    new_cache[symbol] = {
                        'signal': result.get('signal', 0),
                        'confidence': result.get('confidence', 0),
                        'pattern_name': result.get('pattern_name'),
                        'pattern_score': result.get('pattern_score', 0),
                        'pattern_bullish': result.get('pattern_bullish', False),
                        'prz_high': result.get('prz_high', 0.0),
                        'prz_low': result.get('prz_low', 0.0),
                        'D_level': result.get('D_level', 0.0),
                        'entry_flags': result.get('entry_flags', {}),
                        'entry_count': result.get('entry_count', 0),
                        'stop_loss': result.get('stop_loss'),
                        'take_profit': result.get('take_profit'),
                        'current_price': result.get('current_price'),
                        'r_ab': result.get('r_ab', 0.0),
                        'r_bc': result.get('r_bc', 0.0),
                    }
                except Exception as e:
                    logger.error(f"Harmonic analysis error for {symbol}: {e}")
                    # keep previous data if any, or skip
                    if symbol in harmonic_signals_cache:
                        new_cache[symbol] = harmonic_signals_cache[symbol]
                    continue

            harmonic_signals_cache = new_cache
            harmonic_last_update = datetime.now().timestamp()
            if new_cache:
                logger.info(f"Harmonic signals updated for {len(new_cache)} symbols")
        except Exception as e:
            logger.error(f"update_harmonic_signals error: {e}")
        await asyncio.sleep(10)  # update every 10 seconds

# ------------------------------------------------------------
# WebSocket Server
# ------------------------------------------------------------
# Ports configurable via env (default 9106/9182 = local install).
# Docker MPN stack ใช้ 9006/8782 อยู่ — install นี้ต้องไม่ชน
DATA_PORT = int(os.environ.get("MPN_WS_DATA_PORT", "9106"))
CMD_PORT = int(os.environ.get("MPN_WS_CMD_PORT", "9182"))
clients = set()
cmd_clients = set()
subscriptions = {}
chart_tasks = {}

async def send_config(ws):
    config_msg = json.dumps({
        "type": "config",
        "symbols": SYMBOLS,
        # จัดกลุ่มตามตลาด -> หมวดหมู่หุ้น (Dashboard ใช้สร้าง optgroup)
        "symbol_groups": SYMBOL_GROUPS,
    })
    await ws.send(config_msg)
    logger.info(f"Sent config to {ws.remote_address} ({len(SYMBOLS)} symbols, "
                f"{len(SYMBOL_GROUPS)} markets)")

async def broadcast_state():
    """Broadcast bot state including Harmonic3 PRO signals to all connected data clients"""
    state_path = Path(__file__).parent / "bot_states" / f"mpn_state_{MAGIC}.json"
    while True:
        if not clients:
            await asyncio.sleep(5)
            continue
        state_data = None
        try:
            if state_path.exists():
                with open(state_path, 'r') as f:
                    state_data = json.load(f)
        except Exception as e:
            logger.debug(f"Could not read state file: {e}")
        positions = get_positions()
        account = get_account_info()

        # Build state
        if state_data:
            state = {
                "current_score": state_data.get("current_score", 0),
                "last_signals": state_data.get("last_signals", [])[:10],
                "positions": state_data.get("positions", positions),
                "account": account,
                "history": state_data.get("last_patterns", []),
                "bot_running": state_data.get("bot_running", True),
                "timestamp": state_data.get("timestamp", ""),
                "harmonic_signals": harmonic_signals_cache  # Add harmonic signals
            }
        else:
            state = {
                "current_score": 0,
                "last_signals": [],
                "positions": positions,
                "account": account,
                "history": [],
                "bot_running": False,
                "timestamp": datetime.now().isoformat(),
                "harmonic_signals": harmonic_signals_cache
            }

        # ====== CONVERT TO JSON-SERIALIZABLE (fix for numpy/pandas types) ======
        state = make_serializable(state)

        msg = json.dumps({"type": "state", "data": state})
        dead = []
        for ws in clients:
            try:
                await ws.send(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            clients.discard(ws)
            if ws in subscriptions:
                del subscriptions[ws]
            if ws in chart_tasks:
                chart_tasks[ws].cancel()
                del chart_tasks[ws]
        if clients:
            logger.info(f"Broadcasted state to {len(clients)} clients")
        await asyncio.sleep(2)

async def send_chart_data(ws, symbol, timeframe):
    try:
        while ws in clients and ws in subscriptions and subscriptions.get(ws, {}).get("symbol") == symbol and subscriptions.get(ws, {}).get("timeframe") == timeframe:
            ohlcv = fetch_ohlcv(symbol, timeframe, 100)
            if ohlcv:
                close_prices = [c['close'] for c in ohlcv]
                rsi = compute_rsi(close_prices)
                macd_line, macd_signal, macd_hist = compute_macd(close_prices)
                times_sec = []
                for c in ohlcv:
                    dt = datetime.fromisoformat(c['time'])
                    times_sec.append(int(dt.timestamp()))
                chart_msg = json.dumps({
                    "type": "chart",
                    "data": {
                        "symbol": symbol,
                        "timeframe": timeframe,
                        "ohlcv": [[c['open'], c['high'], c['low'], c['close']] for c in ohlcv],
                        "rsi": rsi,
                        "macd_line": macd_line,
                        "macd_signal": macd_signal,
                        "macd_hist": macd_hist,
                        "times": times_sec
                    }
                })
                try:
                    await ws.send(chart_msg)
                except:
                    break
            await asyncio.sleep(5)  # refresh every 5 seconds
    except asyncio.CancelledError:
        pass
    except Exception as e:
        logger.error(f"Chart task error for {symbol} {timeframe}: {e}")
    finally:
        if ws in chart_tasks and chart_tasks[ws] == asyncio.current_task():
            chart_tasks.pop(ws, None)

async def handler(ws):
    logger.info(f"Client connected: {ws.remote_address}")
    clients.add(ws)
    await send_config(ws)
    try:
        async for message in ws:
            try:
                data = json.loads(message)
                if data.get("action") == "subscribe":
                    symbol = data.get("symbol")
                    tf = data.get("timeframe")
                    if symbol and tf in TIMEFRAMES:
                        if ws in chart_tasks:
                            chart_tasks[ws].cancel()
                        subscriptions[ws] = {"symbol": symbol, "timeframe": tf}
                        task = asyncio.create_task(send_chart_data(ws, symbol, tf))
                        chart_tasks[ws] = task
                        logger.info(f"Client {ws.remote_address} subscribed to {symbol} {tf}")
                elif data.get("action") == "set_enable_new_orders":
                    cmd_val = data.get("value", True)
                    cmd_file = Path(__file__).parent / "bot_states" / f"mpn_command_{MAGIC}.json"
                    cmd_file.parent.mkdir(parents=True, exist_ok=True)
                    cmd_payload = {"action": "set_enable_new_orders", "value": cmd_val}
                    try:
                        with open(cmd_file, 'w') as f:
                            json.dump(cmd_payload, f)
                        logger.info(f"Command written to {cmd_file}")
                    except Exception as e:
                        logger.error(f"Failed to write command file: {e}")
                    for cws in cmd_clients:
                        try:
                            await cws.send(json.dumps({"action": "set_enable_new_orders", "value": cmd_val}))
                        except:
                            pass
            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON from {ws.remote_address}")
            except Exception as e:
                logger.error(f"Error handling message: {e}")
    except websockets.exceptions.ConnectionClosedOK:
        logger.info(f"Client {ws.remote_address} disconnected normally")
    except Exception as e:
        logger.error(f"Unexpected error with {ws.remote_address}: {e}")
    finally:
        clients.discard(ws)
        if ws in subscriptions:
            del subscriptions[ws]
        if ws in chart_tasks:
            chart_tasks[ws].cancel()
            del chart_tasks[ws]
        logger.info(f"Client disconnected: {ws.remote_address}")

async def cmd_handler(ws):
    cmd_clients.add(ws)
    try:
        async for _ in ws:
            pass
    except:
        pass
    finally:
        cmd_clients.discard(ws)

def custom_exception_handler(loop, context):
    if 'exception' in context and isinstance(context['exception'], websockets.exceptions.InvalidMessage):
        logger.warning(f"Non-WebSocket client attempted connection: {context.get('message', '')}")
        return
    loop.default_exception_handler(context)

async def main():
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(custom_exception_handler)
    logger.info(f"Starting Multi-Market Dashboard Server on ports {DATA_PORT} (data) and {CMD_PORT} (command)")
    logger.info(f"Loaded {len(SYMBOLS)} symbols: {SYMBOLS[:5]}...")
    # Start harmonic updater if available
    if harmonic is not None:
        asyncio.create_task(update_harmonic_signals())
    async with websockets.serve(handler, "0.0.0.0", DATA_PORT, ping_interval=20, ping_timeout=20):
        async with websockets.serve(cmd_handler, "0.0.0.0", CMD_PORT, ping_interval=20, ping_timeout=20):
            await broadcast_state()

if __name__ == "__main__":
    asyncio.run(main())