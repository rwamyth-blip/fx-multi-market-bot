# MPN_EA.py - MarketPulse Nexus EA
# Version: 5.2 - Enhanced with Harmonic3 PRO and all external signals
# Uses MPN.py (SmartMoneyEA) as primary signal source, plus external confirmations
# Powered by FX5 Mathematical Trading Theory
# 🔥 Support for managing manual orders (magic=0) with SL/TP rules

import sys
import os
import time
import json
import urllib.request
import os
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import MetaTrader5 as mt5

# คอนโซล Windows ภาษาไทย (cp874) เข้ารหัส emoji ไม่ได้ → log พัง/ยิง exception
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from mt5_credentials import connect

# ------------------------------------------------------------
# CONFIG LOADING — ต้องตรงกับ FX5.py (source of truth)
# ลำดับความสำคัญ: FXCON5.py (primary) -> MPN_CONFIG.py (fallback)
# เดิม EA import จาก MPN_CONFIG ตรง ๆ ทำให้ EA กับ FX5 ใช้คนละ config
# (คนละ symbol list / คนละ risk) — แก้ให้ตรงกันแล้ว
# ------------------------------------------------------------
CONFIG_SOURCE = None
try:
    from FXCON5 import CONFIG
    CONFIG_SOURCE = "FXCON5.py"
except ImportError:
    from MPN_CONFIG import CONFIG
    CONFIG_SOURCE = "MPN_CONFIG.py"

# SCALPER_TIMEFRAMES / SCORING_CONFIG มีเฉพาะใน MPN_CONFIG.py
# (FXCON5.py ไม่มี) — import แยกเพื่อไม่ให้ล้มทั้งก้อน
try:
    from MPN_CONFIG import SCALPER_TIMEFRAMES
except ImportError:
    SCALPER_TIMEFRAMES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 16385}

from datetime import datetime, timezone, timedelta

# ------------------------------------------------------------
# IMPORT ONLY SmartMoneyEA FROM MPN
# ------------------------------------------------------------
from MPN import SmartMoneyEA

# ------------------------------------------------------------
# IMPORT FX5 (Multi-Market Bot) — config + engines + helpers
# ------------------------------------------------------------
# FX5.py เป็น "source of truth" ของ config (FXCON5.py -> MPN_CONFIG.py)
# และมี engine/helper ที่ EA ใช้ซ้ำได้ (DiffEq, Quantum, Technical, Scanner)
# หมายเหตุ: FX5.py มี main() ของตัวเอง — import แล้วจะไม่รัน main()
#           เพราะถูกป้องกันด้วย if __name__ == "__main__"
FX5_AVAILABLE = False
FX5_CONFIG_SOURCE = None
FX5_MAGIC = None
FX5_SYMBOLS = {}
FX5_ASSET_PARAMS = {}
FX5_GLOBAL_DIRECTION = None
FX5_ENGINES = {}
FX5_SYMBOL_DB_AVAILABLE = False
FX5_SYMBOL_DB_PATH = None
FX5_SYMBOL_DB_SUMMARY = {}

try:
    import FX5

    FX5_AVAILABLE = True
    FX5_CONFIG_SOURCE = getattr(FX5, "CONFIG_SOURCE", None)
    FX5_MAGIC = getattr(FX5, "MAGIC", None)
    FX5_SYMBOLS = getattr(FX5, "SYMBOLS_CONFIG", {}) or {}
    FX5_ASSET_PARAMS = getattr(FX5, "ASSET_PARAMS", {}) or {}
    FX5_GLOBAL_DIRECTION = getattr(FX5, "GLOBAL_DIRECTION", None)

    # --- VihokAI Symbol Database (symbols_master.json) ---
    FX5_SYMBOL_DB_AVAILABLE = bool(getattr(FX5, "SYMBOL_DB_AVAILABLE", False))
    FX5_SYMBOL_DB_PATH = getattr(FX5, "SYMBOL_DB_PATH", None)
    _get_db_summary = getattr(FX5, "get_symbol_db_summary", None)
    if callable(_get_db_summary):
        try:
            FX5_SYMBOL_DB_SUMMARY = _get_db_summary() or {}
        except Exception:
            FX5_SYMBOL_DB_SUMMARY = {}

    # Engine/helper ที่ FX5 โหลดไว้แล้ว (ใช้ซ้ำ ไม่ต้อง import ซ้ำ)
    FX5_ENGINES = {
        "DiffEqForexEngine": getattr(FX5, "DiffEqForexEngine", None),
        "QuantumForexEngine": getattr(FX5, "QuantumForexEngine", None),
        "QuantumAllIndicators": getattr(FX5, "QuantumAllIndicators", None),
        "TechnicalAnalyzer": getattr(FX5, "TechnicalAnalyzer", None),
        "SmartMoneyEA": getattr(FX5, "SmartMoneyEA", None),
        "DECoreEngine": getattr(FX5, "DECoreEngine", None),
        "CostGate": getattr(FX5, "CostGate", None),
        "GlobalScanner": getattr(FX5, "GlobalScanner", None),
    }

    # Helper functions จาก FX5 (multi-market aware)
    FX5_HELPERS = {
        "get_asset_config": getattr(FX5, "get_asset_config", None),
        "get_asset_params": getattr(FX5, "get_asset_params", None),
        "is_direction_allowed": getattr(FX5, "is_direction_allowed", None),
        "get_min_sl_distance": getattr(FX5, "get_min_sl_distance", None),
        "normalize_volume": getattr(FX5, "normalize_volume", None),
        "fetch_multi_tf_universal": getattr(FX5, "fetch_multi_tf_universal", None),
        "fetch_ohlcv_yfinance": getattr(FX5, "fetch_ohlcv_yfinance", None),
        "true_range_atr": getattr(FX5, "true_range_atr", None),
        "add_indicators": getattr(FX5, "add_indicators", None),
        "add_institutional_features": getattr(FX5, "add_institutional_features", None),
        "evaluate_bar": getattr(FX5, "evaluate_bar", None),
        "is_data_fresh": getattr(FX5, "is_data_fresh", None),
        "spread_ok": getattr(FX5, "spread_ok", None),
        "adjust_sl_distance": getattr(FX5, "adjust_sl_distance", None),
        "adjust_tp_distance": getattr(FX5, "adjust_tp_distance", None),
        "sync_symbols_from_master": getattr(FX5, "sync_symbols_from_master", None),
        "get_symbol_db_summary": getattr(FX5, "get_symbol_db_summary", None),
    }

    print(f"✅ Loaded FX5.py — config={FX5_CONFIG_SOURCE}, "
          f"magic={FX5_MAGIC}, symbols={len(FX5_SYMBOLS)}")
    print(f"   FX5 engines: "
          f"DiffEq={'Yes' if FX5_ENGINES['DiffEqForexEngine'] else 'No'}, "
          f"Quantum={'Yes' if FX5_ENGINES['QuantumForexEngine'] else 'No'}, "
          f"Technical={'Yes' if FX5_ENGINES['TechnicalAnalyzer'] else 'No'}, "
          f"MPN={'Yes' if FX5_ENGINES['SmartMoneyEA'] else 'No'}")
    if FX5_SYMBOL_DB_AVAILABLE:
        _by_mkt = FX5_SYMBOL_DB_SUMMARY.get("by_market", {}) or {}
        print(f"   📚 Symbol DB: {Path(FX5_SYMBOL_DB_PATH).name if FX5_SYMBOL_DB_PATH else 'symbols_master.json'} "
              f"— {FX5_SYMBOL_DB_SUMMARY.get('total', len(FX5_SYMBOLS))} symbols / {len(_by_mkt)} markets")
        if _by_mkt:
            print(f"      {_by_mkt}")
    else:
        print("   📚 Symbol DB: ไม่พบ symbols_master.json (ใช้ลิสต์จาก config)")
except ImportError as e_fx5:
    FX5_HELPERS = {}
    print(f"⚠️ FX5.py not available ({e_fx5}). "
          f"EA จะทำงานแบบ standalone (ใช้ MPN_CONFIG.py เท่านั้น)")
except Exception as e_fx5:
    FX5_HELPERS = {}
    print(f"⚠️ FX5.py load error ({e_fx5}). EA จะทำงานแบบ standalone")

# ------------------------------------------------------------
# IMPORT EXTERNAL ANALYSIS MODULES (all available)
# ------------------------------------------------------------
_TECH_AVAILABLE = False
_QUANTUM_AVAILABLE = False
_DIFFEQ_AVAILABLE = False
_ONCHAIN_AVAILABLE = False
_HARMONIC_AVAILABLE = False

try:
    from technical_analyzer import TechnicalAnalyzer
    _TECH_AVAILABLE = True
    print("✅ TechnicalAnalyzer loaded")
except ImportError as e:
    print(f"⚠️ TechnicalAnalyzer not available: {e}")

try:
    from quantum_forex_engine import QuantumForexEngine
    _QUANTUM_AVAILABLE = True
    print("✅ QuantumForexEngine loaded")
except ImportError as e:
    print(f"⚠️ QuantumForexEngine not available: {e}")

