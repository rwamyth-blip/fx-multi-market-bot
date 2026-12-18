# diagnostic_fx5.py – Full Diagnostic for FX5 Multi-Market (Forex, Stocks, Indices)
# Run this script to test all signal engines (Legacy, DiffEq, Quantum) and see combined output.
# It automatically detects data source (MT5 or yfinance) per symbol from FXCON5.py (fallback: MPN_CONFIG.py).

import sys
import time
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Tuple

# ========== Import necessary modules ==========
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False
    print("⚠️ MetaTrader5 not installed. MT5 symbols will be skipped.")

try:
    import yfinance as yf
    YF_AVAILABLE = True
except ImportError:
    YF_AVAILABLE = False
    print("⚠️ yfinance not installed. Stock/Index symbols will use synthetic data.")

# ========== Try to import from FX5 (to use exact same logic) ==========
FX5_AVAILABLE = False
try:
    from FX5 import (
        CONFIG as FX5_CONFIG,
        SYMBOLS_CONFIG as FX5_SYMBOLS_CONFIG,
        ASSET_PARAMS as FX5_ASSET_PARAMS,
        GLOBAL_DIRECTION as FX5_GLOBAL_DIRECTION,
        add_institutional_features,
        fetch_multi_tf_universal,
        true_range_atr,
        evaluate_bar,
        get_asset_config,
        is_direction_allowed,
        combine_decisions,
        DiffEqForexEngine,
        QuantumForexEngine,
        SCANNER_AVAILABLE
    )
    FX5_AVAILABLE = True
    print("✅ Using core functions from FX5.py")
except ImportError as e:
    print(f"⚠️ Cannot import from FX5.py ({e}), using fallback implementations.")
    FX5_AVAILABLE = False

