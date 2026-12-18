# FX5.py - Full Multi-Market Integration (Forex, Stocks, Indices, Commodities)
# Supports MT5 (forex/commodities) and Yahoo Finance (stocks/indices)
# Direction control (BUY_ONLY/SELL_ONLY/BOTH) per symbol or globally
# Includes all original features: Legacy SMC, DiffEq, Quantum, Technical Analyzer, Advanced Scanner
# FIXED: Added missing spread_ok() function

import math
import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import time
import sys
import json
import os
import yfinance as yf
from pathlib import Path
from datetime import datetime, time as dt_time, timezone
from typing import Dict, Any, Tuple, List, Optional

# ========== MATH LIBRARIES ==========
from scipy.fft import fft, fftfreq
from scipy import signal as scipy_signal

# ========== KALMAN (optional) ==========
try:
    from pykalman import KalmanFilter
    KALMAN_AVAILABLE = True
except ImportError:
    KALMAN_AVAILABLE = False
    print("⚠️ pykalman not installed. Install with: pip install pykalman")

# ========== ADVANCED ENGINES ==========
try:
    from diffEq_forex import DiffEqForexEngine
    DIFFEQ_AVAILABLE = True
except ImportError:
    DIFFEQ_AVAILABLE = False
    print("⚠️ diffEq_forex not found. DiffEq signals disabled.")

try:
    from quantum_forex_engine import QuantumForexEngine
    QUANTUM_AVAILABLE = True
except ImportError:
    QUANTUM_AVAILABLE = False
    print("⚠️ quantum_forex_engine not found. Quantum signals disabled.")

try:
    from quantum_all_indicators import QuantumAllIndicators
    QUANTUM_ALL_AVAILABLE = True
except ImportError:
    QUANTUM_ALL_AVAILABLE = False
    print("⚠️ quantum_all_indicators not found. QuantumAllIndicators disabled.")

try:
    from OnChainDataFetcher import OnChainDataFetcher
    ONCHAIN_AVAILABLE = True
except ImportError:
    ONCHAIN_AVAILABLE = False
    print("⚠️ OnChainDataFetcher not found. On-chain signals disabled.")

try:
    from technical_analyzer import TechnicalAnalyzer
    TECHNICAL_AVAILABLE = True
except ImportError:
    TECHNICAL_AVAILABLE = False
    print("⚠️ technical_analyzer not found. Technical analysis disabled.")

try:
    import candlestick_scanner5 as cs
    SCANNER_AVAILABLE = True
except ImportError:
    SCANNER_AVAILABLE = False
    print("⚠️ candlestick_scanner5 not found. Advanced candlestick scanner disabled.")

# ========== DEBUGDIFF RESEARCH STACK (de_core / cost_model / global_scan) ==========
# ผ่าน validation suite 16/16 (Debugdiff/test_de_core_validation.py)
# ดู Debugdiff/de_adapter.py สำหรับรายละเอียดการเชื่อม
try:
    from Debugdiff.de_adapter import (
        DECoreEngine, CostGate, GlobalScanner,
        diagnose_engines, availability_report,
        DE_CORE_AVAILABLE, COST_MODEL_AVAILABLE, GLOBAL_SCAN_AVAILABLE,
    )
    DE_ADAPTER_AVAILABLE = True
    _avail = availability_report()
    print(f"✅ Loaded Debugdiff stack: de_core={_avail['de_core']} "
          f"cost_model={_avail['cost_model']} global_scan={_avail['global_scan']}")
except ImportError:
    try:
        from de_adapter import (
            DECoreEngine, CostGate, GlobalScanner,
            diagnose_engines, availability_report,
            DE_CORE_AVAILABLE, COST_MODEL_AVAILABLE, GLOBAL_SCAN_AVAILABLE,
        )
        DE_ADAPTER_AVAILABLE = True
        _avail = availability_report()
        print(f"✅ Loaded Debugdiff stack: de_core={_avail['de_core']} "
              f"cost_model={_avail['cost_model']} global_scan={_avail['global_scan']}")
    except ImportError:
        DE_ADAPTER_AVAILABLE = False
        DE_CORE_AVAILABLE = COST_MODEL_AVAILABLE = GLOBAL_SCAN_AVAILABLE = False
        print("⚠️ Debugdiff stack not found. DE/Cost/GlobalScan signals disabled.")

# ========== LOAD CONFIGURATION ==========
# ลำดับความสำคัญ: FXCON5.py (เดิม) -> MPN_CONFIG.py (ใหม่) -> error
# [DEBUG MODE] สลับกลับมาใช้ FXCON5 เป็น source of truth ชั่วคราว
# MPN_CONFIG เก็บไว้เป็น fallback
CONFIG_SOURCE = None
try:
    from FXCON5 import (CONFIG, SYMBOLS_CONFIG, ASSET_PARAMS,
                        GLOBAL_DIRECTION)
    CONFIG_SOURCE = "FXCON5.py"
    print(f"✅ Loaded FXCON5.py (Multi-Market Config) — "
          f"{len(SYMBOLS_CONFIG)} symbols, magic={CONFIG.get('magic')}")
    SCALPER_TIMEFRAMES = {}
    SCORING_CONFIG = {}
except ImportError as e_fx:
    try:
        from MPN_CONFIG import (CONFIG, SYMBOLS_CONFIG, ASSET_PARAMS,
                                GLOBAL_DIRECTION, SCALPER_TIMEFRAMES,
                                SCORING_CONFIG)
        CONFIG_SOURCE = "MPN_CONFIG.py"
        print(f"✅ Loaded MPN_CONFIG.py (fallback) — "
              f"{len(SYMBOLS_CONFIG)} symbols, magic={CONFIG.get('magic')}")
    except ImportError as e_mpn:
        print("❌ ไม่พบไฟล์ config ทั้ง FXCON5.py และ MPN_CONFIG.py!")
        print(f"   FXCON5    : {e_fx}")
        print(f"   MPN_CONFIG: {e_mpn}")
        sys.exit(1)

# ========== VIHOKAI SYMBOL DATABASE (master multi-market universe) ==========
# โหลด symbols_master.json (285 symbols / 13 ตลาด) แล้ว merge เข้า SYMBOLS_CONFIG
# แบบไม่ทับของเดิมใน FXCON5.py — เพิ่มตลาดที่ FXCON5 ยังไม่มี
# (KR/CN/UK/DE/FR/IN + commodity/crypto เพิ่มเติม)
# ลำดับค้นหาไฟล์:
#   1) ./symbols_master.json                       (ข้าง FX5.py)
#   2) ./VihokAI_Symbol_Database v1.0/symbols_master.json
#   3) ./backend/app/data/symbols_master.json      (โครง backend)
SYMBOL_DB_AVAILABLE = False
SYMBOL_DB_PATH = None
SYMBOL_DB_META = {}

# ตลาดที่ใช้ MT5 เป็น data source (ที่เหลือใช้ yfinance)
_MT5_MARKETS = {"FX", "COMMODITY", "CRYPTO"}