try:
    from diffEq_forex import DiffEqForexEngine
    _DIFFEQ_AVAILABLE = True
    print("✅ DiffEqForexEngine loaded")
except ImportError as e:
    print(f"⚠️ DiffEqForexEngine not available: {e}")

try:
    from difgeq_all_indicators import QuantumAllIndicators as DiffEqAllIndicators
    _DIFFEQ_IND_AVAILABLE = True
    print("✅ difgeq_all_indicators (QuantumAllIndicators) loaded")
except Exception as e:
    _DIFFEQ_IND_AVAILABLE = False
    print(f"⚠️ difgeq_all_indicators not available: {e}")

try:
    from OnchainMT5Indicators import OnChainEnhancer
    _ONCHAIN_AVAILABLE = True
    print("✅ OnChainEnhancer loaded")
except ImportError as e:
    print(f"⚠️ OnChainEnhancer not available: {e}")

try:
    from Harmonic3_PRO import Harmonic3PRO
    _HARMONIC_AVAILABLE = True
    print("✅ Harmonic3PRO loaded")
except ImportError as e:
    print(f"⚠️ Harmonic3PRO not available: {e}")

# --- AI Context Bridge ---
try:
    from ai_context_loader import build_ai_payload
    from ai_bridge import call_ai, merge_with_signal
    _AI_BRIDGE_AVAILABLE = True
    print("✅ AI Context Bridge loaded")
except ImportError as e:
    _AI_BRIDGE_AVAILABLE = False
    print(f"⚠️ AI Context Bridge not available: {e}")

# --- fx-candlestick-system v1 scanner (candlestick_scanner5) ---
_CANDLE_EA_AVAILABLE = False
get_ea_candlestick_signal = None
load_ea_signal = None
try:
    from candlestick_scanner5 import get_ea_candlestick_signal, load_ea_signal
    _CANDLE_EA_AVAILABLE = True
    print("✅ candlestick_scanner5 (fx-candlestick-system-v1) loaded")
except Exception as e:
    print(f"⚠️ candlestick_scanner5 not available: {e}")

# ------------------------------------------------------------
# State file management
# ------------------------------------------------------------
STATE_DIR = Path(__file__).parent / "bot_states"
STATE_DIR.mkdir(parents=True, exist_ok=True)
STATE_FILE = STATE_DIR / f"mpn_state_{CONFIG['magic']}.json"

def write_state(score, last_signals, positions, account):
    try:
        my_positions = []
        if positions:
            for p in positions:
                if p.magic == CONFIG["magic"] or (CONFIG.get("manage_manual_orders", False) and p.magic == 0):
                    my_positions.append({
                        "symbol": p.symbol,
                        "type": "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL",
                        "volume": p.volume,
                        "price_open": p.price_open,
                        "price_current": p.price_current,
                        "profit": round(p.profit, 2),
                        "time": datetime.fromtimestamp(p.time).strftime('%H:%M'),
                        "magic": p.magic
                    })
        state = {
            "timestamp": datetime.now().isoformat(),
            "current_score": float(score),
            "bot_running": True,
            "last_signals": last_signals[:10],
            "positions": my_positions,
            "account": account
        }
        tmp = STATE_FILE.with_suffix(".tmp")
        with open(tmp, 'w') as f:
            json.dump(state, f, indent=2)
        tmp.replace(STATE_FILE)
    except Exception as e:
        if CONFIG.get("debug"):
            print(f"⚠️ State write error: {e}")

# ------------------------------------------------------------
# External signal aggregator (enhanced with all systems)
# ------------------------------------------------------------
def get_external_signal(df, tech_analyzer=None, quantum_engine=None,
                        diffeq_engine=None, onchain_enhancer=None,
                        harmonic_engine=None, diffeq_ind_engine=None):
    """
    Aggregates signals from TechnicalAnalyzer, QuantumForexEngine, DiffEqForexEngine,
    difgeq_all_indicators (QuantumAllIndicators), OnChainEnhancer, and Harmonic3PRO.
    Returns dict with 'signal' (-1,0,1) and 'confidence' (0-100).
    """
    signals = []
    confs = []

    if tech_analyzer is not None:
        try:
            res = tech_analyzer.full_analysis()
            sig = 1 if res['decision'] == 'BUY' else (-1 if res['decision'] == 'SELL' else 0)
            conf = res.get('confidence', 0)
            signals.append(sig)
            confs.append(conf)
        except Exception as e:
            if CONFIG.get('debug'):
                print(f"   TechnicalAnalyzer error: {e}")

    if quantum_engine is not None:
        try:
            res = quantum_engine.compute_weighted_score(df)
            sig = 1 if res['decision'] == 'BUY' else (-1 if res['decision'] == 'SELL' else 0)
            conf = res.get('confidence', 0)
            signals.append(sig)
            confs.append(conf)
        except Exception as e:
            if CONFIG.get('debug'):
                print(f"   QuantumForexEngine error: {e}")

    if diffeq_engine is not None:
        try:
            res = diffeq_engine.compute_weighted_score(df)
            sig = 1 if res['decision'] == 'BUY' else (-1 if res['decision'] == 'SELL' else 0)
            conf = res.get('confidence', 0)
            signals.append(sig)
            confs.append(conf)
        except Exception as e:
            if CONFIG.get('debug'):
                print(f"   DiffEqForexEngine error: {e}")

    if diffeq_ind_engine is not None:
        try:
            res = diffeq_ind_engine.compute_weighted_score(df)
            sig = int(res.get('signal', 0))
            conf = float(res.get('confidence', 0))
            if sig != 0:
                signals.append(sig)
                confs.append(conf)
        except Exception as e:
            if CONFIG.get('debug'):
                print(f"   difgeq_all_indicators error: {e}")

    if onchain_enhancer is not None:
        try:
            bias = onchain_enhancer.get_onchain_bias(df)
            sig = 1 if bias > 0.1 else (-1 if bias < -0.1 else 0)
            conf = min(100, abs(bias) * 200)
            signals.append(sig)
            confs.append(conf)
        except Exception as e:
            if CONFIG.get('debug'):
                print(f"   OnChainEnhancer error: {e}")

    if harmonic_engine is not None:
        try:
            res = harmonic_engine.analyze(df)
            sig = res.get('signal', 0)
            conf = res.get('confidence', 0)
            if sig != 0:
                signals.append(sig)
                confs.append(conf)
        except Exception as e:
            if CONFIG.get('debug'):
                print(f"   Harmonic3PRO error: {e}")

    if not signals:
        return {'signal': 0, 'confidence': 0}

    # Weighted average by confidence
    total_conf = sum(confs)
    if total_conf == 0:
        return {'signal': 0, 'confidence': 0}

    weighted_sig = sum(s * c for s, c in zip(signals, confs)) / total_conf
    final_sig = 1 if weighted_sig > 0.3 else (-1 if weighted_sig < -0.3 else 0)
    final_conf = min(100, total_conf / len(signals))

    return {'signal': final_sig, 'confidence': final_conf}

# ------------------------------------------------------------
# Legacy (Candlestick + SMC) signal for the EA
# ------------------------------------------------------------
def get_legacy_signal(symbol, df_m1):
    """[v3.8] Evaluate the Legacy/SMC block from CONFIG on M1.

    This is the same evaluate_bar() engine used by FX5.py, so these config keys
    now affect the EA too:
      use_legacy, legacy_min_score, legacy_weight (used in combine),
      use_favorite, use_bullish, use_bearish, use_confirmation,
      use_institutional, use_volume_confirm, use_atr_filter, use_trend_filter,
      weight_bos/choch/sweep/ob/fvg/trend/candle, fast_ma, slow_ma,
      ma_method, atr_threshold_points, atr_period, use_math_enhance
    Returns (signal, confidence, decision, patterns).
    """
    if not CONFIG.get("use_legacy", True):
        return 0, 0, "HOLD", []
    helpers = FX5_HELPERS or {}
    required = ("add_institutional_features", "true_range_atr", "evaluate_bar")
    if not all(helpers.get(k) for k in required):
        return 0, 0, "HOLD", []
    try:
        d = df_m1.copy()
        # add_institutional_features ใช้ชื่อ tick_volume แต่ fetch_data เปลี่ยนเป็น volume
        if "tick_volume" not in d.columns and "volume" in d.columns:
            d["tick_volume"] = d["volume"]
        d = helpers["add_institutional_features"](d)
        d = helpers["true_range_atr"](d, int(CONFIG.get("atr_period", 14)))
        i = len(d) - 2
        if i < 2:
            return 0, 0, "HOLD", []
        info = mt5.symbol_info(symbol)
        point = info.point if info else 0.0001
        evaluate_bar = helpers["evaluate_bar"]
        buy_score, sell_score, patterns = evaluate_bar(
            d["open"].values, d["high"].values, d["low"].values,
            d["close"].values, d["tick_volume"].values.astype(int),
            d["atr"].values, d["ema20"].values, d["ema50"].values,
            i, point,
            CONFIG.get("use_favorite", True),
            CONFIG.get("use_bullish", True),
            CONFIG.get("use_bearish", True),
            CONFIG.get("use_confirmation", True),
            CONFIG.get("use_institutional", True),
            CONFIG.get("use_trend_filter", True),
            CONFIG.get("use_volume_confirm", False),
            CONFIG.get("use_atr_filter", False),
            d["vel"].values if "vel" in d.columns else None,
            d["acc"].values if "acc" in d.columns else None,
            d["curvature"].values if "curvature" in d.columns else None,
        )
        min_score = int(CONFIG.get("legacy_min_score", CONFIG.get("min_score", 4)))
        total = buy_score + sell_score
        if buy_score > sell_score and buy_score >= min_score:
            decision, signal = "BUY", 1
            confidence = int(round(buy_score / total * 100)) if total else 0
        elif sell_score > buy_score and sell_score >= min_score:
            decision, signal = "SELL", -1
            confidence = int(round(sell_score / total * 100)) if total else 0
        else:
            decision, signal, confidence = "HOLD", 0, 0
        return signal, confidence, decision, patterns
    except Exception as e:
        if CONFIG.get("debug"):
            print(f"   ⚠️ Legacy signal error {symbol}: {e}")
        return 0, 0, "HOLD", []