# ========== Fallback definitions (if FX5 not available) ==========
if not FX5_AVAILABLE:
    # Load config: FXCON5.py (primary) -> MPN_CONFIG.py (fallback)
    try:
        from FXCON5 import CONFIG, SYMBOLS_CONFIG, ASSET_PARAMS, GLOBAL_DIRECTION
        print("✅ Config from FXCON5.py")
    except ImportError:
        try:
            from MPN_CONFIG import CONFIG, SYMBOLS_CONFIG, ASSET_PARAMS, GLOBAL_DIRECTION
            print("✅ Config from MPN_CONFIG.py (fallback)")
        except ImportError:
            print("❌ ไม่พบ FXCON5.py หรือ MPN_CONFIG.py! กรุณาตรวจสอบไฟล์ config")
            sys.exit(1)

    # Basic fallback functions
    def get_asset_config(symbol):
        return SYMBOLS_CONFIG.get(symbol, {"type": "forex", "direction": "BOTH", "data_source": "mt5"})

    def is_direction_allowed(symbol, direction):
        if GLOBAL_DIRECTION == "BUY_ONLY": return direction == "BUY"
        if GLOBAL_DIRECTION == "SELL_ONLY": return direction == "SELL"
        if GLOBAL_DIRECTION == "BOTH": return True
        cfg = get_asset_config(symbol)
        allowed = cfg.get("direction", "BOTH")
        if allowed == "BUY_ONLY": return direction == "BUY"
        if allowed == "SELL_ONLY": return direction == "SELL"
        return True

    def fetch_multi_tf_universal(symbol):
        """Simplified fetch for diagnostic"""
        # For diagnostic, we only need M1 data (or synthetic)
        import pandas as pd
        import numpy as np
        from datetime import timedelta
        
        cfg = get_asset_config(symbol)
        source = cfg.get("data_source", "mt5")
        
        if source == "mt5" and MT5_AVAILABLE:
            rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1, 0, 200)
            if rates is not None:
                df = pd.DataFrame(rates)
                df['time'] = pd.to_datetime(df['time'], unit='s')
                df.set_index('time', inplace=True)
                df['tick_volume'] = df['tick_volume'].astype(float)
                return None, None, df  # return (df_m15, df_m5, df_m1) – only M1 used
        # Generate synthetic data
        base = 3300 if 'XAU' in symbol else (150 if 'JPY' in symbol else 1.08)
        np.random.seed(hash(symbol) % 10000)
        times = [datetime.now() - timedelta(minutes=i) for i in range(200, 0, -1)]
        closes = [base + np.cumsum(np.random.randn(200) * 0.002)[i] for i in range(200)]
        df = pd.DataFrame({
            'open': closes,
            'high': [c + abs(np.random.randn()*0.002) for c in closes],
            'low': [c - abs(np.random.randn()*0.002) for c in closes],
            'close': closes,
            'tick_volume': np.random.randint(100, 1000, 200)
        }, index=times)
        return None, None, df

    def add_institutional_features(df):
        """Minimal feature addition for diagnostic"""
        df = df.copy()
        df['ema20'] = df['close'].ewm(span=20).mean()
        df['ema50'] = df['close'].ewm(span=50).mean()
        df['atr'] = (df['high'] - df['low']).rolling(14).mean()
        df['vel'] = df['close'].diff()
        df['acc'] = df['vel'].diff()
        df['curvature'] = 0.0
        return df

    def true_range_atr(df, period=14):
        df['atr'] = (df['high'] - df['low']).rolling(period).mean()
        return df

    def evaluate_bar(open_, high, low, close, volume, atr,
                     ema_fast, ema_slow, i, point,
                     use_favorite, use_bullish, use_bearish,
                     use_confirmation, use_institutional,
                     use_trend_filter, use_volume_confirm, use_atr_filter,
                     vel_arr=None, acc_arr=None, curv_arr=None):
        # Simplified scoring for diagnostic
        buy = 0
        sell = 0
        patterns = []
        # Simple trend following
        if use_trend_filter:
            if ema_fast[i] > ema_slow[i]:
                buy += 2
            else:
                sell += 2
        # Momentum (price change)
        if i > 0:
            if close[i] > close[i-1]:
                buy += 1
            else:
                sell += 1
        return buy, sell, patterns

    def combine_decisions(legacy_decision, diffeq_result, quantum_result, config):
        """Simplified combination"""
        w_leg = config.get('weight_legacy', 0.25)
        w_diff = config.get('weight_diffeq', 0.20)
        w_q = config.get('weight_quantum', 0.20)
        total = w_leg + w_diff + w_q
        if total == 0:
            return "HOLD", 0
        score = 0.0
        if legacy_decision == 'BUY':
            score += 1 * w_leg
        elif legacy_decision == 'SELL':
            score += -1 * w_leg
        if diffeq_result:
            diff_val = 1 if diffeq_result['decision'] == 'BUY' else -1 if diffeq_result['decision'] == 'SELL' else 0
            score += diff_val * w_diff
        if quantum_result:
            q_val = 1 if quantum_result['decision'] == 'BUY' else -1 if quantum_result['decision'] == 'SELL' else 0
            score += q_val * w_q
        combined = score / total
        threshold = config.get('combine_threshold', 0.25)
        if combined > threshold:
            return "BUY", combined
        elif combined < -threshold:
            return "SELL", combined
        else:
            return "HOLD", combined

    class DiffEqForexEngine:
        def compute_weighted_score(self, df):
            return {"decision": "HOLD", "total_score": 0, "confidence": 50}

    class QuantumForexEngine:
        def compute_weighted_score(self, df):
            return {"decision": "HOLD", "total_score": 0, "confidence": 50}

    SCANNER_AVAILABLE = False

    print("⚠️ Using fallback implementations for diagnostic (accuracy may be reduced).")

# ========== Diagnostic main ==========
def safe_load_state():
    magic = CONFIG.get("magic", 554321)
    state_path = Path(__file__).parent / "bot_states" / f"iquant_v3_state_{magic}.json"
    if state_path.exists() and state_path.stat().st_size > 0:
        try:
            with open(state_path, 'r') as f:
                return json.load(f)
        except:
            pass
    return None