def _find_symbol_db() -> Optional[Path]:
    """หาไฟล์ symbols_master.json จากตำแหน่งที่เป็นไปได้"""
    try:
        base = Path(__file__).parent
    except NameError:
        base = Path.cwd()
    candidates = [
        base / "symbols_master.json",
        base / "VihokAI_Symbol_Database v1.0" / "symbols_master.json",
        base / "backend" / "app" / "data" / "symbols_master.json",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None

def sync_symbols_from_master(symbols_config: Optional[Dict[str, Any]] = None,
                             verbose: bool = True) -> int:
    """
    โหลด master database และ merge เข้า SYMBOLS_CONFIG (ไม่ทับของเดิม)

    Returns: จำนวน symbol ที่เพิ่มใหม่
    """
    global SYMBOL_DB_AVAILABLE, SYMBOL_DB_PATH, SYMBOL_DB_META

    target = symbols_config if symbols_config is not None else SYMBOLS_CONFIG
    db_path = _find_symbol_db()
    if db_path is None:
        if verbose:
            print("ℹ️  symbols_master.json not found — ใช้ลิสต์จาก config เท่านั้น")
        return 0

    try:
        master = json.loads(db_path.read_text(encoding="utf-8"))
    except Exception as e:
        if verbose:
            print(f"⚠️ อ่าน symbols_master.json ไม่ได้: {e}")
        return 0

    markets = master.get("markets", {}) or {}
    added = 0
    tagged = 0
    for mcode, mkt in markets.items():
        if not isinstance(mkt, dict):
            continue
        default_source = "mt5" if mcode in _MT5_MARKETS else "yfinance"
        for sym in mkt.get("symbols", []) or []:
            if not isinstance(sym, dict):
                continue
            code = sym.get("code")
            if not isinstance(code, str) or not code:
                continue
            if code in target:
                # Symbol already came from FXCON5.py, which does not carry a
                # "market" key. Backfill it from the master DB so that
                # get_symbol_db_summary() does not report it as UNKNOWN.
                existing = target[code]
                if isinstance(existing, dict) and not existing.get("market"):
                    existing["market"] = mcode
                    tagged += 1
                continue
            target[code] = {
                "type": sym.get("type", "stock"),
                "direction": sym.get("direction", "BOTH"),
                "data_source": sym.get("data_source", default_source),
                "market": mcode,
                "name": sym.get("name", code),
                "sector": sym.get("sector", ""),
            }
            added += 1

    SYMBOL_DB_AVAILABLE = True
    SYMBOL_DB_PATH = str(db_path)
    SYMBOL_DB_META = master.get("meta", {}) or {}

    if verbose:
        print(f"✅ Symbol DB synced — {db_path.name}: +{added} new, "
              f"{tagged} market-tagged "
              f"(total {len(target)} symbols, {len(markets)} markets)")
    return added

def get_symbol_db_summary() -> Dict[str, Any]:
    """สรุปจำนวน symbol แยกตามตลาด (ใช้กับ API/dashboard)"""
    counts: Dict[str, int] = {}
    for cfg in SYMBOLS_CONFIG.values():
        mk = cfg.get("market", "UNKNOWN")
        counts[mk] = counts.get(mk, 0) + 1
    return {
        "source": SYMBOL_DB_PATH,
        "meta": SYMBOL_DB_META,
        "total": len(SYMBOLS_CONFIG),
        "by_market": counts,
    }

# merge master DB เข้า SYMBOLS_CONFIG ทันทีตอน import
if CONFIG.get("use_symbol_db", True):
    sync_symbols_from_master(verbose=CONFIG.get("symbol_db_verbose", True))
else:
    print("ℹ️  use_symbol_db=False — ใช้เฉพาะลิสต์ใน config")

# ========== REALTIME MOST ACTIVE SCANNER (VALUE + VOLUME) ==========
# AI ตรวจจับหุ้น Most Active รายวันเอง - แทนการยึดลิสต์คงที่ใน FXCON5
# โหมด "-- Most Active VALUE + VOLUME" - ไฟล์: most_active_scanner.py
MOST_ACTIVE_SCANNER_AVAILABLE = False
try:
    import most_active_scanner as mas
    MOST_ACTIVE_SCANNER_AVAILABLE = True
except ImportError:
    print("⚠️ most_active_scanner not found. Realtime Most Active detection disabled.")

# ========== MPN.py (MarketPulse Nexus / SmartMoneyEA) ==========
# MPN.py = SMC engine (BOS/CHOCH/MSS/FVG/OB/Liquidity/Fib/VWAP/POC)
#          + WeightedStrategy30Candle + Candlestick Scanner
# ใช้เป็น signal source เสริมใน FX5 (เหมือน MPN_EA.py)
MPN_AVAILABLE = False
SmartMoneyEA = None
try:
    from MPN import SmartMoneyEA
    MPN_AVAILABLE = True
    print("✅ Loaded MPN.py (SmartMoneyEA — SMC + Weighted30Candle)")
except ImportError as e_mpn_mod:
    print(f"⚠️ MPN.py not found ({e_mpn_mod}). SMC/Weighted signals disabled.")

# เติม ASSET_PARAMS / GLOBAL_DIRECTION ถ้า config ที่โหลดมาไม่มี
if not ASSET_PARAMS:
    ASSET_PARAMS = {
        "forex": {"min_sl_pips": 15, "point_multiplier": 10,
                  "lot_step": 0.01, "min_lot": 0.01},
        "stock": {"min_sl_points": 0.50, "lot_step": 100, "min_shares": 100},
        "index": {"min_sl_points": 5.0, "lot_step": 1, "min_contracts": 1},
        "commodity": {"min_sl_pips": 250, "point_multiplier": 10,
                      "lot_step": 0.01, "min_lot": 0.01},
        "crypto": {"min_sl_points": 50.0, "lot_step": 0.001, "min_lot": 0.001},
    }
    print("ℹ️  ASSET_PARAMS ไม่มีใน config — ใช้ค่า default")
if not GLOBAL_DIRECTION:
    GLOBAL_DIRECTION = "PER_SYMBOL"

# ========== GLOBALS ==========
MAGIC = CONFIG.get("magic", 654321)
last_trade_time = {}
last_stale_warning = {}
last_cmd_time = 0
last_patterns = []

# Session times (default London/NY)
LONDON_START = dt_time(7,0)
LONDON_END = dt_time(16,0)
NY_START = dt_time(12,0)
NY_END = dt_time(21,0)
if CONFIG.get("session_filter", False):
    try:
        LONDON_START = datetime.strptime(CONFIG["london_start"], "%H:%M").time()
        LONDON_END   = datetime.strptime(CONFIG["london_end"], "%H:%M").time()
        NY_START     = datetime.strptime(CONFIG["ny_start"], "%H:%M").time()
        NY_END       = datetime.strptime(CONFIG["ny_end"], "%H:%M").time()
    except Exception as e:
        print(f"⚠️ Session time error: {e}")

# State / Command files
try:
    STATE_DIR = Path(__file__).parent / "bot_states" if "__file__" in globals() else Path.cwd() / "bot_states"
except NameError:
    STATE_DIR = Path.cwd() / "bot_states"
STATE_DIR.mkdir(parents=True, exist_ok=True)
STATE_FILE = str(STATE_DIR / f"iquant_v3_state_{MAGIC}.json")
COMMAND_FILE = str(STATE_DIR / f"iquant_v3_command_{MAGIC}.json")

# ========== MULTI-MARKET UTILITY FUNCTIONS ==========
def get_asset_config(symbol: str) -> Dict[str, Any]:
    """Return asset configuration (type, direction, data_source)"""
    return SYMBOLS_CONFIG.get(symbol, {"type": "forex", "direction": "BOTH", "data_source": "mt5"})

def get_asset_params(symbol: str) -> Dict[str, Any]:
    """Return parameters specific to asset type"""
    asset_type = get_asset_config(symbol)["type"]
    return ASSET_PARAMS.get(asset_type, ASSET_PARAMS["forex"])

def is_direction_allowed(symbol: str, direction: str) -> bool:
    """
    Check if trading direction is allowed for the symbol.
    direction: 'BUY' or 'SELL'
    """
    if GLOBAL_DIRECTION == "BUY_ONLY":
        return direction == "BUY"
    if GLOBAL_DIRECTION == "SELL_ONLY":
        return direction == "SELL"
    if GLOBAL_DIRECTION == "BOTH":
        return True
    # PER_SYMBOL
    cfg = get_asset_config(symbol)
    allowed = cfg.get("direction", "BOTH")
    if allowed == "BUY_ONLY":
        return direction == "BUY"
    if allowed == "SELL_ONLY":
        return direction == "SELL"
    return True  # BOTH

def get_min_sl_distance(symbol: str, atr_val: float, info=None) -> float:
    """Return minimum SL distance in price units"""
    params = get_asset_params(symbol)
    asset_type = get_asset_config(symbol)["type"]
    
    if asset_type in ("forex", "commodity"):
        min_pips = params.get("min_sl_pips", 15)
        point = info.point if info else 0.0001
        if "JPY" in symbol and point < 0.001:
            return min_pips * point * 100
        else:
            return min_pips * point * 10
    else:  # stock / index / crypto
        min_points = params.get("min_sl_points", 0.50)
        return max(atr_val * 1.5, min_points)

def normalize_volume(symbol: str, requested_volume: float, price: float, sl: float) -> float:
    """Return normalized volume (lots for forex, shares for stocks)"""
    cfg = get_asset_config(symbol)
    params = get_asset_params(symbol)
    
    if cfg["type"] in ("forex", "commodity", "crypto"):
        # MT5 forex/commodity logic
        info = mt5.symbol_info(symbol)
        if info:
            fixed_lot = max(params.get("min_lot", 0.01), min(requested_volume, info.volume_max))
            step = info.volume_step
            return round(fixed_lot / step) * step
        return requested_volume
    elif cfg["type"] == "stock":
        step = params.get("lot_step", 100)
        min_vol = params.get("min_shares", 100)
        vol = max(min_vol, requested_volume)
        return round(vol / step) * step
    else:  # index
        step = params.get("lot_step", 1)
        min_vol = params.get("min_contracts", 1)
        vol = max(min_vol, requested_volume)
        return round(vol / step) * step

# ========== YFINANCE DATA FETCHER ==========
def fetch_ohlcv_yfinance(symbol: str, interval: str = '1m', period: str = '5d') -> pd.DataFrame:
    """Fetch OHLCV data from Yahoo Finance"""
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)
        if df.empty:
            return None
        df.rename(columns={
            'Open': 'open', 'High': 'high', 'Low': 'low',
            'Close': 'close', 'Volume': 'volume'
        }, inplace=True)
        df['tick_volume'] = df['volume'].fillna(0).astype(int)
        df.index = pd.to_datetime(df.index).tz_localize(None)
        return df
    except Exception as e:
        print(f"⚠️ yfinance error for {symbol}: {e}")
        return None

def fetch_multi_tf_universal(symbol: str):
    """Fetch multi-timeframe data based on data_source"""
    cfg = get_asset_config(symbol)
    source = cfg.get("data_source", "mt5")
    
    if source == "mt5":
        # MT5 original code
        rates_m15 = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, 200)
        rates_m5  = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 0, 200)
        rates_m1  = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 0, 300)
        if any(x is None for x in [rates_m15, rates_m5, rates_m1]):
            return None, None, None
        df_m15 = pd.DataFrame(rates_m15)
        df_m5  = pd.DataFrame(rates_m5)
        df_m1  = pd.DataFrame(rates_m1)
        for df in [df_m15, df_m5, df_m1]:
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df.set_index('time', inplace=True)
            df['tick_volume'] = df['tick_volume'].astype(float)
        return df_m15, df_m5, df_m1
    
    elif source == "yfinance":
        df_m1  = fetch_ohlcv_yfinance(symbol, interval='1m', period='2d')
        df_m5  = fetch_ohlcv_yfinance(symbol, interval='5m', period='5d')
        df_m15 = fetch_ohlcv_yfinance(symbol, interval='15m', period='10d')
        if df_m1 is None or len(df_m1) < 30:
            return None, None, None
        return df_m15, df_m5, df_m1
    
    else:
        return None, None, None