# ------------------------------------------------------------
# Helper functions (SL/TP, Risk Management, Order Execution)
# ------------------------------------------------------------
# รายชื่อ crypto ที่รองรับ (MT5 broker CFDs) — ใช้ร่วมกันหลายฟังก์ชัน
CRYPTO_SYMBOLS = {
    'BTCUSD', 'ETHUSD', 'SOLUSD', 'XRPUSD', 'ADAUSD', 'DOTUSD',
    'UNIUSD', 'LTCUSD', 'BCHUSD', 'LINKUSD', 'MATICUSD', 'AVAXUSD',
    # [v1.1] เพิ่มจาก VihokAI Symbol Database
    'BNBUSD', 'DOGEUSD', 'TONUSD',
}

# [v1.1] Commodity ที่ไม่ใช่ทอง — ใช้ค่า SL/spread/pip แยกจาก forex
COMMODITY_SYMBOLS = {
    'XAGUSD', 'XPTUSD', 'XPDUSD', 'USOUSD', 'UKOUSD', 'NGAS',
    'COPPER', 'WHEAT', 'CORN', 'SOYBEAN', 'COFFEE', 'SUGAR',
}

def is_crypto_symbol(symbol):
    """True ถ้า symbol เป็น crypto — ตรวจจาก SYMBOLS_CONFIG ก่อน แล้ว fallback เป็นรายชื่อ"""
    cfg = FX5_SYMBOLS.get(symbol) if FX5_SYMBOLS else None
    if cfg and cfg.get("type") == "crypto":
        return True
    return symbol in CRYPTO_SYMBOLS

def is_commodity_symbol(symbol):
    """True ถ้า symbol เป็น commodity (non-gold) — ตรวจจาก SYMBOLS_CONFIG ก่อน"""
    cfg = FX5_SYMBOLS.get(symbol) if FX5_SYMBOLS else None
    if cfg and cfg.get("type") == "commodity":
        return True
    return symbol in COMMODITY_SYMBOLS

def get_min_sl_pips(symbol):
    """Return minimum SL distance in pips (10 points per pip)"""
    if not CONFIG.get("use_min_sl", True):
        return 0
    
    # Gold
    if symbol in ['XAUUSD','XAUJPY','XAUEUR','GAUUSD','XAUCNH']:
        return 150   # 15 USD
    
    # Cryptocurrencies
    if is_crypto_symbol(symbol):
        return 500   # 50 USD
    
    # [v1.1] Commodity (non-gold) — ระยะ SL กว้างกว่า forex
    if is_commodity_symbol(symbol):
        return 100   # 10.0 pips
    
    # JPY pairs
    if symbol.endswith('JPY'):
        return 36    # 3.6 pip
    
    # Exotics
    if symbol in ['USDTHB', 'USDCNH', 'USDSEK']:
        return 50    # 5.0 pips
    
    # Cross pairs
    cross = ['EURAUD', 'GBPAUD', 'EURCAD', 'GBPCAD', 'AUDCAD', 'AUDNZD', 'EURGBP']
    if symbol in cross:
        return 36    # 3.6 pips
    
    # Majors
    if symbol in ['EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD', 'USDCAD', 'USDCHF']:
        return 36    # 3.6 pips
    
    return 36

def get_max_spread_points(symbol):
    """Return max allowed spread in points"""
    if symbol in ['EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD', 'USDCAD', 'USDCHF']:
        return 30
    if symbol.endswith('JPY') or symbol in ['EURAUD', 'GBPAUD', 'EURCAD', 'GBPCAD', 'AUDCAD', 'AUDNZD', 'EURGBP']:
        return 50
    if symbol in ['USDTHB', 'USDCNH', 'USDSEK']:
        return 100
    if symbol in ['XAUUSD','XAUJPY','XAUEUR','GAUUSD','XAUCNH']:
        return 600
    if is_crypto_symbol(symbol):
        return 2500
    # [v1.1] Commodity (non-gold) — spread กว้างกว่า forex
    if is_commodity_symbol(symbol):
        return 400
    return 200

def get_point_value(symbol):
    """Return account-currency value of ONE point, for 1.00 lot.

    Derived from the broker's tick data so 4-digit/5-digit, JPY quotes,
    gold, commodities and crypto are all handled correctly:
        value_per_point = trade_tick_value * (point / trade_tick_size)

    (The old get_pip_value() returned 10.0 for FX, which is the value of one
    PIP on a 5-digit symbol — it undersized every FX lot by 10x.)
    """
    info = mt5.symbol_info(symbol)
    if info and info.trade_tick_value > 0 and info.trade_tick_size > 0:
        return info.trade_tick_value * (info.point / info.trade_tick_size)

    print(f"   ⚠️ {symbol}: no tick value from broker, using heuristic sizing")
    digits = info.digits if info else 5
    if symbol in ['XAUUSD', 'XAUJPY', 'XAUEUR', 'GAUUSD', 'XAUCNH']:
        return 1.0
    if is_crypto_symbol(symbol):
        return 1.0
    # [v1.1] Commodity (non-gold)
    if is_commodity_symbol(symbol):
        return 1.0
    return 1.0 if digits in (3, 5) else 10.0

def normalize_lot(symbol, lot):
    info = mt5.symbol_info(symbol)
    if not info: return lot
    lot = max(info.volume_min, min(lot, info.volume_max))
    step = info.volume_step
    return round(lot / step) * step

def get_atr(symbol, timeframe, period=14, bars=100):
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
    if rates is None or len(rates) < period:
        return 0.001
    df = pd.DataFrame(rates)
    tr1 = df['high'] - df['low']
    tr2 = abs(df['high'] - df['close'].shift())
    tr3 = abs(df['low'] - df['close'].shift())
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(period).mean().iloc[-1]
    return atr if atr > 0 else 0.001

def get_htf_trend_bias(symbol):
    """[v3.8] Higher-timeframe trend filter.

    Returns (bias, detail) where bias is:
      1  = EMA20 > EMA50 and price above EMA50 (bullish)
     -1  = EMA20 < EMA50 and price below EMA50 (bearish)
      0  = sideways / not enough data
    The EA still scans M1 for entries, but entries must agree with this trend.
    """
    tf_name = CONFIG.get("entry_htf_timeframe", "M15")
    tf = SCALPER_TIMEFRAMES.get(tf_name, SCALPER_TIMEFRAMES.get("M15", mt5.TIMEFRAME_M15))
    fast_n = int(CONFIG.get("entry_htf_ema_fast", 20))
    slow_n = int(CONFIG.get("entry_htf_ema_slow", 50))
    df = fetch_data(symbol, tf, max(slow_n + 50, 120))
    if df is None or len(df) < slow_n + 5:
        return 0, f"{tf_name}: not enough data"
    close = df["close"]
    ema_fast = close.ewm(span=fast_n, adjust=False).mean().iloc[-1]
    ema_slow = close.ewm(span=slow_n, adjust=False).mean().iloc[-1]
    last = close.iloc[-1]
    if ema_fast > ema_slow and last > ema_slow:
        return 1, f"{tf_name} EMA{fast_n}/{slow_n} bullish"
    if ema_fast < ema_slow and last < ema_slow:
        return -1, f"{tf_name} EMA{fast_n}/{slow_n} bearish"
    return 0, f"{tf_name} EMA{fast_n}/{slow_n} sideways"

def spread_ok(symbol, max_points):
    tick = mt5.symbol_info_tick(symbol)
    info = mt5.symbol_info(symbol)
    if not tick or not info: return False
    return (tick.ask - tick.bid) / info.point <= max_points

def margin_ok(symbol, side, lot):
    acc = mt5.account_info()
    if not acc: return True
    free = acc.margin_free
    if free <= 0: return False
    info = mt5.symbol_info(symbol)
    tick = mt5.symbol_info_tick(symbol)
    if not info or not tick: return False
    price = tick.ask if side == "BUY" else tick.bid
    margin = mt5.order_calc_margin(mt5.ORDER_TYPE_BUY if side=="BUY" else mt5.ORDER_TYPE_SELL,
                                   symbol, lot, price)
    if margin is None:
        margin = (lot * info.trade_contract_size * price) / acc.leverage
    return free >= margin * 1.1