def main():
    # Initialize MT5 if available (for MT5 symbols)
    if MT5_AVAILABLE:
        if not mt5.initialize():
            print("❌ MT5 initialization failed. MT5 symbols will be skipped.")
        else:
            account = mt5.account_info()
            if account:
                print(f"✅ MT5 Connected | Balance: {account.balance:.2f} | Server: {account.server}")
            else:
                print("⚠️ MT5 initialized but no account info (may not be logged in).")
            # Select symbols (only those with data_source=mt5)
            for sym, cfg in SYMBOLS_CONFIG.items():
                if cfg.get("data_source") == "mt5":
                    mt5.symbol_select(sym, True)

    # Initialize advanced engines
    diffeq_engine = None
    if CONFIG.get('use_diffeq', True):
        try:
            diffeq_engine = DiffEqForexEngine()
            print("✅ DiffEqForexEngine initialized")
        except Exception as e:
            print(f"⚠️ DiffEq init error: {e}")

    quantum_engine = None
    if CONFIG.get('use_quantum', True):
        try:
            quantum_engine = QuantumForexEngine()
            print("✅ QuantumForexEngine initialized")
        except Exception as e:
            print(f"⚠️ Quantum init error: {e}")

    print("\n🔍 FX5 Multi-Market Diagnostic")
    print(f"   Global direction mode: {GLOBAL_DIRECTION}")
    print(f"   Min score: {CONFIG.get('min_score', 2)}")
    print(f"   Use DiffEq: {CONFIG.get('use_diffeq', True)}")
    print(f"   Use Quantum: {CONFIG.get('use_quantum', True)}")
    print(f"   Weights (Legacy/DiffEq/Quantum): {CONFIG.get('weight_legacy',0.25)}/{CONFIG.get('weight_diffeq',0.20)}/{CONFIG.get('weight_quantum',0.20)}")
    print(f"   Symbols: {len(SYMBOLS_CONFIG)} total")
    for sym, cfg in list(SYMBOLS_CONFIG.items())[:10]:
        print(f"      {sym} -> type={cfg.get('type')}, dir={cfg.get('direction')}, source={cfg.get('data_source')}")
    if len(SYMBOLS_CONFIG) > 10:
        print(f"      ... and {len(SYMBOLS_CONFIG)-10} more")
    print("=" * 80)

    while True:
        try:
            now_utc = datetime.now(timezone.utc)
            print(f"\n⏰ {now_utc.strftime('%Y-%m-%d %H:%M:%S')} UTC")
            print("-" * 80)

            for symbol, cfg in SYMBOLS_CONFIG.items():
                # Fetch M1 data only (faster)
                _, _, df_m1 = fetch_multi_tf_universal(symbol)
                if df_m1 is None or len(df_m1) < 30:
                    print(f"⚠️ {symbol}: Insufficient data")
                    continue

                # Add features
                df_m1 = add_institutional_features(df_m1)
                df_m1 = true_range_atr(df_m1, CONFIG.get("atr_period", 14))
                df_m1.fillna(0, inplace=True)

                idx = len(df_m1) - 2
                if idx < 0:
                    continue

                # Prepare arrays for evaluate_bar
                open_arr = df_m1['open'].values
                high_arr = df_m1['high'].values
                low_arr = df_m1['low'].values
                close_arr = df_m1['close'].values
                volume_arr = df_m1['tick_volume'].values.astype(int)
                atr_arr = df_m1['atr'].values
                ema_fast_arr = df_m1['ema20'].values if 'ema20' in df_m1 else np.zeros_like(close_arr)
                ema_slow_arr = df_m1['ema50'].values if 'ema50' in df_m1 else np.zeros_like(close_arr)
                # Point (not critical for stocks, but passed)
                asset_type = cfg.get("type", "forex")
                if asset_type == "forex" and cfg.get("data_source") == "mt5" and MT5_AVAILABLE:
                    info = mt5.symbol_info(symbol)
                    point = info.point if info else 0.0001
                else:
                    point = 0.01  # for stocks/indices

                vel_arr = df_m1['vel'].values if 'vel' in df_m1 else None
                acc_arr = df_m1['acc'].values if 'acc' in df_m1 else None
                curv_arr = df_m1['curvature'].values if 'curvature' in df_m1 else None

                # ----- Legacy Score -----
                use_advanced = CONFIG.get('use_advanced_scanner', False) and SCANNER_AVAILABLE
                if use_advanced:
                    # Simplified: just use evaluate_bar for diagnostic
                    buy_score, sell_score, patterns = evaluate_bar(
                        open_arr, high_arr, low_arr, close_arr, volume_arr, atr_arr,
                        ema_fast_arr, ema_slow_arr, idx, point,
                        CONFIG.get("use_favorite", True), CONFIG.get("use_bullish", True), CONFIG.get("use_bearish", True),
                        CONFIG.get("use_confirmation", True), CONFIG.get("use_institutional", True),
                        CONFIG.get("use_trend_filter", True), CONFIG.get("use_volume_confirm", False),
                        CONFIG.get("use_atr_filter", False), vel_arr, acc_arr, curv_arr
                    )
                else:
                    buy_score, sell_score, patterns = evaluate_bar(
                        open_arr, high_arr, low_arr, close_arr, volume_arr, atr_arr,
                        ema_fast_arr, ema_slow_arr, idx, point,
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

                # ----- DiffEq Result -----
                diffeq_result = None
                if diffeq_engine:
                    try:
                        diffeq_result = diffeq_engine.compute_weighted_score(df_m1)
                    except Exception as e:
                        if CONFIG.get("debug", False):
                            print(f"⚠️ DiffEq error for {symbol}: {e}")

                # ----- Quantum Result -----
                quantum_result = None
                if quantum_engine:
                    try:
                        quantum_result = quantum_engine.compute_weighted_score(df_m1)
                    except Exception as e:
                        if CONFIG.get("debug", False):
                            print(f"⚠️ Quantum error for {symbol}: {e}")

                # ----- Combined Decision -----
                final_decision, combined_score = combine_decisions(
                    legacy_decision, diffeq_result, quantum_result, CONFIG
                )

                # Direction filter (display only, no order sending)
                allowed = is_direction_allowed(symbol, final_decision)

                # Print diagnostic line
                print(f"🔍 {symbol} [{cfg.get('type')}|{cfg.get('data_source')}]:")
                print(f"   Legacy: buy={buy_score:.2f} sell={sell_score:.2f} -> {legacy_decision}")
                if diffeq_result:
                    print(f"   DiffEq: {diffeq_result['decision']} (score={diffeq_result['total_score']:.3f}, conf={diffeq_result['confidence']:.1f}%)")
                if quantum_result:
                    print(f"   Quantum: {quantum_result['decision']} (score={quantum_result['total_score']:.3f}, conf={quantum_result['confidence']:.1f}%)")
                print(f"   COMBINED: {final_decision} (score={combined_score:.3f})  {'✅ ALLOWED' if allowed else '❌ BLOCKED (direction not allowed)'}")
                if patterns:
                    print(f"   Patterns: {patterns[:3]}")
                time.sleep(0.05)

            # Display bot state summary (from state file)
            state = safe_load_state()
            if state:
                acc_info = state.get("account", {})
                print("\n📊 Bot State Summary (from FX5 state file)")
                print(f"   Balance: {acc_info.get('balance', 0):.2f}  |  Equity: {acc_info.get('equity', 0):.2f}  |  Floating P/L: {acc_info.get('profit', 0):.2f}")
                print(f"   Current Score: {state.get('current_score', 0)}  |  Open positions: {len(state.get('positions', []))}")
                if state.get("last_signals"):
                    last = state["last_signals"][0]
                    print(f"   Last signal: {last.get('symbol')} {last.get('direction')} (score {last.get('score')}) at {last.get('time')}")
                if state.get("last_patterns"):
                    print(f"   Latest patterns: {state['last_patterns'][:3]}")
            else:
                print("\n   ⚠️ No state file found (FX5 may not have started or written state yet)")

            print("=" * 80)
            time.sleep(5)

        except KeyboardInterrupt:
            print("\n🛑 Diagnostic stopped by user")
            break
        except Exception as e:
            print(f"⚠️ Diagnostic loop error: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(5)

    if MT5_AVAILABLE:
        mt5.shutdown()

if __name__ == "__main__":
    main()