# ========== TRADING SESSION CHECK ==========
def is_trading_session():
    if not CONFIG.get("session_filter", False):
        return True
    now_utc = datetime.now(timezone.utc).time()
    return (now_utc >= LONDON_START and now_utc <= LONDON_END) or (now_utc >= NY_START and now_utc <= NY_END)

# ========== MT5 HELPER FUNCTIONS (original, but adjusted for multi-market) ==========
def get_filling_mode(symbol):
    info = mt5.symbol_info(symbol)
    if not info:
        return mt5.ORDER_FILLING_IOC
    mode = info.filling_mode
    if mode & 1:
        return mt5.ORDER_FILLING_FOK
    if mode & 2:
        return mt5.ORDER_FILLING_IOC
    return mt5.ORDER_FILLING_RETURN

def spread_ok(symbol, max_points, atr=None):
    """Check if spread is acceptable for trading (MT5 only)"""
    tick = mt5.symbol_info_tick(symbol)
    info = mt5.symbol_info(symbol)
    if not tick or not info:
        return False
    spread = tick.ask - tick.bid
    spread_pts = spread / info.point
    ratio = spread / atr if atr and atr > 0 else 0
    if CONFIG.get("debug", False):
        print(f"🔎 {symbol}: spread={spread:.6f} pts={spread_pts:.1f} atr={atr:.6f} ratio={ratio:.2f}")
    if spread_pts > max_points:
        return False
    if atr and atr > 0 and ratio > CONFIG.get("max_spread_atr_ratio", 0.8):
        return False
    return True

def adjust_sl_distance(entry, sl, bullish, atr_val, info, symbol):
    min_dist = get_min_sl_distance(symbol, atr_val, info)
    if bullish:
        if entry - sl < min_dist:
            sl = entry - min_dist
    else:
        if sl - entry < min_dist:
            sl = entry + min_dist
    return round(sl, info.digits if info else 5)

def adjust_tp_distance(entry, tp, bullish, info, min_pips):
    point = info.point
    symbol = info.name
    if "JPY" in symbol and point < 0.001:
        pip_distance = min_pips * point * 100
    elif symbol == "XAUUSD":
        pip_distance = min_pips * point * 10
    else:
        pip_distance = min_pips * point * 10
    if bullish:
        if tp - entry < pip_distance:
            tp = entry + pip_distance
    else:
        if entry - tp < pip_distance:
            tp = entry - pip_distance
    return round(tp, info.digits)

def has_sufficient_margin(symbol, side, lot, required_margin_percent=0.8):
    # Only relevant for MT5 symbols
    account = mt5.account_info()
    if not account:
        return True
    free_margin = account.margin_free
    if free_margin <= 0:
        print(f"⚠️ Free margin zero/negative ({free_margin:.2f})")
        return False
    info = mt5.symbol_info(symbol)
    if not info:
        return False
    tick = mt5.symbol_info_tick(symbol)
    if not tick:
        return False
    price = tick.ask if side == "BUY" else tick.bid
    order_type = mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL
    margin = mt5.order_calc_margin(order_type, symbol, lot, price)
    if margin is None or margin <= 0:
        margin = (lot * info.trade_contract_size * price) / account.leverage
    needed = margin * 1.1
    if free_margin < needed:
        print(f"💰 Insufficient margin: free={free_margin:.2f} < needed={needed:.2f}")
        return False
    return True

def send_market_order(symbol, side, sl, tp, volume, magic, atr_val, dev=20):
    cfg = get_asset_config(symbol)
    # If not MT5, we simulate (or could integrate other broker APIs)
    if cfg["data_source"] != "mt5":
        print(f"⚠️ {symbol}: Order simulation for {side} {volume} units @ SL={sl} TP={tp}")
        # In production, replace with actual broker API call (e.g., Interactive Brokers)
        return True  # Simulated success
    
    # Original MT5 order sending
    info = mt5.symbol_info(symbol)
    if not info or info.trade_mode != mt5.SYMBOL_TRADE_MODE_FULL:
        return False
    tick = mt5.symbol_info_tick(symbol)
    if not tick or atr_val is None or atr_val <= 0:
        return False
    price = tick.ask if side == "BUY" else tick.bid
    order_type = mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL

    sl = adjust_sl_distance(price, sl, side=="BUY", atr_val, info, symbol)
    sl_distance_abs = abs(price - sl)
    sl_pips = sl_distance_abs / info.point if info.point > 0 else 0

    min_tp_dist = max(atr_val * 1.5, info.point * 100)
    if side == "BUY":
        if tp - price < min_tp_dist:
            tp = price + min_tp_dist
    else:
        if price - tp < min_tp_dist:
            tp = price - min_tp_dist

    max_tp_pct = CONFIG.get("max_tp_pct_forex", 0.01)
    max_tp_distance = price * max_tp_pct
    if side == "BUY":
        if tp - price > max_tp_distance:
            tp = price + max_tp_distance
    else:
        if price - tp > max_tp_distance:
            tp = price - max_tp_distance

    sl = round(sl, info.digits)
    tp = round(tp, info.digits)

    stops_abs = max(info.trade_stops_level * info.point, info.point * 10)
    if side == "BUY":
        if sl >= price:
            sl = price - stops_abs
        if tp <= price:
            tp = price + stops_abs
        if price - sl < stops_abs:
            sl = price - stops_abs
        if tp - price < stops_abs:
            tp = price + stops_abs
    else:
        if sl <= price:
            sl = price + stops_abs
        if tp >= price:
            tp = price - stops_abs
        if sl - price < stops_abs:
            sl = price + stops_abs
        if price - tp < stops_abs:
            tp = price - stops_abs

    volume = normalize_volume(symbol, volume, price, sl)

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": order_type,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": dev,
        "magic": magic,
        "comment": "ForexIQ3",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": get_filling_mode(symbol),
    }
    result = mt5.order_send(request)
    if result and result.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"✓ {side} Market {symbol} @ {price} | SL:{sl} TP:{tp} Vol:{volume}")
        return True
    else:
        if CONFIG.get("debug", False):
            comment = result.comment if result else "unknown"
            retcode = result.retcode if result else -1
            print(f"❌ Market order failed: {comment} (retcode={retcode})")
        return False

def close_position(position, reason):
    if position.magic != MAGIC:
        return False
    for attempt in range(3):
        tick = mt5.symbol_info_tick(position.symbol)
        if not tick:
            time.sleep(0.2)
            continue
        price = tick.bid if position.type == mt5.POSITION_TYPE_BUY else tick.ask
        order_type = mt5.ORDER_TYPE_SELL if position.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": position.symbol,
            "volume": position.volume,
            "type": order_type,
            "position": position.ticket,
            "price": price,
            "deviation": 50,
            "magic": position.magic,
            "comment": f"X{reason}"[:31],
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": get_filling_mode(position.symbol),
        }
        result = mt5.order_send(request)
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            print(f"🚪 Closed {position.symbol} ({reason})")
            return True
        else:
            time.sleep(0.5)
    return False

def modify_sl(position, new_sl):
    request = {
        "action": mt5.TRADE_ACTION_SLTP,
        "position": position.ticket,
        "sl": round(float(new_sl), 5),
        "tp": position.tp
    }
    result = mt5.order_send(request)
    if result and result.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"  🔒 SL moved to {new_sl:.5f}")
        return True
    return False

def delete_pending_orders(magic):
    orders = mt5.orders_get(magic=magic)
    if orders:
        for order in orders:
            request = {"action": mt5.TRADE_ACTION_REMOVE, "order": order.ticket}
            result = mt5.order_send(request)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                print(f"🗑️ Deleted pending order {order.ticket}")
    else:
        print("📭 No pending orders.")

def fix_orphan_positions_sl_tp():
    print("🔧 Checking for positions without SL/TP...")
    try:
        all_positions = mt5.positions_get()
        if not all_positions:
            return
        fixed_count = 0
        for pos in all_positions:
            if pos.magic != MAGIC:
                continue
            if pos.sl != 0 and pos.tp != 0:
                continue
            symbol = pos.symbol
            info = mt5.symbol_info(symbol)
            if not info:
                continue
            point = info.point
            digits = info.digits
            atr_val = 20 * point
            try:
                rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 0, 30)
                if rates is not None and len(rates) >= 20:
                    df = pd.DataFrame(rates)
                    high, low, close = df['high'], df['low'], df['close']
                    tr1 = high - low
                    tr2 = abs(high - close.shift())
                    tr3 = abs(low - close.shift())
                    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
                    atr_calc = tr.rolling(14).mean().iloc[-1]
                    if not pd.isna(atr_calc) and atr_calc > 0:
                        atr_val = max(atr_calc, 20 * point)
            except:
                pass
            min_dist = get_min_sl_distance(symbol, atr_val, info)
            if pos.type == mt5.POSITION_TYPE_BUY:
                sl = pos.price_open - min_dist
                tp = pos.price_open + atr_val * 2.5
            else:
                sl = pos.price_open + min_dist
                tp = pos.price_open - atr_val * 2.5
            sl = round(sl, digits)
            tp = round(tp, digits)
            request = {"action": mt5.TRADE_ACTION_SLTP, "position": pos.ticket, "sl": sl, "tp": tp}
            result = mt5.order_send(request)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                print(f"   ✅ Fixed {symbol} (ticket {pos.ticket}): SL={sl} TP={tp}")
                fixed_count += 1
        print(f"🔧 Fixed {fixed_count} positions.")
    except Exception as e:
        print(f"⚠️ Error in fix_orphan_positions_sl_tp: {e}")