def get_filling(symbol):
    info = mt5.symbol_info(symbol)
    if not info: return mt5.ORDER_FILLING_IOC
    if info.filling_mode & 1: return mt5.ORDER_FILLING_FOK
    if info.filling_mode & 2: return mt5.ORDER_FILLING_IOC
    return mt5.ORDER_FILLING_RETURN

def send_market_order(symbol, side, sl, tp, lot, magic, min_allowed, dev=20):
    """ส่งออเดอร์ — สำเร็จคืน ticket (int), ไม่สำเร็จคืน None"""
    info = mt5.symbol_info(symbol)
    if not info or info.trade_mode != mt5.SYMBOL_TRADE_MODE_FULL: return None
    tick = mt5.symbol_info_tick(symbol)
    if not tick: return None
    price = tick.ask if side == "BUY" else tick.bid
    order_type = mt5.ORDER_TYPE_BUY if side=="BUY" else mt5.ORDER_TYPE_SELL
    point = info.point
    # Ensure SL/TP are properly separated
    if side == "BUY":
        if price - sl < min_allowed:
            sl = price - min_allowed
        if tp - price < min_allowed:
            tp = price + min_allowed
        if sl >= tp:
            sl = price - max(min_allowed, point * 20)
            tp = price + max(min_allowed, point * 20)
    else:
        if sl - price < min_allowed:
            sl = price + min_allowed
        if price - tp < min_allowed:
            tp = price - min_allowed
        if sl <= tp:
            sl = price + max(min_allowed, point * 20)
            tp = price - max(min_allowed, point * 20)

    sl = round(sl, info.digits)
    tp = round(tp, info.digits)
    lot = normalize_lot(symbol, lot)

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol, "volume": lot, "type": order_type, "price": price,
        "sl": sl, "tp": tp, "deviation": dev, "magic": magic,
        "comment": "MPN_EA", "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": get_filling(symbol),
    }
    res = mt5.order_send(request)
    if res and res.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"✅ {side} {symbol} @ {price:.5f} | SL:{sl:.5f} TP:{tp:.5f} Lot:{lot} | ticket={res.order}")
        return res.order  # ticket จริงจาก MT5 (สำคัญสำหรับ map กลับไปที่ ai_signals row)
    if CONFIG.get("debug"):
        print(f"❌ Order failed: {res.comment if res else '?'} ({res.retcode if res else -1})")
    return None

def close_position(pos, reason):
    if pos.magic != CONFIG["magic"] and not (CONFIG.get("manage_manual_orders", False) and pos.magic == 0):
        return False
    tick = mt5.symbol_info_tick(pos.symbol)
    if not tick: return False
    price = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
    order_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
    req = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": pos.symbol, "volume": pos.volume,
        "type": order_type, "position": pos.ticket, "price": price, "deviation": 20,
        "magic": pos.magic, "comment": f"X{reason}",
        "type_time": mt5.ORDER_TIME_GTC, "type_filling": get_filling(pos.symbol),
    }
    res = mt5.order_send(req)
    if res and res.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"🚪 Closed {pos.symbol} ({reason})")
        return True
    return False

def modify_sl_tp(pos, new_sl, new_tp=None):
    req = {
        "action": mt5.TRADE_ACTION_SLTP,
        "position": pos.ticket,
        "sl": round(float(new_sl), 5),
    }
    if new_tp is not None:
        req["tp"] = round(float(new_tp), 5)
    else:
        req["tp"] = pos.tp
    res = mt5.order_send(req)
    if res and res.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"  🔒 {pos.symbol} SL moved to {new_sl:.5f}" + (f" TP:{new_tp:.5f}" if new_tp else ""))
        return True
    return False

def modify_sl(pos, new_sl):
    return modify_sl_tp(pos, new_sl, None)

def close_half(pos, reason):
    if pos.magic != CONFIG["magic"] and not (CONFIG.get("manage_manual_orders", False) and pos.magic == 0):
        return False
    half = normalize_lot(pos.symbol, pos.volume / 2)
    if half <= 0: return False
    tick = mt5.symbol_info_tick(pos.symbol)
    if not tick: return False
    price = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
    order_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
    req = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": pos.symbol, "volume": half,
        "type": order_type, "position": pos.ticket, "price": price, "deviation": 20,
        "magic": pos.magic, "comment": f"Half{reason}",
        "type_time": mt5.ORDER_TIME_GTC, "type_filling": get_filling(pos.symbol),
    }
    res = mt5.order_send(req)
    if res and res.retcode == mt5.TRADE_RETCODE_DONE:
        print(f"✂️ Closed half of {pos.symbol} ({reason}) @ {price:.5f}")
        return True
    return False

def is_trading_session():
    if not CONFIG.get("session_filter", False):
        return True
    now = datetime.now(timezone.utc).time()
    l_start = datetime.strptime(CONFIG["london_start"], "%H:%M").time()
    l_end   = datetime.strptime(CONFIG["london_end"], "%H:%M").time()
    n_start = datetime.strptime(CONFIG["ny_start"], "%H:%M").time()
    n_end   = datetime.strptime(CONFIG["ny_end"], "%H:%M").time()
    return (l_start <= now <= l_end) or (n_start <= now <= n_end)

def fetch_data(symbol, timeframe, bars=300):
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
    if rates is None or len(rates) == 0:
        return None
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df.set_index('time', inplace=True)
    df.rename(columns={'open':'open','high':'high','low':'low',
                       'close':'close','tick_volume':'tick_volume'}, inplace=True)
    # Rename tick_volume to volume for compatibility with external analyzers
    if 'tick_volume' in df.columns:
        df.rename(columns={'tick_volume': 'volume'}, inplace=True)
    return df

def get_positions_to_manage(symbol=None):
    if symbol:
        positions = mt5.positions_get(symbol=symbol)
    else:
        positions = mt5.positions_get()
    if not positions:
        return []
    manage_manual = CONFIG.get("manage_manual_orders", False)
    result = []
    for pos in positions:
        if pos.magic == CONFIG["magic"]:
            result.append(pos)
        elif manage_manual and pos.magic == 0:
            result.append(pos)
    return result

# ------------------------------------------------------------
# Apply SL/TP rules to existing positions (EA + Manual)
# ------------------------------------------------------------
def apply_new_rules_to_existing_positions():
    print("\n" + "="*60)
    print("🔄 Applying new SL/TP rules to ALL existing positions...")
    print(f"   Manage Manual Orders: {CONFIG.get('manage_manual_orders', False)}")
    
    positions = mt5.positions_get()
    if not positions:
        print("   ✅ No existing positions found.")
        print("="*60 + "\n")
        return

    manage_manual = CONFIG.get("manage_manual_orders", False)
    my_positions = []
    for p in positions:
        if p.magic == CONFIG["magic"]:
            my_positions.append(p)
        elif manage_manual and p.magic == 0:
            my_positions.append(p)
    
    if not my_positions:
        print("   ✅ No positions to update (EA or manual).")
        print("="*60 + "\n")
        return

    print(f"   📊 Found {len(my_positions)} positions to update.")
    updated_count = 0
    failed_count = 0
    skipped_count = 0
    
    for pos in my_positions:
        symbol = pos.symbol
        info = mt5.symbol_info(symbol)
        if not info:
            print(f"   ❌ Cannot get symbol info for {symbol}")
            failed_count += 1
            continue
        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            print(f"   ❌ Cannot get tick info for {symbol}")
            failed_count += 1
            continue
        point = info.point
        atr_val = get_atr(symbol, SCALPER_TIMEFRAMES["M15"], CONFIG.get("atr_period", 14))
        sl_atr_mult = CONFIG.get("sl_atr_mult", 1.2)
        safe_sl_dist = atr_val * sl_atr_mult
        min_pips = get_min_sl_pips(symbol)
        min_sl_dist_points = min_pips * 10 * point
        broker_min_stop = info.trade_stops_level * point
        min_allowed = max(broker_min_stop, min_sl_dist_points, point * 20)
        if safe_sl_dist < min_allowed:
            safe_sl_dist = min_allowed
            print(f"   📌 {symbol} SL forced to {min_allowed/point:.1f} points")
        risk_reward = CONFIG.get("risk_reward", 1.0)
        if pos.type == mt5.POSITION_TYPE_BUY:
            current_price = tick.bid
            new_sl = current_price - safe_sl_dist
            new_tp = current_price + safe_sl_dist * risk_reward
        else:
            current_price = tick.ask
            new_sl = current_price + safe_sl_dist
            new_tp = current_price - safe_sl_dist * risk_reward
        if pos.type == mt5.POSITION_TYPE_BUY:
            if new_sl >= new_tp or (new_tp - new_sl) < min_allowed:
                new_sl = current_price - max(min_allowed, point * 20)
                new_tp = current_price + max(min_allowed, point * 20)
        else:
            if new_sl <= new_tp or (new_sl - new_tp) < min_allowed:
                new_sl = current_price + max(min_allowed, point * 20)
                new_tp = current_price - max(min_allowed, point * 20)
        new_sl = round(new_sl, info.digits)
        new_tp = round(new_tp, info.digits)
        
        sl_diff = abs(new_sl - pos.sl) if pos.sl else 999
        tp_diff = abs(new_tp - pos.tp) if pos.tp else 999
        if sl_diff < point * 2 and tp_diff < point * 2:
            print(f"   ⏭️  {symbol} Ticket:{pos.ticket} - SL/TP already optimal, skipping.")
            skipped_count += 1
            continue
        
        print(f"   📝 Modifying {symbol} Ticket:{pos.ticket} | Magic:{pos.magic}")
        print(f"      Old SL:{pos.sl:.5f} TP:{pos.tp:.5f} -> New SL:{new_sl:.5f} TP:{new_tp:.5f}")
        
        if modify_sl_tp(pos, new_sl, new_tp):
            updated_count += 1
        else:
            print(f"   ❌ Update failed!")
            failed_count += 1
    
    print(f"\n✅ Done! Updated: {updated_count}, Skipped: {skipped_count}, Failed: {failed_count}")
    print("="*60 + "\n")

# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------
def main():
    if not connect():
        print("❌ MT5 connection failed. Exiting.")
        return
    acc = mt5.account_info()
    if not acc:
        print("❌ No account info after connection.")
        return
    print(f"Connected. Balance: {acc.balance:.2f}, Equity: {acc.equity:.2f}")
    print(f"Manage Manual Orders: {CONFIG.get('manage_manual_orders', False)}")

    # Select เฉพาะ symbol ที่เทรดผ่าน MT5 (forex/commodity)
    # หุ้น/ดัชนี global เป็น data_source=yfinance — ไม่มีใน MT5 เลยไม่ต้อง select
    # (เดิมพยายาม select ทุกตัว ทำให้ log เต็มไปด้วย "Cannot select symbol" ~110 บรรทัด)
    mt5_selected = 0
    yf_skipped = 0
    mt5_failed = []
    for sym in CONFIG["symbols"]:
        if FX5_SYMBOLS.get(sym, {}).get("data_source") == "yfinance":
            yf_skipped += 1
            continue
        if not mt5.symbol_select(sym, True):
            mt5_failed.append(sym)
        else:
            mt5_selected += 1
    if mt5_failed:
        print(f"⚠️ Cannot select {len(mt5_failed)} MT5 symbols: {mt5_failed}")
    print(f"\n   📊 MT5 symbols: {mt5_selected} | yfinance symbols (ข้าม — ไม่ใช่ MT5): {yf_skipped}")

    # Initialize MPN SmartMoneyEA
    ea = SmartMoneyEA(CONFIG)
    print(f"MPN_EA (MarketPulse Nexus) started. Magic: {CONFIG['magic']}")
    _mp = CONFIG.get('max_positions', 0)
    _cap = CONFIG.get('max_total_positions_broker', 0) or 0
    _eff = _cap if (_cap and (_mp <= 0 or _cap < _mp)) else _mp
    print(f"📊 Position limits: max_positions={_mp} broker_cap={_cap} -> effective={_eff if _eff > 0 else 'unlimited'}")
    print(f"📄 EA config source: {CONFIG_SOURCE} "
          f"({len(CONFIG.get('symbols', []))} symbols, "
          f"risk={CONFIG.get('risk_per_trade', 0.01)*100:.2f}%, "
          f"sl_atr={CONFIG.get('sl_atr_mult', 1.2)})")

    # FX5 integration status
    if FX5_AVAILABLE:
        print(f"🔗 FX5.py linked — config={FX5_CONFIG_SOURCE}, "
              f"magic={FX5_MAGIC}, symbols={len(FX5_SYMBOLS)}")
        if FX5_MAGIC is not None and FX5_MAGIC != CONFIG.get("magic"):
            print(f"   ⚠️ Magic mismatch: EA={CONFIG.get('magic')} vs FX5={FX5_MAGIC} "
                  f"(EA ใช้ magic ของตัวเอง)")
        if FX5_CONFIG_SOURCE and CONFIG_SOURCE and FX5_CONFIG_SOURCE != CONFIG_SOURCE:
            print(f"   ⚠️ Config mismatch: EA={CONFIG_SOURCE} vs FX5={FX5_CONFIG_SOURCE} "
                  f"(ควรเป็นไฟล์เดียวกัน)")
        else:
            print(f"   ✅ Config aligned: ทั้ง EA และ FX5 ใช้ {CONFIG_SOURCE}")

        # VihokAI Symbol Database status
        if FX5_SYMBOL_DB_AVAILABLE:
            _by_mkt = FX5_SYMBOL_DB_SUMMARY.get("by_market", {}) or {}
            _db_name = Path(FX5_SYMBOL_DB_PATH).name if FX5_SYMBOL_DB_PATH else "symbols_master.json"
            print(f"   📚 Symbol DB: {_db_name} — "
                  f"{FX5_SYMBOL_DB_SUMMARY.get('total', len(FX5_SYMBOLS))} symbols / "
                  f"{len(_by_mkt)} markets")
            if _by_mkt:
                print(f"      {_by_mkt}")
        else:
            print("   📚 Symbol DB: ไม่พบ symbols_master.json (ใช้ลิสต์จาก config)")
    else:
        print("⚠️ FX5.py not linked — running standalone (MPN_CONFIG.py only)")

    # Initialize external analyzers if available and enabled
    tech_analyzer = None
    quantum_engine = None
    diffeq_engine = None
    diffeq_ind_engine = None
    onchain_enhancer = None
    harmonic_engine = None
    use_external = CONFIG.get('use_external_signals', True)

    if use_external:
        if _TECH_AVAILABLE:
            print("✅ TechnicalAnalyzer ready (per symbol)")

        if _QUANTUM_AVAILABLE:
            try:
                quantum_engine = QuantumForexEngine()
                print("✅ QuantumForexEngine ready")
            except Exception as e:
                print(f"⚠️ QuantumForexEngine init error: {e}")

        if _DIFFEQ_AVAILABLE:
            try:
                diffeq_engine = DiffEqForexEngine()
                print("✅ DiffEqForexEngine ready")
            except Exception as e:
                print(f"⚠️ DiffEqForexEngine init error: {e}")

        if _DIFFEQ_IND_AVAILABLE and CONFIG.get('use_diffeq_indicators', True):
            try:
                diffeq_ind_engine = DiffEqAllIndicators()
                print("✅ difgeq_all_indicators ready")
            except Exception as e:
                print(f"⚠️ difgeq_all_indicators init error: {e}")

        if _ONCHAIN_AVAILABLE:
            try:
                onchain_enhancer = OnChainEnhancer()
                print("✅ OnChainEnhancer ready")
            except Exception as e:
                print(f"⚠️ OnChainEnhancer init error: {e}")

        if _HARMONIC_AVAILABLE:
            try:
                harmonic_engine = Harmonic3PRO(config={'debug': CONFIG.get('debug', False)})
                print("✅ Harmonic3PRO ready")
            except Exception as e:
                print(f"⚠️ Harmonic3PRO init error: {e}")

    # Apply new SL/TP rules to existing positions
    # MPN_SKIP_STARTUP_SLTP=1 → ข้าม (ใช้ตอนทดสอบ AI pipeline เพราะลูปนี้
    # ใช้เวลา ~5 วิ/ออเดอร์ กับโปรตโฟลิโอขนาดใหญ่ ทำให้ไม่ทันถึงรอบ AI)
    if os.environ.get("MPN_SKIP_STARTUP_SLTP", "") == "1":
        print("⏭️ MPN_SKIP_STARTUP_SLTP=1 → skip startup SL/TP loop")
    else:
        apply_new_rules_to_existing_positions()

    print(f"\nRisk per trade: {CONFIG.get('risk_per_trade',0.01)*100:.2f}% of {CONFIG.get('risk_base','equity').upper()}")
    print(f"Risk/Reward: {CONFIG.get('risk_reward',1.5)}")
    print(f"SL ATR multiplier: {CONFIG.get('sl_atr_mult',1.2)}")
    print(f"Min Confidence: {CONFIG.get('min_confidence', 50)}%")
    print(f"Manage Manual Orders: {CONFIG.get('manage_manual_orders', False)}")
    print(f"Use External Signals: {use_external}")
    if use_external:
        print(f"  - TechnicalAnalyzer: {'Yes' if _TECH_AVAILABLE else 'No'}")
        print(f"  - QuantumForexEngine: {'Yes' if quantum_engine is not None else 'No'}")
        print(f"  - DiffEqForexEngine: {'Yes' if diffeq_engine is not None else 'No'}")
        print(f"  - difgeq_all_indicators: {'Yes' if diffeq_ind_engine is not None else 'No'}")
        print(f"  - OnChainEnhancer: {'Yes' if onchain_enhancer is not None else 'No'}")
        print(f"  - Harmonic3PRO: {'Yes' if harmonic_engine is not None else 'No'}")
    print("Heartbeat every 60 seconds.\n")

    last_trade = {}
    partial_done = set()   # [v3.9] tickets ที่ปิดครึ่งไม้ไปแล้ว (กันปิดซ้ำ)
    loop_counter = 0
    last_signals_history = []
    last_decision_state = {}
    # ticket → ai_signals row_id (จาก Worker) — ใช้ส่ง outcome ตอนปิดออเดอร์
    signal_ticket_map = {}

    while True:
        try:
            loop_counter += 1
            if loop_counter % 60 == 0:
                print(f"\n[HEARTBEAT] {datetime.now().strftime('%H:%M:%S')} - Scanning {len(CONFIG['symbols'])} symbols...\n", flush=True)

            if not is_trading_session():
                if loop_counter % 12 == 0:
                    print(f"⏳ Out of trading session, sleeping 30s...")
                time.sleep(30)
                continue

            for symbol in CONFIG["symbols"]:
                # yfinance symbols (หุ้น/ดัชนี) — fetch_data = MT5 จะ fail ทุกรอบ
                # ข้ามเพื่อไม่เปลืองเวลาสแกน + ไม่สแปม log (ถ้า FX5_SYMBOLS ว่าง = ไม่ข้ามอะไร)
                if FX5_SYMBOLS.get(symbol, {}).get("data_source") == "yfinance":
                    continue
                now = time.time()
                if now - last_trade.get(symbol, 0) < CONFIG.get("trade_cooldown_sec", 15):
                    continue

                print(f"\n🔄 Scanning {symbol} at {datetime.now().strftime('%H:%M:%S')}", flush=True)

                # Fetch M1 data (MPN works on M1)
                try:
                    df_m1 = fetch_data(symbol, SCALPER_TIMEFRAMES["M1"], 300)
                    if df_m1 is None:
                        print(f"   ⚠️ Cannot fetch M1 data for {symbol}")
                        time.sleep(0.1)
                        continue
                except Exception as e:
                    print(f"   ⚠️ Fetch error {symbol}: {e}")
                    time.sleep(0.1)
                    continue

                # ----- MPN SmartMoneyEA Analysis (primary) -----
                try:
                    res = ea.analyze(df_m1)
                    mpn_signal = res['signal']          # 1=BUY, -1=SELL, 0=HOLD
                    mpn_confidence = res['confidence']  # 0-100
                    mpn_decision = "BUY" if mpn_signal == 1 else ("SELL" if mpn_signal == -1 else "HOLD")
                except Exception as e:
                    print(f"   ⚠️ MPN analysis error {symbol}: {e}")
                    mpn_decision = "HOLD"
                    mpn_confidence = 0
                    mpn_signal = 0

                # ----- External Analysis (if enabled) -----
                ext_signal = 0
                ext_confidence = 0
                ext_decision = "HOLD"

                if use_external and (_TECH_AVAILABLE or quantum_engine is not None or diffeq_engine is not None or diffeq_ind_engine is not None or onchain_enhancer is not None or harmonic_engine is not None):
                    try:
                        # Instantiate TechnicalAnalyzer per symbol (requires DataFrame)
                        local_tech = None
                        if _TECH_AVAILABLE:
                            try:
                                local_tech = TechnicalAnalyzer(df_m1)
                            except Exception as e:
                                if CONFIG.get('debug'):
                                    print(f"   TechnicalAnalyzer init error: {e}")

                        # For Harmonic3PRO, we can use the same instance (stateless)
                        ext_result = get_external_signal(df_m1, local_tech, quantum_engine,
                                                         diffeq_engine, onchain_enhancer,
                                                         harmonic_engine, diffeq_ind_engine)
                        ext_signal = ext_result['signal']
                        ext_confidence = ext_result['confidence']
                        ext_decision = "BUY" if ext_signal == 1 else ("SELL" if ext_signal == -1 else "HOLD")
                    except Exception as e:
                        if CONFIG.get('debug'):
                            print(f"   ⚠️ External signal error {symbol}: {e}")

                # ----- Legacy (Candlestick + SMC) Analysis -----
                legacy_signal, legacy_confidence, legacy_decision, legacy_patterns = \
                    get_legacy_signal(symbol, df_m1)

                # ----- fx-candlestick-system v1 (candlestick_scanner5) -----
                candle_signal = 0
                candle_confidence = 0.0
                candle_decision = "HOLD"
                candle_pattern = None
                use_candle = bool(CONFIG.get("use_candlestick_ea", True))
                if use_candle and _CANDLE_EA_AVAILABLE:
                    try:
                        candle = None
                        if CONFIG.get("use_candlestick_signal_file", False):
                            candle = load_ea_signal(symbol, CONFIG.get("magic"))
                        if not candle or not candle.get("signal"):
                            candle = get_ea_candlestick_signal(
                                df_m1,
                                symbol=symbol,
                                magic=CONFIG.get("magic"),
                                min_reliability=CONFIG.get(
                                    "candlestick_min_reliability", "Low"
                                ),
                                config=CONFIG,
                                use_filters=CONFIG.get("candlestick_use_filters", False),
                            )
                        if candle:
                            candle_signal = int(candle.get("signal", 0))
                            candle_confidence = float(candle.get("confidence", 0.0))
                            candle_decision = candle.get("decision", "HOLD")
                            candle_pattern = candle.get("pattern")
                    except Exception as e:
                        if CONFIG.get("debug"):
                            print(f"   ⚠️ Candlestick scanner error {symbol}: {e}")

                # ----- Combine Signals -----
                final_signal = mpn_signal
                final_confidence = mpn_confidence
                final_decision = mpn_decision

                # Only combine if external is not neutral and has decent confidence
                if ext_signal != 0 and ext_confidence > 40:
                    if mpn_signal == 0:
                        # MPN neutral, use external if confident enough
                        if ext_confidence > 60:
                            final_signal = ext_signal
                            final_confidence = ext_confidence
                            final_decision = ext_decision
                    else:
                        # Both have signals
                        if mpn_signal == ext_signal:
                            # Agree: boost confidence
                            final_confidence = min(100, mpn_confidence + 0.2 * ext_confidence)
                        else:
                            # Disagree: check if external is very confident and MPN is weak
                            if ext_confidence > 70 and mpn_confidence < 60:
                                final_signal = 0  # HOLD
                                final_confidence = 0
                                final_decision = "HOLD"
                            else:
                                # Use MPN but reduce confidence
                                final_confidence = max(0, mpn_confidence - 20)

                # [v3.8] Legacy blend — legacy_weight มีผลจริง (agree=boost, opposite=penalty)
                # legacy alone ไม่เปิดไม้ ต้องมีทิศทางจาก MPN/External ก่อน
                legacy_weight = float(CONFIG.get("legacy_weight",
                                                  CONFIG.get("weight_legacy", 0.25)) or 0)
                if legacy_signal != 0 and legacy_weight > 0 and final_signal != 0:
                    if final_signal == legacy_signal:
                        final_confidence = min(100.0, final_confidence +
                                               legacy_confidence * legacy_weight)
                    else:
                        final_confidence = max(0.0, final_confidence -
                                               legacy_confidence * legacy_weight)

                # [v1] fx-candlestick-system blend — agree=boost, opposite=penalty
                # (candlestick alone never opens a trade; it needs MPN/External direction)
                candle_weight = float(CONFIG.get("candlestick_ea_weight", 0.25) or 0)
                if candle_signal != 0 and candle_weight > 0 and final_signal != 0:
                    if final_signal == candle_signal:
                        final_confidence = min(100.0, final_confidence +
                                               candle_confidence * candle_weight)
                    else:
                        final_confidence = max(0.0, final_confidence -
                                               candle_confidence * candle_weight)

                # Apply minimum confidence filter
                min_conf = CONFIG.get('min_confidence', 50)
                if final_signal != 0 and final_confidence < min_conf:
                    print(f"   ⏭️  Final signal {final_decision} with confidence {final_confidence:.1f}% < {min_conf}% – skipped")
                    final_signal = 0
                    final_decision = "HOLD"

                # Print analysis result
                print(f"   📊 MPN: {mpn_decision} (conf={mpn_confidence:.1f}%)", flush=True)
                if ext_signal != 0:
                    print(f"   📊 External: {ext_decision} (conf={ext_confidence:.1f}%)", flush=True)
                if CONFIG.get("use_legacy", True):
                    print(f"   📊 Legacy: {legacy_decision} (conf={legacy_confidence}%, "
                          f"patterns={len(legacy_patterns)})", flush=True)
                if use_candle and _CANDLE_EA_AVAILABLE:
                    print(f"   📊 Candlestick: {candle_decision} "
                          f"(conf={candle_confidence:.1f}%, pattern={candle_pattern})", flush=True)
                print(f"   📊 Combined: {final_decision} (conf={final_confidence:.1f}%)", flush=True)

                # ============================================================
                # 🧠 AI CONTEXT BRIDGE
                # อ่าน MPN.py + MPN_CONFIG.py + MPN_EA.py → ส่งให้ AI
                # ============================================================
                ai_merged = None
                # 🚦 สวิตช์ AI (ผู้ใช้ตั้งเอง) — ค่าเริ่มต้น = ปิด → สัญญาณมาจาก Python (rule) ล้วน ไม่มีค่าใช้จ่าย AI
                #    เปิด : ตั้ง "fx5_ai_enabled": True ใน MPN_CONFIG.py  หรือ env FX5_AI_ENABLED=1
                #    ปิดบังคับ : env FX5_AI_ENABLED=0 (override เสมอ)
                _ai_env = os.environ.get("FX5_AI_ENABLED", "").strip().lower()
                if _ai_env in ("1", "true", "yes", "on"):
                    ai_enabled = True
                elif _ai_env in ("0", "false", "no", "off"):
                    ai_enabled = False
                else:
                    ai_enabled = bool(CONFIG.get("fx5_ai_enabled", False))
                # 🎯 Score gate (Fix D) — ไม่เรียก AI เมื่อ conf ต่ำ (70% ของ call เดิมกลายเป็น ai_weak เปล่าๆ)
                ai_min_score = float(CONFIG.get("ai_min_score_to_call", 60))
                if _AI_BRIDGE_AVAILABLE and ai_enabled and final_decision in ("BUY", "SELL"):
                    if final_confidence < ai_min_score:
                        print(f"   ⏭️ AI SKIP → conf {final_confidence:.1f}% < {ai_min_score:.0f} (ประหยัด call)", flush=True)
                    else:
                      try:
                          # 1. คำนวณ indicators สำหรับ AI
                          try:
                              from ai_signal_client import compute_indicators_from_df
                              ind = compute_indicators_from_df(df_m1, CONFIG)
                          except Exception:
                              ind = {}

                          # 2. สร้าง payload ที่ AI อ่าน context ได้ (Fix B: ไม่ส่ง source — Worker ไม่อ่านอยู่แล้ว, 21KB → 1.4KB)
                          payload = build_ai_payload(
                              df=df_m1,
                              symbol=symbol,
                              direction=final_decision,
                              indicators=ind,
                              include_source=False,
                          )

                          # 3. เรียก AI
                          ai_result = call_ai(payload, use_cache=True)

                          # 4. รวมผล AI กับ signal เดิม
                          ai_merged = merge_with_signal(
                              base_decision=final_decision,
                              base_confidence=final_confidence,
                              ai_result=ai_result,
                              ai_min_conf=0.40,
                              boost_factor=0.30,
                          )

                          # 5. ปรับค่า final_* ตามผล AI
                          new_decision = ai_merged["decision"]
                          new_confidence = ai_merged["confidence"]
                          mode = ai_merged["mode"]

                          if mode == "ai_confirmed":
                              print(f"   ✅ AI CONFIRMS → conf {final_confidence:.1f}% → {new_confidence:.1f}%")
                          elif mode == "ai_rejected":
                              print(f"   ❌ AI REJECTS → HOLD (reason: {ai_merged['ai_reasoning'][:80]})")
                          elif mode == "ai_override":
                              print(f"   🚀 AI OVERRIDE → {new_decision} (conf={new_confidence:.1f}%)")
                          elif mode == "ai_weak":
                              print(f"   ⚠️ AI WEAK → conf reduced to {new_confidence:.1f}%")
                          elif mode == "ai_unavailable":
                              print(f"   ⚠️ AI unavailable → using rule only")

                          # อัปเดตค่าที่จะใช้เปิดออเดอร์
                          if new_decision != final_decision:
                              final_decision = new_decision
                          final_confidence = new_confidence
                          final_signal = 1 if final_decision == "BUY" else (-1 if final_decision == "SELL" else 0)

                      except Exception as e:
                          print(f"   ⚠️ AI bridge error: {e}")

                time.sleep(0.1)

                # ============================================================
                # 🔥 MANAGE EXISTING POSITIONS – runs EVERY scan (even on HOLD)
                # ============================================================
                positions = get_positions_to_manage(symbol=symbol)
                if positions:
                    for pos in positions:
                        tick = mt5.symbol_info_tick(symbol)
                        if not tick: continue
                        cp = tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask
                        
                        # Partial profit
                        if CONFIG.get("use_partial_profit", False):
                            if pos.type == mt5.POSITION_TYPE_BUY:
                                rr = (cp - pos.price_open) / (pos.price_open - pos.sl) if (pos.price_open - pos.sl) != 0 else 0
                            else:
                                rr = (pos.price_open - cp) / (pos.sl - pos.price_open) if (pos.sl - pos.price_open) != 0 else 0
                            # [v3.9] ใช้ broker volume_min แทน lot_size (เดิม lot_size=1 ทำให้ไม้ 0.03/0.5 ไม่เคย partial)
                            _pos_info = mt5.symbol_info(pos.symbol)
                            _min_vol = _pos_info.volume_min if _pos_info else 0.01
                            if rr >= 1.0 and pos.volume > _min_vol * 1.2 and pos.ticket not in partial_done:
                                if close_half(pos, "Partial RR=1"):
                                    modify_sl(pos, pos.price_open)
                                    partial_done.add(pos.ticket)
                        
                        # SMC Trailing
                        if CONFIG.get("use_smc_trailing", False):
                            atr_val = get_atr(symbol, SCALPER_TIMEFRAMES["M15"], CONFIG.get("atr_period", 14))
                            trail = CONFIG.get("trailing_atr_mult", 1.0)
                            if pos.type == mt5.POSITION_TYPE_BUY:
                                new_sl = cp - atr_val * trail
                                if new_sl > pos.sl:
                                    modify_sl(pos, new_sl)
                            else:
                                new_sl = cp + atr_val * trail
                                if new_sl < pos.sl:
                                    modify_sl(pos, new_sl)
                        
                        # Close on reversal (using final decision)
                        if CONFIG.get("close_on_reversal", False):
                            if (pos.type == mt5.POSITION_TYPE_BUY and final_decision == "SELL") or \
                               (pos.type == mt5.POSITION_TYPE_SELL and final_decision == "BUY"):
                                close_position(pos, "Reversal signal")

                # ============================================================
                # 🔥 OPEN NEW ORDER – only when final_decision is BUY/SELL
                # ============================================================
                if final_decision == "HOLD":
                    last_decision_state[symbol] = final_decision
                    continue

                # Throttle repeated signals (prevent opening too many orders)
                if symbol in last_trade and now - last_trade.get(symbol, 0) < 60:
                    continue

                print(f"\n🔔 SIGNAL {symbol} -> {final_decision} at {datetime.now().strftime('%H:%M:%S')}", flush=True)
                print(f"   Combined Confidence: {final_confidence:.1f}%", flush=True)
                time.sleep(0.3)

                # Spread check
                max_spread_allowed = get_max_spread_points(symbol)
                if not spread_ok(symbol, max_spread_allowed):
                    print(f"   ❌ Spread too high for {symbol} (limit={max_spread_allowed} pts)")
                    last_decision_state[symbol] = final_decision
                    continue

                # ---- Open new order (only EA) ----
                if not CONFIG.get("enable_new_orders", True):
                    last_decision_state[symbol] = final_decision
                    continue
                    
                all_pos = get_positions_to_manage()
                my_pos = [p for p in all_pos if p.magic == CONFIG["magic"]] if all_pos else []
                # max_positions <= 0 = ไม่จำกัด (FXCON5: "max_positions": 0 = ไม่จำกัด)
                # เดิม len(my_pos) >= 0 เป็นจริงเสมอ → ข้ามทุกสัญญาณ ("Max positions reached (N/0)")
                max_pos_limit = CONFIG.get("max_positions", 5)
                broker_cap = CONFIG.get("max_total_positions_broker", 0) or 0
                if broker_cap > 0 and (max_pos_limit <= 0 or broker_cap < max_pos_limit):
                    max_pos_limit = broker_cap
                if max_pos_limit > 0 and len(my_pos) >= max_pos_limit:
                    print(f"   ⚠️ Max positions reached ({len(my_pos)}/{max_pos_limit}), skip {symbol}")
                    last_decision_state[symbol] = final_decision
                    continue
                # [v3.9] จำกัดจำนวนไม้ทิศทางเดียวกัน (กัน correlated basket เช่น USD หลายคู่ไปทางเดียวกัน)
                max_same_dir = int(CONFIG.get("max_positions_same_direction", 0) or 0)
                if max_same_dir > 0:
                    same_dir = sum(
                        1 for p in my_pos
                        if ("BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL") == final_decision
                    )
                    if same_dir >= max_same_dir:
                        print(f"   ⚠️ Same-direction limit reached ({same_dir}/{max_same_dir} {final_decision}), skip {symbol}")
                        last_decision_state[symbol] = final_decision
                        continue
                if symbol in [p.symbol for p in my_pos] and not CONFIG.get("pyramid", True):
                    print(f"   ⚠️ Pyramid disabled, already have position on {symbol}")
                    last_decision_state[symbol] = final_decision
                    continue

                # ===== [v3.8] Higher-timeframe trend filter =====
                # ต้องเทรดตาม trend ของ TF ใหญ่ (M15) เพื่อลดการเข้าไม้สวนเทรนด์
                if CONFIG.get("entry_htf_filter", False):
                    htf_bias, htf_detail = get_htf_trend_bias(symbol)
                    wanted_bias = 1 if final_decision == "BUY" else -1
                    if htf_bias != wanted_bias:
                        print(f"   ⏭️ HTF filter blocked {symbol} {final_decision}: {htf_detail}")
                        last_decision_state[symbol] = final_decision
                        continue

                # ========== SL/TP & Risk Calculation ==========
                info = mt5.symbol_info(symbol)
                point = info.point

                # ATR-based SL
                atr_val = get_atr(symbol, SCALPER_TIMEFRAMES["M15"], CONFIG.get("atr_period", 14))
                # Specific multiplier for Gold
                if symbol in ('XAUUSD', 'XAUJPY', 'XAUEUR'):
                    sl_atr_mult = 0.8
                    print(f"   🔥 XAUUSD specific SL multiplier: {sl_atr_mult}")
                elif is_crypto_symbol(symbol):
                    sl_atr_mult = CONFIG.get("sl_atr_mult_crypto", 2.0)
                    print(f"   🪙 {symbol} crypto SL multiplier: {sl_atr_mult}")
                else:
                    sl_atr_mult = CONFIG.get("sl_atr_mult", 1.2)
                safe_sl_dist = atr_val * sl_atr_mult

                # Min allowed distance
                min_pips = get_min_sl_pips(symbol)
                min_sl_dist_points = min_pips * 10 * point
                broker_min_stop = info.trade_stops_level * point
                min_allowed = max(broker_min_stop, min_sl_dist_points, point * 20)
                if safe_sl_dist < min_allowed:
                    safe_sl_dist = min_allowed
                    print(f"   📌 SL forced to at least {min_allowed/point:.1f} points")

                # Risk amount
                acc = mt5.account_info()
                risk_base = CONFIG.get("risk_base", "equity")
                if risk_base == "balance":
                    base_amount = acc.balance
                elif risk_base == "free_margin":
                    base_amount = acc.margin_free
                else:
                    base_amount = acc.equity

                risk_per_trade = CONFIG.get("risk_per_trade", 0.01)
                if symbol in ('XAUUSD', 'XAUJPY', 'XAUEUR'):
                    risk_per_trade = CONFIG.get("risk_per_trade_xau", risk_per_trade)
                    print(f"   🔥 XAUUSD specific Risk: {risk_per_trade*100:.1f}%")
                elif is_crypto_symbol(symbol):
                    risk_per_trade = CONFIG.get("risk_per_trade_crypto", risk_per_trade)
                    print(f"   🪙 {symbol} crypto Risk: {risk_per_trade*100:.1f}%")
                risk_amount = base_amount * risk_per_trade

                # Lot size - risk-based, in account currency
                point_value = get_point_value(symbol)
                if point_value <= 0:
                    print(f"   ⚠️ {symbol}: point value unavailable - skipping trade")
                    continue
                lot = risk_amount / ((safe_sl_dist / point) * point_value)

                # เพดาน lot: crypto ใช้ crypto_max_lot, อื่น ๆ ใช้ max_lot (0 = ไม่จำกัด)
                if is_crypto_symbol(symbol):
                    max_lot = CONFIG.get("crypto_max_lot", 0.10)
                else:
                    max_lot = CONFIG.get("max_lot", 0)
                if max_lot and max_lot > 0:
                    lot = min(lot, max_lot)
                lot = normalize_lot(symbol, max(0.01, lot))

                if not margin_ok(symbol, final_decision, lot):
                    print(f"   💰 Insufficient margin for {symbol} {final_decision} lot={lot}")
                    last_decision_state[symbol] = final_decision
                    continue

                # Set SL/TP
                risk_reward = CONFIG.get("risk_reward", 1.0)
                if final_decision == "BUY":
                    current_price = info.bid
                    sl = current_price - safe_sl_dist
                    tp = current_price + safe_sl_dist * risk_reward
                else:
                    current_price = info.ask
                    sl = current_price + safe_sl_dist
                    tp = current_price - safe_sl_dist * risk_reward

                # Final separation check
                if final_decision == "BUY":
                    if sl >= tp or (tp - sl) < min_allowed:
                        sl = current_price - max(min_allowed, point * 20)
                        tp = current_price + max(min_allowed, point * 20)
                else:
                    if sl <= tp or (sl - tp) < min_allowed:
                        sl = current_price + max(min_allowed, point * 20)
                        tp = current_price - max(min_allowed, point * 20)

                sl = round(sl, info.digits)
                tp = round(tp, info.digits)

                print(f"   📊 SL distance: {safe_sl_dist/point:.1f} points "
                      f"({safe_sl_dist/point/10:.1f} pips) (Min SL: {min_pips} pips)")
                print(f"   📊 Risk amount: ${risk_amount:.2f} ({risk_amount/base_amount*100:.3f}% of {risk_base.upper()})")
                print(f"   📊 Calculated lot: {lot}")
                print(f"   📊 SL: {sl:.5f}  TP: {tp:.5f} (RR={risk_reward})")

                # Send order
                ticket = send_market_order(symbol, final_decision, sl, tp, lot, CONFIG["magic"], min_allowed)
                if ticket:
                    last_trade[symbol] = now
                    # เก็บ ticket ↔ row_id ไว้ map
                    if ai_merged and ai_merged.get("row_id"):
                        signal_ticket_map[ticket] = ai_merged["row_id"]
                    last_signals_history.insert(0, {
                        "symbol": symbol, "direction": final_decision,
                        "score": final_confidence, "time": datetime.now().strftime("%H:%M:%S"),
                        "ai_mode": (ai_merged or {}).get("mode", "n/a"),
                        "ai_action": (ai_merged or {}).get("ai_action", "n/a"),
                        "ai_conf": round((ai_merged or {}).get("ai_confidence", 0.0), 3),
                    })
                    if len(last_signals_history) > 20:
                        last_signals_history = last_signals_history[:20]

                last_decision_state[symbol] = final_decision
                time.sleep(0.2)

            # Update state file
            if loop_counter % 2 == 0:
                acc_info = mt5.account_info()
                account_dict = {
                    "balance": round(acc_info.balance, 2),
                    "equity": round(acc_info.equity, 2),
                    "profit": round(acc_info.profit, 2),
                    "margin": round(acc_info.margin, 2),
                    "free_margin": round(acc_info.margin_free, 2),
                    "leverage": acc_info.leverage
                } if acc_info else {}
                all_positions = mt5.positions_get()
                # Use final confidence from last decision (or 0 if HOLD)
                state_score = final_confidence if final_decision != "HOLD" else 0.0
                write_state(state_score, last_signals_history, all_positions, account_dict)
            # ============================================================
            # 🔥 ตรวจออเดอร์ที่ปิดไปแล้ว → ส่ง outcome
            # ============================================================
            if loop_counter % 5 == 0:  # ทุก 5 รอบ
                try:
                    from_date = datetime.now() - timedelta(days=1)
                    to_date = datetime.now()
                    deals = mt5.history_deals_get(from_date, to_date)
                    if deals:
                        for d in deals:
                            # ตรวจว่าเป็นดีลปิด (entry == 1 = OUT)
                            if d.entry == 1 and d.magic == CONFIG["magic"]:
                                ticket = d.position_id
                                if ticket in signal_ticket_map:
                                    # คำนวณผล
                                    outcome = "WIN" if d.profit > 0 else ("LOSS" if d.profit < 0 else "BREAKEVEN")
                                    report_outcome(
                                        ticket=ticket,
                                        outcome=outcome,
                                        pnl=d.profit,
                                        signal_row_id=signal_ticket_map[ticket],
                                    )
                                    del signal_ticket_map[ticket]  # ลบหลังรายงาน
                except Exception as e:
                    if CONFIG.get("debug"):
                        print(f"   ⚠️ Outcome scan error: {e}")
            time.sleep(1)

        except KeyboardInterrupt:
            print("\n🛑 Stopped by user")
            break
        except Exception as e:
            print(f"⚠️ Main loop error: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(5)

    mt5.shutdown()


# ------------------------------------------------------------
# AI Outcome Reporter — ส่งผลเมื่อปิดออเดอร์ (update D1 ผ่าน Worker)
# ------------------------------------------------------------
AI_OUTCOME_ENDPOINT = "https://vihokai-siri.rwamyth.workers.dev/outcome"

def report_outcome(ticket, outcome, pnl, pnl_pips=None,
                   entry_price=None, sl=None, tp=None, signal_row_id=None):
    """ส่ง outcome ไป Worker เพื่อ update D1 (ต้องมี Bearer key เดียวกับ chat)"""
    try:
        payload = {
            "ticket": ticket,
            "outcome": outcome,       # "WIN" | "LOSS" | "BREAKEVEN"
            "pnl": float(pnl),
            "pnl_pips": pnl_pips,
            "entry_price": entry_price,
            "sl": sl,
            "tp": tp,
            "signal_row_id": signal_row_id,
        }
        headers = {"Content-Type": "application/json"}
        api_key = os.environ.get("VIHOKAI_API_KEY", "")
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        req = urllib.request.Request(
            AI_OUTCOME_ENDPOINT,
            data=json.dumps(payload).encode(),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            result = json.loads(resp.read().decode())
            if CONFIG.get("debug"):
                print(f"   📤 Outcome reported: ticket={ticket} {outcome} updated={result.get('updated')}")
    except Exception as e:
        if CONFIG.get("debug"):
            print(f"   ⚠️ Outcome report failed: {e}")


if __name__ == "__main__":
    main()