# ========== TECHNICAL INDICATORS & FEATURE ENGINEERING (original) ==========
def true_range_atr(df, period=14):
    df = df.copy()
    high, low, close = df['high'], df['low'], df['close']
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df['atr'] = tr.rolling(period, min_periods=1).mean()
    return df

def add_indicators(df):
    df = df.copy()
    # [v3.8] ใช้ fast_ma / slow_ma / ma_method จาก CONFIG แทนการ hardcode 20/50 EMA
    fast_span = max(2, int(CONFIG.get("fast_ma", 20)))
    slow_span = max(3, int(CONFIG.get("slow_ma", 50)))
    ma_method = str(CONFIG.get("ma_method", "EMA")).upper()
    if ma_method == "SMA":
        df['ema_fast'] = df['close'].rolling(fast_span, min_periods=1).mean()
        df['ema_slow'] = df['close'].rolling(slow_span, min_periods=1).mean()
    else:
        df['ema_fast'] = df['close'].ewm(span=fast_span, adjust=False).mean()
        df['ema_slow'] = df['close'].ewm(span=slow_span, adjust=False).mean()
    # aliases เดิม (FX5 legacy / diagnostic ใช้ชื่อ ema20/ema50)
    df['ema20'] = df['ema_fast']
    df['ema50'] = df['ema_slow']
    exp12 = df['close'].ewm(span=12, adjust=False).mean()
    exp26 = df['close'].ewm(span=26, adjust=False).mean()
    df['macd_line'] = exp12 - exp26
    df['macd_signal'] = df['macd_line'].ewm(span=9, adjust=False).mean()
    df['macd_hist'] = df['macd_line'] - df['macd_signal']
    df['macd_cross_up'] = (df['macd_hist'] > 0) & (df['macd_hist'].shift(1) <= 0)
    df['macd_cross_down'] = (df['macd_hist'] < 0) & (df['macd_hist'].shift(1) >= 0)
    # ADX
    plus_dm = df['high'].diff()
    minus_dm = df['low'].diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm > 0] = 0
    tr = pd.concat([df['high']-df['low'], (df['high']-df['close'].shift()).abs(), (df['low']-df['close'].shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14, min_periods=1).mean()
    plus_di = 100 * (plus_dm.rolling(14, min_periods=1).mean() / atr)
    minus_di = 100 * (minus_dm.abs().rolling(14, min_periods=1).mean() / atr)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    df['adx'] = dx.rolling(14, min_periods=1).mean()
    # RSI
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(14, min_periods=1).mean()
    avg_loss = loss.rolling(14, min_periods=1).mean()
    rs = avg_gain / avg_loss
    df['rsi'] = 100 - (100 / (1 + rs))
    return df

def detect_swing_points(high, low, left=3, right=3):
    n = len(high)
    swing_high = np.zeros(n, dtype=bool)
    swing_low = np.zeros(n, dtype=bool)
    for i in range(left, n-right):
        if all(high[i] >= high[i-left:i]) and all(high[i] >= high[i+1:i+right+1]):
            swing_high[i] = True
        if all(low[i] <= low[i-left:i]) and all(low[i] <= low[i+1:i+right+1]):
            swing_low[i] = True
    return swing_high, swing_low

def identify_structure(df):
    df = df.copy()
    swing_high, swing_low = detect_swing_points(df['high'].values, df['low'].values, 3, 3)
    df['swing_high'] = swing_high
    df['swing_low'] = swing_low
    df['HH'] = False; df['HL'] = False; df['LH'] = False; df['LL'] = False
    swing_high_idx = df.index[df['swing_high']].tolist()
    swing_low_idx = df.index[df['swing_low']].tolist()
    for i in range(1, len(swing_high_idx)):
        if df.loc[swing_high_idx[i], 'high'] > df.loc[swing_high_idx[i-1], 'high']:
            df.loc[swing_high_idx[i], 'HH'] = True
        else:
            df.loc[swing_high_idx[i], 'LH'] = True
    for i in range(1, len(swing_low_idx)):
        if df.loc[swing_low_idx[i], 'low'] > df.loc[swing_low_idx[i-1], 'low']:
            df.loc[swing_low_idx[i], 'HL'] = True
        else:
            df.loc[swing_low_idx[i], 'LL'] = True
    return df

def compute_velocity_acceleration(close_series, dt=1.0):
    vel = close_series.diff() / dt
    acc = vel.diff() / dt
    return vel.fillna(0), acc.fillna(0)

def kalman_smooth(series, process_var=1e-4, meas_var=0.05):
    if not KALMAN_AVAILABLE:
        return series
    kf = KalmanFilter(
        transition_matrices=[1],
        observation_matrices=[1],
        initial_state_mean=series.iloc[0],
        initial_state_covariance=1.0,
        transition_covariance=process_var,
        observation_covariance=meas_var
    )
    state_means, _ = kf.filter(series.values)
    return pd.Series(state_means.flatten(), index=series.index)

def dominant_cycle(close_series, period=50):
    n = len(close_series)
    if n < period:
        return 20
    y = close_series.values[-period:]
    y_detrend = y - np.mean(y)
    fft_vals = fft(y_detrend)
    freqs = fftfreq(period, d=1)
    power = np.abs(fft_vals)
    mask = (freqs > 1/period) & (freqs <= 0.5)
    if not np.any(mask):
        return 20
    dominant_freq = freqs[mask][np.argmax(power[mask])]
    cycle_bars = int(1 / dominant_freq) if dominant_freq != 0 else 20
    return max(5, min(cycle_bars, period))

def curvature(close_series, window=5):
    x = np.arange(len(close_series))
    y = close_series.values
    dy = np.gradient(y, x)
    d2y = np.gradient(dy, x)
    curv = np.abs(d2y) / (1 + dy**2)**1.5
    return pd.Series(curv, index=close_series.index)

def add_institutional_features(df):
    df = df.copy()
    body = abs(df['close'] - df['open'])
    rng = df['high'] - df['low'] + 1e-9
    upper_wick = df['high'] - df[['close','open']].max(axis=1)
    lower_wick = df[['close','open']].min(axis=1) - df['low']
    df['pinbar_strength'] = 0.0
    df.loc[lower_wick > body*2, 'pinbar_strength'] = lower_wick / (body+1e-9)
    df.loc[upper_wick > body*2, 'pinbar_strength'] = upper_wick / (body+1e-9)
    df['pinbar_strength'] = df['pinbar_strength'].clip(upper=10.0)
    df['bull_pinbar'] = (lower_wick > body * 2.5) & (body / rng < 0.35)
    df['bear_pinbar'] = (upper_wick > body * 2.5) & (body / rng < 0.35)
    df['volume_spike'] = df['tick_volume'] > df['tick_volume'].rolling(20, min_periods=1).mean() * 1.5
    df = add_indicators(df)
    df = identify_structure(df)
    df['bos_up'] = df['close'] > df['high'].shift(1).rolling(5, min_periods=1).max()
    df['bos_down'] = df['close'] < df['low'].shift(1).rolling(5, min_periods=1).min()
    last_swing_low = df['low'].where(df['swing_low']).ffill()
    df['bull_choch'] = df['bos_up'] & (df['low'] < last_swing_low.shift(1))
    last_swing_high = df['high'].where(df['swing_high']).ffill()
    df['bear_choch'] = df['bos_down'] & (df['high'] > last_swing_high.shift(1))
    prev_swing_low = last_swing_low.shift(1)
    df['sweep_low'] = (df['low'] < prev_swing_low) & (df['close'] > prev_swing_low)
    prev_swing_high = last_swing_high.shift(1)
    df['sweep_high'] = (df['high'] > prev_swing_high) & (df['close'] < prev_swing_high)
    df['bull_fvg'] = (df['low'] > df['high'].shift(2)) & (df['high'].shift(1) < df['low']) & (df['low'].shift(1) > df['high'].shift(2))
    df['bear_fvg'] = (df['high'] < df['low'].shift(2)) & (df['low'].shift(1) > df['high']) & (df['high'].shift(1) < df['low'].shift(2))
    prev_bear = (df['close'].shift(1) < df['open'].shift(1))
    curr_bull = (df['close'] > df['open'])
    df['bull_ob'] = prev_bear & curr_bull & (df['close'] > df['high'].shift(1))
    prev_bull = (df['close'].shift(1) > df['open'].shift(1))
    curr_bear = (df['close'] < df['open'])
    df['bear_ob'] = prev_bull & curr_bear & (df['close'] < df['low'].shift(1))
    if CONFIG.get('use_math_enhance', True):
        vel, acc = compute_velocity_acceleration(df['close'])
        df['vel'] = vel.fillna(0)
        df['acc'] = acc.fillna(0)
        if KALMAN_AVAILABLE:
            df['kalman'] = kalman_smooth(df['close'], 
                                         process_var=CONFIG.get('kalman_process_variance', 1e-4),
                                         meas_var=CONFIG.get('kalman_measurement_variance', 0.05))
            df['kalman'] = df['kalman'].fillna(df['close'])
        else:
            df['kalman'] = df['close']
        df['curvature'] = curvature(df['close']).fillna(0)
        cycle_len = dominant_cycle(df['close'])
        df['cycle'] = cycle_len
    return df

def is_data_fresh(df, idx, symbol, max_age_minutes):
    if df is None or len(df) == 0 or idx < 0 or idx >= len(df):
        return False
    bar_time = df.index[idx]
    if bar_time.tzinfo is None:
        bar_time = bar_time.tz_localize('UTC')
    age_min = (datetime.now(timezone.utc) - bar_time).total_seconds() / 60
    if age_min > max_age_minutes:
        now = time.time()
        if now - last_stale_warning.get(symbol, 0) < 60:
            if CONFIG.get("debug"):
                print(f"⏰ Stale data {symbol} at index {idx}: {age_min:.1f} min old")
            last_stale_warning[symbol] = now
        return False
    return True

# ========== LEGACY SCORE EVALUATION (original) ==========
def evaluate_bar(open_, high, low, close, volume, atr,
                 ema_fast, ema_slow, i, point,
                 use_favorite, use_bullish, use_bearish,
                 use_confirmation, use_institutional,
                 use_trend_filter, use_volume_confirm, use_atr_filter,
                 vel_arr=None, acc_arr=None, curv_arr=None):
    buy=0; sell=0; patterns=[]
    o=open_[i]; c=close[i]; h=high[i]; l=low[i]
    vol_ok = (not use_volume_confirm) or (volume[i] > np.mean(volume[max(0,i-20):i+1]) * 1.5 if i>=20 else True)
    atr_ok = (not use_atr_filter) or atr[i] > CONFIG.get("atr_threshold_points",30) * point
    trend = 0
    if use_trend_filter:
        trend = 1 if ema_fast[i] > ema_slow[i] else -1 if ema_fast[i] < ema_slow[i] else 0

    w_candle = CONFIG.get("weight_candle", 2)
    w_fvg = CONFIG.get("weight_fvg", 2)
    w_ob = CONFIG.get("weight_ob", 2)
    w_bos = CONFIG.get("weight_bos", 2)
    w_choch = CONFIG.get("weight_choch", 2)
    w_sweep = CONFIG.get("weight_sweep", 2)
    w_trend = CONFIG.get("weight_trend", 2)
    w_accel = CONFIG.get("weight_accel", 1)
    w_curv = CONFIG.get("weight_curvature", 1)

    # Candlestick patterns (simplified from original)
    if use_favorite:
        if c>o and (h-c)<2*point and (o-l)<2*point: buy+=1*w_candle; patterns.append("BullMaru")
        if c<o and (c-l)<2*point and (h-o)<2*point: sell+=1*w_candle; patterns.append("BearMaru")
        if i-1>=0 and open_[i-1] and close[i-1]:
            if close[i-1] < open_[i-1] and c>o and c>open_[i-1] and o<close[i-1]: buy+=2*w_candle; patterns.append("BullEng")
            if close[i-1] > open_[i-1] and c<o and c<open_[i-1] and o>close[i-1]: sell+=2*w_candle; patterns.append("BearEng")
    if use_bullish:
        if abs(c-o)!=0 and (min(o,c)-l)>=abs(c-o)*2 and (h-max(o,c))<=abs(c-o)*0.3: buy+=1*w_candle; patterns.append("Hammer")
    if use_bearish:
        if i-2>=0 and close[i-2] < open_[i-2] and close[i-1] < open_[i-1] and c<o and c<close[i-1] and c<close[i-2]: sell+=2*w_candle; patterns.append("3Crow")
    if use_institutional:
        if i-5>=0 and c > max(high[i-5:i]): buy+=1*w_bos; patterns.append("BOS_Bull")
        if i-5>=0 and c < min(low[i-5:i]): sell+=1*w_bos; patterns.append("BOS_Bear")
        if i-2>=0 and c > high[i-1] and close[i-1] < low[i-2]: buy+=1*w_choch; patterns.append("CHOCH_Bull")
        if i-2>=0 and c < low[i-1] and close[i-1] > high[i-2]: sell+=1*w_choch; patterns.append("CHOCH_Bear")
        if i-1>=0 and l < low[i-1] and c > low[i-1]: buy+=1*w_sweep; patterns.append("Sweep_Bull")
        if i-1>=0 and h > high[i-1] and c < high[i-1]: sell+=1*w_sweep; patterns.append("Sweep_Bear")
    if use_confirmation:
        if i-2>=0 and l > high[i-2] and high[i-1] < l and low[i-1] > high[i-2]: buy+=1*w_fvg; patterns.append("FVG_Bull")
        if i-2>=0 and h < low[i-2] and low[i-1] > h and high[i-1] < low[i-2]: sell+=1*w_fvg; patterns.append("FVG_Bear")
        if i-1>=0 and close[i-1] < open_[i-1] and c>o and c > high[i-1]: buy+=1*w_ob; patterns.append("OB_Bull")
        if i-1>=0 and close[i-1] > open_[i-1] and c<o and c < low[i-1]: sell+=1*w_ob; patterns.append("OB_Bear")
    if trend==1: buy+=w_trend
    elif trend==-1: sell+=w_trend
    if CONFIG.get('use_math_enhance', True) and vel_arr is not None and acc_arr is not None and curv_arr is not None and i >= 2:
        if acc_arr[i] > 0 and vel_arr[i] > vel_arr[i-1]:
            buy += w_accel; patterns.append("AccUp")
        elif acc_arr[i] < 0 and vel_arr[i] < vel_arr[i-1]:
            sell += w_accel; patterns.append("AccDown")
        if curv_arr[i] > np.percentile(curv_arr[max(0,i-50):i+1], 80):
            buy += w_curv; patterns.append("HighCurv")
    if not vol_ok:
        buy = int(buy * 0.5); sell = int(sell * 0.5); patterns.append("V")
    if not atr_ok:
        buy = int(buy * 0.5); sell = int(sell * 0.5); patterns.append("A")
    return buy, sell, patterns

def get_entry_target_from_structure(df, current_idx, bullish):
    if len(df) < 50:
        return None, None, None
    if current_idx < 0:
        start_idx = max(0, len(df) + current_idx)
    else:
        start_idx = max(0, current_idx - 50)
    sub = df.iloc[max(0, start_idx-50):start_idx+1].copy()
    if sub.empty:
        return None, None, None
    atr_val = sub['atr'].iloc[-1] if 'atr' in sub and not sub['atr'].isna().all() else 0.001
    if atr_val <= 0:
        atr_val = 0.001
    rr_actual = min(CONFIG.get("risk_reward", 2.5), CONFIG.get("max_rr", 6.0))
    if bullish:
        hl = sub[sub['HL'] == True]
        if hl.empty:
            hl = sub[sub['swing_low'] == True]
        if hl.empty:
            entry = sub['low'].iloc[-1]
            sl = entry - atr_val * 1.5
            tp = entry + (entry - sl) * rr_actual
            return entry, sl, tp
        last = hl.iloc[-1]
        entry = last['low']
        sl = entry - atr_val * 1.5
        tp = entry + (entry - sl) * rr_actual
        return entry, sl, tp
    else:
        lh = sub[sub['LH'] == True]
        if lh.empty:
            lh = sub[sub['swing_high'] == True]
        if lh.empty:
            entry = sub['high'].iloc[-1]
            sl = entry + atr_val * 1.5
            tp = entry - (sl - entry) * rr_actual
            return entry, sl, tp
        last = lh.iloc[-1]
        entry = last['high']
        sl = entry + atr_val * 1.5
        ll = sub[sub['LL'] == True]
        if len(ll) >= 2:
            tp = ll.iloc[-1]['low']
        else:
            tp = entry - (sl - entry) * rr_actual
        return entry, sl, tp

def manage_existing_position_original(pos, df_m1, current_price, atr, current_idx, buy_score, sell_score):
    if pos.type == mt5.POSITION_TYPE_BUY:
        risk = pos.price_open - pos.sl
        if risk <= 0: return
        rr = (current_price - pos.price_open) / risk
        if CONFIG.get("use_partial_profit", False) and rr >= 1.0 and pos.volume > CONFIG.get("lot_size", 0.01) * 1.2:
            # close_half_position (simplified, keep original)
            pass
        if rr >= CONFIG.get("trailing_activation_rr", 1.0):
            trail = current_price - atr * CONFIG.get("trailing_atr_mult", 1.2)
            if trail > pos.sl:
                modify_sl(pos, trail)
        if CONFIG.get("close_on_reversal", False):
            if df_m1['bear_choch'].iloc[current_idx] or df_m1['bos_down'].iloc[current_idx]:
                if sell_score >= CONFIG.get("min_score",5) and sell_score > buy_score + 3:
                    close_position(pos, "Strong bearish reversal")
    else:
        risk = pos.sl - pos.price_open
        if risk <= 0: return
        rr = (pos.price_open - current_price) / risk
        if CONFIG.get("use_partial_profit", False) and rr >= 1.0 and pos.volume > CONFIG.get("lot_size", 0.01) * 1.2:
            pass
        if rr >= CONFIG.get("trailing_activation_rr", 1.0):
            trail = current_price + atr * CONFIG.get("trailing_atr_mult", 1.2)
            if trail < pos.sl:
                modify_sl(pos, trail)
        if CONFIG.get("close_on_reversal", False):
            if df_m1['bull_choch'].iloc[current_idx] or df_m1['bos_up'].iloc[current_idx]:
                if buy_score >= CONFIG.get("min_score",5) and buy_score > sell_score + 3:
                    close_position(pos, "Strong bullish reversal")

def manage_existing_position_smc(pos, df_m1, current_idx, current_price, lookback=20, close_on_reversal=True):
    if pos.type == mt5.POSITION_TYPE_BUY:
        # Simplified: find last swing low
        swing_lows = df_m1[df_m1['swing_low'] == True].index
        if len(swing_lows) > 0:
            last_hl = df_m1.loc[swing_lows[-1], 'low']
            if last_hl > pos.sl:
                modify_sl(pos, last_hl)
        if close_on_reversal and (df_m1['bear_choch'].iloc[current_idx] or df_m1['bos_down'].iloc[current_idx]):
            close_position(pos, "Structure reversal (bearish)")
    else:
        swing_highs = df_m1[df_m1['swing_high'] == True].index
        if len(swing_highs) > 0:
            last_lh = df_m1.loc[swing_highs[-1], 'high']
            if last_lh < pos.sl:
                modify_sl(pos, last_lh)
        if close_on_reversal and (df_m1['bull_choch'].iloc[current_idx] or df_m1['bos_up'].iloc[current_idx]):
            close_position(pos, "Structure reversal (bullish)")

def write_state(score, last_signals):
    positions = []
    all_positions = []
    try:
        allp = mt5.positions_get()
        if allp:
            for p in allp:
                pos_data = {
                    "symbol": p.symbol,
                    "type": "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL",
                    "price_open": p.price_open,
                    "sl": p.sl,
                    "tp": p.tp,
                    "profit": round(p.profit, 2),
                    "volume": p.volume,
                    "ticket": p.ticket
                }
                all_positions.append(pos_data)
                if p.magic == MAGIC:
                    positions.append(pos_data)
    except Exception as e:
        pass
    account_info = None
    try:
        acc = mt5.account_info()
        if acc:
            account_info = {
                "balance": round(acc.balance, 2),
                "equity": round(acc.equity, 2),
                "margin": round(acc.margin, 2),
                "free_margin": round(acc.margin_free, 2),
                "profit": round(acc.profit, 2),
                "leverage": acc.leverage,
                "currency": acc.currency
            }
    except:
        pass
    state = {
        "timestamp": datetime.now().isoformat(),
        "current_score": float(score),
        "bot_running": True,
        "last_signals": last_signals[:10],
        "last_patterns": [p for p in last_patterns[:10]],
        "positions": positions,
        "all_positions": all_positions,
        "account": account_info
    }
    try:
        tmp = STATE_FILE + ".tmp"
        with open(tmp, 'w') as f:
            json.dump(state, f)
        os.replace(tmp, STATE_FILE)
    except Exception as e:
        print(f"⚠️ State write error: {e}")

# ========== MAIN LOOP ==========
def main():
    from mt5_credentials import connect
    if not connect():
        sys.exit(1)
    acc = mt5.account_info()
    if acc:
        print(f"✅ Connected | Balance: {acc.balance}")
    else:
        print("❌ No account")
        return

    # Select MT5 symbols
    for sym in SYMBOLS_CONFIG:
        if SYMBOLS_CONFIG[sym].get("data_source") == "mt5":
            mt5.symbol_select(sym, True)

    if CONFIG.get("delete_pending_on_start", False):
        delete_pending_orders(MAGIC)

    fix_orphan_positions_sl_tp()

    # Initialize engines
    diffeq_engine = None
    if CONFIG.get('use_diffeq', True) and DIFFEQ_AVAILABLE:
        try:
            diffeq_engine = DiffEqForexEngine()
            print("✅ DiffEqForexEngine initialized")
        except Exception as e:
            print(f"⚠️ DiffEq init error: {e}")

    quantum_engine = None
    if CONFIG.get('use_quantum', True) and QUANTUM_AVAILABLE:
        try:
            quantum_engine = QuantumForexEngine()
            print("✅ QuantumForexEngine initialized")
        except Exception as e:
            print(f"⚠️ Quantum init error: {e}")

    quantum_all_engine = None
    if CONFIG.get('use_quantum_all', False) and QUANTUM_ALL_AVAILABLE:
        try:
            quantum_all_engine = QuantumAllIndicators()
            print("✅ QuantumAllIndicators initialized")
        except Exception as e:
            print(f"⚠️ QuantumAllIndicators init error: {e}")

    onchain_fetcher = None
    if CONFIG.get('use_onchain', False) and ONCHAIN_AVAILABLE:
        try:
            onchain_fetcher = OnChainDataFetcher()
            print("✅ OnChainDataFetcher initialized")
        except Exception as e:
            print(f"⚠️ OnChainDataFetcher init error: {e}")

    technical_class = None
    if CONFIG.get('use_technical', True) and TECHNICAL_AVAILABLE:
        try:
            technical_class = TechnicalAnalyzer
            print("✅ TechnicalAnalyzer class ready")
        except Exception as e:
            print(f"⚠️ TechnicalAnalyzer import error: {e}")

    scanner_available = SCANNER_AVAILABLE and CONFIG.get('use_advanced_scanner', False)

    # --- MPN.py SmartMoneyEA (SMC + WeightedStrategy30Candle) ---
    mpn_ea = None
    if MPN_AVAILABLE and CONFIG.get('use_mpn', True):
        try:
            mpn_ea = SmartMoneyEA(CONFIG)
            print("✅ SmartMoneyEA initialized (MPN.py — SMC + Weighted30Candle)")
        except Exception as e:
            print(f"⚠️ SmartMoneyEA init error: {e}")

    # --- Debugdiff engines ---
    de_engine = None
    if CONFIG.get('use_de_core', False) and DE_ADAPTER_AVAILABLE and DE_CORE_AVAILABLE:
        try:
            de_engine = DECoreEngine(CONFIG)
            print("✅ DECoreEngine initialized (OU/Hurst/Jump/Vol/PE)")
        except Exception as e:
            print(f"⚠️ DECoreEngine init error: {e}")

    cost_gate = None
    if CONFIG.get('use_cost_model', False) and DE_ADAPTER_AVAILABLE and COST_MODEL_AVAILABLE:
        try:
            cost_gate = CostGate(CONFIG)
            print("✅ CostGate initialized (feasibility filter)")
        except Exception as e:
            print(f"⚠️ CostGate init error: {e}")

    global_scanner = None
    if CONFIG.get('use_global_scan', False) and DE_ADAPTER_AVAILABLE and GLOBAL_SCAN_AVAILABLE:
        try:
            global_scanner = GlobalScanner(CONFIG)
            print("✅ GlobalScanner initialized (equity universe)")
        except Exception as e:
            print(f"⚠️ GlobalScanner init error: {e}")

    print("=== FX5 Multi-Market Bot ===")
    print(f"Supported symbols: {list(SYMBOLS_CONFIG.keys())}")
    print(f"Engines: DiffEq={diffeq_engine is not None}, Quantum={quantum_engine is not None}, "
          f"QuantumAll={quantum_all_engine is not None}, Technical={technical_class is not None}")
    print(f"MPN: SmartMoneyEA={mpn_ea is not None} (SMC + Weighted30Candle)")
    print(f"Debugdiff: DECore={de_engine is not None}, CostGate={cost_gate is not None}, "
          f"GlobalScan={global_scanner is not None}")

    # --- Symbol DB summary (multi-market universe) ---
    if SYMBOL_DB_AVAILABLE:
        _db = get_symbol_db_summary()
        print(f"📚 Symbol DB: {Path(SYMBOL_DB_PATH).name} — "
              f"{_db['total']} symbols / {len(_db['by_market'])} markets")
        print(f"   {_db['by_market']}")
    else:
        print("📚 Symbol DB: ไม่พบ symbols_master.json (ใช้ลิสต์จาก config)")

    # --- [v3.2] REALTIME Most Active scanner - สแกนครั้งแรกก่อนเข้าลูป ---
    # AI หาหุ้น Most Active VALUE + VOLUME ตามโหมดใน FXCON5 แล้วเติมเข้า
    # SYMBOLS_CONFIG แบบ merge (ไม่ลบของเดิม) - ล้มเหลวก็ไม่หยุดบอท
    last_mas_scan = 0.0
    if MOST_ACTIVE_SCANNER_AVAILABLE and CONFIG.get("use_most_active_scanner", False):
        try:
            print("🎯 Running realtime Most Active scanner (VALUE + VOLUME)...")
            new_syms = mas.scan_and_apply(SYMBOLS_CONFIG, CONFIG, CONFIG.get("magic"))
            print(f"   ✅ Scanner OK — universe ตอนนี้ {len(SYMBOLS_CONFIG)} symbols "
                  f"(เติมใหม่ {len(new_syms)})")
            last_mas_scan = time.time()
        except Exception as e:
            print(f"   ⚠️ Most Active scanner error (ข้าม ใช้ลิสต์เดิม): {e}")

    last_signals = []
    global last_cmd_time, last_patterns
    last_cmd_time = 0
    last_patterns = []

    while True:
        try:
            # Command file handling
            if os.path.exists(COMMAND_FILE):
                mtime = os.path.getmtime(COMMAND_FILE)
                if mtime != last_cmd_time:
                    last_cmd_time = mtime
                    with open(COMMAND_FILE, 'r') as f:
                        cmd = json.load(f)
                    if cmd.get("action") == "set_enable_new_orders":
                        CONFIG["enable_new_orders"] = cmd.get("value", True)
                        print(f"✅ enable_new_orders = {CONFIG['enable_new_orders']}")

            # --- [v3.2] Refresh Most Active scanner เป็นระยะ (realtime rotation) ---
            if (MOST_ACTIVE_SCANNER_AVAILABLE
                    and CONFIG.get("use_most_active_scanner", False)
                    and mas.is_due(last_mas_scan, CONFIG)):
                try:
                    print("🔄 Refreshing Most Active universe (VALUE + VOLUME)...")
                    mas.scan_and_apply(SYMBOLS_CONFIG, CONFIG, CONFIG.get("magic"))
                    last_mas_scan = time.time()
                except Exception as e:
                    print(f"⚠️ Most Active refresh error: {e}")
                    last_mas_scan = time.time()  # กัน loop ยิงถี่

            if not is_trading_session():
                time.sleep(30)
                continue

            for symbol in SYMBOLS_CONFIG:
                if CONFIG.get("debug"):
                    print(f"🔄 Scanning {symbol} at {datetime.now().strftime('%H:%M:%S')}")

                now = time.time()
                if now - last_trade_time.get(symbol, 0) < CONFIG.get("trade_cooldown_sec", 60):
                    continue

                df_m15, df_m5, df_m1 = fetch_multi_tf_universal(symbol)
                if df_m1 is None:
                    continue

                df_m1 = add_institutional_features(df_m1)
                df_m5 = add_institutional_features(df_m5)
                df_m15 = add_institutional_features(df_m15)
                df_m1 = true_range_atr(df_m1, CONFIG.get("atr_period", 14))
                df_m5 = true_range_atr(df_m5, CONFIG.get("atr_period", 14))
                df_m15 = true_range_atr(df_m15, CONFIG.get("atr_period", 14))
                df_m1.fillna(0, inplace=True)

                i = len(df_m1) - 2
                if i < 0 or not is_data_fresh(df_m1, i, symbol, CONFIG.get("signal_fresh_minutes", 2.0)):
                    continue

                open_arr = df_m1['open'].values
                high_arr = df_m1['high'].values
                low_arr = df_m1['low'].values
                close_arr = df_m1['close'].values
                volume_arr = df_m1['tick_volume'].values.astype(int)
                atr_arr = df_m1['atr'].values
                ema_fast_arr = df_m1['ema20'].values
                ema_slow_arr = df_m1['ema50'].values
                point = 0.0001  # default, for stocks it's not used but kept for compatibility
                # For MT5 symbols, get real point
                if get_asset_config(symbol)["data_source"] == "mt5":
                    info = mt5.symbol_info(symbol)
                    if info:
                        point = info.point

                vel_arr = df_m1['vel'].values if 'vel' in df_m1 else None
                acc_arr = df_m1['acc'].values if 'acc' in df_m1 else None
                curv_arr = df_m1['curvature'].values if 'curvature' in df_m1 else None

                # Legacy Score
                if scanner_available:
                    try:
                        config_scanner = {
                            'weight_high': CONFIG.get('weight_high', 4.0),
                            'weight_moderate': CONFIG.get('weight_moderate', 2.0),
                            'weight_low_moderate': CONFIG.get('weight_low_moderate', 1.0),
                            'weight_low': CONFIG.get('weight_low', 0.5),
                            'reversal_multiplier': CONFIG.get('reversal_multiplier', 1.5)
                        }
                        last_n = 10
                        df_for_scanner = df_m1[['open','high','low','close']].iloc[-last_n:].copy()
                        buy_scanner, sell_scanner, patterns_scanner = cs.scan_with_score(df_for_scanner, config_scanner, point=point)
                        buy_score, sell_score, patterns = buy_scanner, sell_scanner, patterns_scanner
                    except Exception as e:
                        buy_score, sell_score, patterns = evaluate_bar(
                            open_arr, high_arr, low_arr, close_arr, volume_arr, atr_arr,
                            ema_fast_arr, ema_slow_arr, i, point,
                            CONFIG.get("use_favorite", True), CONFIG.get("use_bullish", True), CONFIG.get("use_bearish", True),
                            CONFIG.get("use_confirmation", True), CONFIG.get("use_institutional", True),
                            CONFIG.get("use_trend_filter", True), CONFIG.get("use_volume_confirm", False),
                            CONFIG.get("use_atr_filter", False), vel_arr, acc_arr, curv_arr
                        )
                else:
                    buy_score, sell_score, patterns = evaluate_bar(
                        open_arr, high_arr, low_arr, close_arr, volume_arr, atr_arr,
                        ema_fast_arr, ema_slow_arr, i, point,
                        CONFIG.get("use_favorite", True), CONFIG.get("use_bullish", True), CONFIG.get("use_bearish", True),
                        CONFIG.get("use_confirmation", True), CONFIG.get("use_institutional", True),
                        CONFIG.get("use_trend_filter", True), CONFIG.get("use_volume_confirm", False),
                        CONFIG.get("use_atr_filter", False), vel_arr, acc_arr, curv_arr
                    )

                min_score = CONFIG.get("min_score", 2)
                if buy_score > sell_score and buy_score >= min_score:
                    legacy_decision = 'BUY'
                elif sell_score > buy_score and sell_score >= min_score:
                    legacy_decision = 'SELL'
                else:
                    legacy_decision = 'HOLD'

                # DiffEq
                diffeq_result = None
                if diffeq_engine is not None:
                    try:
                        df_clean = df_m1[['close','high','low','tick_volume']].copy()
                        df_clean['close'] = df_clean['close'].ffill().bfill().fillna(0)
                        diffeq_result = diffeq_engine.compute_weighted_score(df_clean)
                        if CONFIG.get('debug'):
                            print(f"🔬 DiffEq: {diffeq_result['decision']} (score={diffeq_result['total_score']:.3f}, conf={diffeq_result['confidence']:.1f}%)")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ DiffEq error: {e}")

                # Quantum
                quantum_result = None
                if quantum_engine is not None:
                    try:
                        df_clean = df_m1[['close','high','low','tick_volume']].copy()
                        df_clean['close'] = df_clean['close'].ffill().bfill().fillna(0)
                        quantum_result = quantum_engine.compute_weighted_score(df_clean)
                        if CONFIG.get('debug'):
                            print(f"⚛️ Quantum: {quantum_result['decision']} (score={quantum_result['total_score']:.3f}, conf={quantum_result['confidence']:.1f}%)")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ Quantum error: {e}")

                # Technical Analyzer
                tech_result = None
                if technical_class is not None:
                    try:
                        df_tech = df_m1[['open','high','low','close']].copy()
                        df_tech['volume'] = df_m1['tick_volume'].astype(float)
                        tech = technical_class(df_tech)
                        analysis = tech.full_analysis()
                        if analysis['confidence'] >= CONFIG.get('technical_confidence_min', 40) and \
                           abs(analysis['total_score']) >= CONFIG.get('technical_min_score', 0.25):
                            tech_result = analysis
                            if CONFIG.get('debug'):
                                print(f"📊 Technical: {analysis['decision']} (score={analysis['total_score']:.3f}, conf={analysis['confidence']:.1f}%)")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ Technical error: {e}")

                # Quantum All
                quantum_all_result = None
                if quantum_all_engine is not None:
                    try:
                        qa_result = quantum_all_engine.quantum_weighted_decision(df_m1)
                        qa_val = 1 if qa_result['decision'] == 'BUY' else -1 if qa_result['decision'] == 'SELL' else 0
                        if qa_result['confidence'] >= CONFIG.get('quantum_all_confidence_min', 40):
                            quantum_all_result = {'decision': qa_result['decision'], 'score': qa_val, 'confidence': qa_result['confidence']}
                            if CONFIG.get('debug'): print(f"🌀 QuantumAll: {qa_result['decision']} (conf={qa_result['confidence']:.1f}%)")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ QuantumAll error: {e}")

                # ===== Debugdiff: DE Core (OU/Hurst/Jump/Vol/PE) =====
                de_result = None
                if de_engine is not None:
                    try:
                        de_result = de_engine.compute_weighted_score(df_m1)
                        if CONFIG.get('debug'):
                            print(f"🧮 DECore: {de_result['decision']} "
                                  f"(score={de_result['total_score']:.3f}, "
                                  f"conf={de_result['confidence']:.1f}%) "
                                  f"{de_result.get('reason','')}")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ DECore error: {e}")

                # ===== Debugdiff: Global Scan (equity เท่านั้น) =====
                gscan_result = None
                if global_scanner is not None:
                    try:
                        _ac = get_asset_config(symbol)
                        if _ac.get('type') in ('stock', 'index'):
                            gscan_result = global_scanner.signal_for(df_m1)
                            if CONFIG.get('debug'):
                                print(f"🌐 GlobalScan: {gscan_result['decision']} "
                                      f"(score={gscan_result['total_score']:.3f}, "
                                      f"conf={gscan_result['confidence']:.1f}%)")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ GlobalScan error: {e}")

                # ===== Debugdiff: Cost Gate (ตัวกรองความคุ้มทุน) =====
                cost_ok, cost_info = True, {}
                if cost_gate is not None:
                    try:
                        _ac = get_asset_config(symbol)
                        _sess = 'london'
                        try:
                            _h = df_m1.index[-1].hour
                            _sess = ('asia' if _h < 7 else 'london' if _h < 12
                                     else 'overlap' if _h < 16 else 'ny'
                                     if _h < 21 else 'dead')
                        except Exception:
                            pass
                        cost_ok, cost_info = cost_gate.allow(
                            df_m1, sl_mult=CONFIG.get('cost_sl_mult', 1.5),
                            session=_sess, rr=CONFIG.get('risk_reward', 2.0),
                            n_events=CONFIG.get('cost_n_events', 1000))
                        if CONFIG.get('debug'):
                            print(f"💰 CostGate: cost_R={cost_info.get('cost_R',0):.4f} "
                                  f"allow={cost_ok} ({cost_info.get('reason','')})")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ CostGate error: {e}")

                # ===== MPN.py SmartMoneyEA (SMC + WeightedStrategy30Candle) =====
                mpn_result = None
                if mpn_ea is not None:
                    try:
                        df_mpn = df_m1[['open', 'high', 'low', 'close']].copy()
                        df_mpn['tick_volume'] = df_m1['tick_volume'].astype(float)
                        mpn_out = mpn_ea.analyze(df_mpn)
                        mpn_sig = mpn_out.get('signal', 0)
                        mpn_conf = mpn_out.get('confidence', 0.0)
                        if mpn_sig != 0 and mpn_conf >= CONFIG.get('mpn_confidence_min', 50):
                            mpn_result = {
                                'decision': 'BUY' if mpn_sig == 1 else 'SELL',
                                'score': mpn_sig,
                                'confidence': mpn_conf,
                                'reasons': mpn_out.get('reasons', []),
                                'htf_trend': mpn_out.get('htf_trend'),
                                'weighted_score': mpn_out.get('weighted_score', 0),
                                'pattern': mpn_out.get('pattern'),
                            }
                            if CONFIG.get('debug'):
                                print(f"🧠 MPN/SMC: {mpn_result['decision']} "
                                      f"(conf={mpn_conf:.1f}%, trend={mpn_out.get('htf_trend')}, "
                                      f"wscore={mpn_out.get('weighted_score', 0)})")
                    except Exception as e:
                        if CONFIG.get('debug'): print(f"⚠️ MPN/SMC error: {e}")

                # Combine
                use_legacy = CONFIG.get('use_legacy', True)
                use_diffeq = CONFIG.get('use_diffeq', True)
                use_quantum = CONFIG.get('use_quantum', True)
                use_technical = CONFIG.get('use_technical', True)
                use_quantum_all = CONFIG.get('use_quantum_all', False)
                use_onchain = CONFIG.get('use_onchain', False)
                use_de = CONFIG.get('use_de_core', False)
                use_gscan = CONFIG.get('use_global_scan', False)
                use_mpn = CONFIG.get('use_mpn', True)

                w_leg = CONFIG.get('weight_legacy', 0.25) if use_legacy else 0
                w_diff = CONFIG.get('weight_diffeq', 0.20) if use_diffeq else 0
                w_q = CONFIG.get('weight_quantum', 0.20) if use_quantum else 0
                w_tech = CONFIG.get('weight_technical', 0.20) if use_technical else 0
                w_qall = CONFIG.get('weight_quantum_all', 0.10) if use_quantum_all else 0
                w_onch = CONFIG.get('weight_onchain', 0.05) if use_onchain else 0
                w_de = CONFIG.get('weight_de_core', 0.15) if use_de else 0
                w_gscan = CONFIG.get('weight_global_scan', 0.10) if use_gscan else 0
                w_mpn = CONFIG.get('weight_mpn', 0.30) if use_mpn else 0
                total_w = (w_leg + w_diff + w_q + w_tech + w_qall + w_onch
                           + w_de + w_gscan + w_mpn)
                if total_w == 0:
                    final_decision = 'HOLD'
                    combined_score = 0
                else:
                    score = 0.0
                    if use_legacy:
                        legacy_val = 1 if legacy_decision == 'BUY' else -1 if legacy_decision == 'SELL' else 0
                        score += legacy_val * w_leg
                    if use_diffeq and diffeq_result:
                        diff_val = 1 if diffeq_result['decision'] == 'BUY' else -1 if diffeq_result['decision'] == 'SELL' else 0
                        if diffeq_result['confidence'] >= CONFIG.get('diffeq_confidence_min', 40):
                            score += diff_val * w_diff
                    if use_quantum and quantum_result:
                        q_val = 1 if quantum_result['decision'] == 'BUY' else -1 if quantum_result['decision'] == 'SELL' else 0
                        if quantum_result['confidence'] >= CONFIG.get('quantum_confidence_min', 40):
                            score += q_val * w_q
                    if use_technical and tech_result:
                        tech_val = 1 if tech_result['decision'] == 'BUY' else -1 if tech_result['decision'] == 'SELL' else 0
                        if tech_result['confidence'] >= CONFIG.get('technical_confidence_min', 40):
                            score += tech_val * w_tech
                    if use_quantum_all and quantum_all_result:
                        score += quantum_all_result['score'] * w_qall
                    if use_de and de_result:
                        de_val = 1 if de_result['decision'] == 'BUY' else -1 if de_result['decision'] == 'SELL' else 0
                        if de_result['confidence'] >= CONFIG.get('de_confidence_min', 40):
                            score += de_val * w_de
                    if use_gscan and gscan_result:
                        gs_val = 1 if gscan_result['decision'] == 'BUY' else -1 if gscan_result['decision'] == 'SELL' else 0
                        if gscan_result['confidence'] >= CONFIG.get('gscan_confidence_min', 40):
                            score += gs_val * w_gscan
                    if use_mpn and mpn_result:
                        score += mpn_result['score'] * w_mpn
                    combined_score = score / total_w
                    threshold = CONFIG.get('combine_threshold', 0.25)
                    if combined_score > threshold:
                        final_decision = 'BUY'
                    elif combined_score < -threshold:
                        final_decision = 'SELL'
                    else:
                        final_decision = 'HOLD'

                # ===== Debugdiff: Cost Gate veto =====
                # ถ้าต้นทุนสูงจน edge ที่คาดไว้ (0.03-0.10R) จับไม่ได้ -> ไม่เทรด
                if final_decision != 'HOLD' and not cost_ok:
                    if CONFIG.get('debug'):
                        print(f"🚫 {symbol}: {final_decision} vetoed by CostGate "
                              f"(cost_R={cost_info.get('cost_R',0):.4f})")
                    final_decision = 'HOLD'

                if final_decision == 'HOLD':
                    write_state(0, last_signals)
                    continue

                # Direction filter
                if not is_direction_allowed(symbol, final_decision):
                    if CONFIG.get('debug'):
                        print(f"⛔ {symbol}: {final_decision} not allowed by direction config")
                    continue

                if CONFIG.get('debug', True):
                    print(f"🎯 FINAL SIGNAL: {final_decision} on {symbol} | combined_score={combined_score:.3f}")

                # Manage existing positions (MT5 only)
                positions = mt5.positions_get(symbol=symbol)
                if positions:
                    for pos in positions:
                        if pos.magic != MAGIC:
                            continue
                        tick = mt5.symbol_info_tick(symbol)
                        if tick:
                            cp = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
                            atr_val = atr_arr[i] if i >=0 and i < len(atr_arr) else 0.001
                            if CONFIG.get("use_smc_trailing", False):
                                manage_existing_position_smc(pos, df_m1, i, cp, CONFIG.get("trailing_lookback",20), CONFIG.get("close_on_reversal",False))
                            else:
                                manage_existing_position_original(pos, df_m1, cp, atr_val, i, buy_score, sell_score)

                # Open new order
                if not CONFIG.get("enable_new_orders", True):
                    print("⏸ New orders disabled")
                    write_state(combined_score, last_signals)
                    continue

                all_positions = mt5.positions_get()
                my_positions = [p for p in all_positions if p.magic == MAGIC] if all_positions else []
                max_pos = CONFIG.get("max_positions", 0)
                if max_pos > 0 and len(my_positions) >= max_pos:
                    print(f"⚠️ Max positions reached ({len(my_positions)}/{max_pos}) - skip")
                    write_state(combined_score, last_signals)
                    continue

                bullish = (final_decision == "BUY")
                entry, sl, tp = get_entry_target_from_structure(df_m1, i - len(df_m1), bullish)
                if entry is None:
                    atr_val = atr_arr[i] if i >=0 and i < len(atr_arr) else 0.001
                    entry = close_arr[i]
                    rr_actual = min(CONFIG.get("risk_reward", 2.5), CONFIG.get("max_rr", 6.0))
                    if bullish:
                        sl = entry - atr_val * 1.5
                        tp = entry + (entry - sl) * rr_actual
                    else:
                        sl = entry + atr_val * 1.5
                        tp = entry - (sl - entry) * rr_actual

                # Spread check only for MT5 symbols
                spread_ok_flag = True
                if get_asset_config(symbol)["data_source"] == "mt5":
                    if not spread_ok(symbol, CONFIG.get("max_spread", 1000), atr_arr[i] if i>=0 else 0):
                        spread_ok_flag = False
                if spread_ok_flag:
                    # Margin check only for MT5
                    margin_ok = True
                    if get_asset_config(symbol)["data_source"] == "mt5":
                        base_volume = CONFIG.get("lot_size", 0.01)
                        volume = normalize_volume(symbol, base_volume, entry, sl)
                        if not has_sufficient_margin(symbol, final_decision, volume, 0.8):
                            margin_ok = False
                    else:
                        # For non-MT5 symbols, use default volume
                        if get_asset_config(symbol)["type"] == "stock":
                            base_volume = CONFIG.get("stock_default_shares", 100)
                        elif get_asset_config(symbol)["type"] == "index":
                            base_volume = CONFIG.get("index_default_contracts", 1)
                        else:
                            base_volume = CONFIG.get("lot_size", 0.01)
                        volume = normalize_volume(symbol, base_volume, entry, sl)
                    if margin_ok:
                        success = send_market_order(symbol, final_decision, sl, tp, volume, MAGIC, atr_arr[i] if i>=0 else 0)
                        if success:
                            last_signals.insert(0, {"symbol": symbol, "direction": final_decision, "score": combined_score, "time": datetime.now().strftime("%H:%M:%S")})
                            write_state(combined_score, last_signals)
                            last_trade_time[symbol] = now
                else:
                    if CONFIG.get("debug"):
                        print(f"❌ Spread too high for {symbol}")

                time.sleep(0.05)

            write_state(0, last_signals)
            time.sleep(1)

        except KeyboardInterrupt:
            print("\n🛑 Stopped")
            break
        except Exception as e:
            print(f"⚠️ Loop error: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(5)

    mt5.shutdown()

if __name__ == "__main__":
    main()