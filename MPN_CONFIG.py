# MPN_CONFIG.py - Configuration for MarketPulse Nexus EA
# Version: 2.0 - Optimized for MPN_EA.py with all required parameters
# Based on original FX4S_CONFIG and adapted for SmartMoneyEA + Harmonic3 PRO

# MetaTrader5 เป็น optional — config นี้ถูก import จาก FX5.py / dashboard_server_v5.py
# ซึ่งอาจรันบนเครื่องที่ไม่มี MT5 (Linux, CI) จึงต้องไม่ crash ตอน import
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    mt5 = None
    MT5_AVAILABLE = False

# ============================================================
# MAIN CONFIGURATION DICTIONARY
# ============================================================
CONFIG = {
    # =========================================================
    # 1. SYMBOLS AND MAGIC NUMBER
    # =========================================================
    "symbols": [
        # Forex Majors
        'EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD', 'USDCAD', 'USDCHF',
        # Forex Crosses
        'EURAUD', 'GBPAUD', 'EURCAD', 'GBPCAD', 'AUDCAD', 'AUDNZD', 'EURGBP',
        # JPY Pairs
        'USDJPY', 'EURJPY', 'AUDJPY', 'NZDJPY', 'CADJPY', 'CHFJPY', 'GBPJPY',
        # Exotics
        'USDCNH', 'USDSEK', 'USDTHB',
        # Gold (GAUUSD ไม่มีใน IC Markets — ใช้ XAUUSD แทน)
        'XAUUSD', 'XAUJPY', 'XAUEUR', 'XAUCNH',
        # Cryptocurrencies (if supported by broker)
        #'BTCUSD', 'ETHUSD', 'SOLUSD', 'XRPUSD', 'ADAUSD', 'DOTUSD',
        #'UNIUSD', 'LTCUSD', 'BCHUSD', 'LINKUSD', 'MATICUSD', 'AVAXUSD',
    ],

    # =========================================================
    # 1b. SYMBOLS_CONFIG — multi-market (type/direction/data_source)
    #     ใช้แทน FXCON5.SYMBOLS_CONFIG
    # =========================================================
    "symbols_config": {
        # หุ้นไทย (SET) – Long Only (ไม่มี Short Sell)
        "SET50.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
        "SET100.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
        "ADVANC.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
        "PTT.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},

        # ญี่ปุ่น (Nikkei)
        "^N225": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
        "7203.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Toyota

        # ฮ่องกง (Hang Seng)
        "^HSI": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
        "0700.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Tencent

        # สหรัฐอเมริกา (S&P500, หุ้นเดี่ยว)
        "^GSPC": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
        "AAPL": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
        "MSFT": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},

        # EU (DAX, STOXX50)
        "DAX": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
        "^STOXX50E": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    },

    "magic": 123456,                     # Unique EA identifier (FX5 Multi-Market)

    # =========================================================
    # 2. RISK AND POSITION SIZING
    # =========================================================
    "lot_size": 0.01,                    # Base lot size (fallback เท่านั้น — ไม่ใช่เพดาน)
    "max_lot": 0.5,                      # [v3.8] เพดาน lot ต่อออเดอร์ (เดิม 0 = ไม่จำกัด) ลดความเสี่ยง
    "use_min_sl": True,                  # Enforce minimum SL distance
    # =========================================================
    # PRO MODE + AI (OPTIONAL) — ค่าเริ่มต้น = ปิดทั้งคู่ → Python ล้วน
    #   AI ทำงานได้ต้องเปิด "โหมด Pro" ก่อน แล้วจึงเปิดสวิตช์ AI:
    #       1) "fx5_pro_mode": True      (ปุ่มโหมด Pro)
    #       2) "fx5_ai_enabled": True    (สวิตช์ AI — เปิดได้เฉพาะในโหมด Pro)
    #   หรือ env FX5_PRO_MODE=1 และ FX5_AI_ENABLED=1
    #   ปิดไว้ = ไม่มีการเรียก AI เลย → ไม่มีค่าใช้จ่าย AI
    # =========================================================
    "fx5_pro_mode": False,               # False = โหมดปกติ (ปิด Pro)
    "fx5_ai_enabled": False,             # False = Python only (default)
    "risk_per_trade": 0.005,             # 0.5% risk per trade (ลดจาก 1.5% — correlated multi-pair)
    "risk_per_trade_xau": 0.005,         # Specific risk for XAU (Gold)
    "risk_base": "equity",               # 'equity', 'balance', or 'free_margin'
    "atr_period": 14,                    # ATR period for SL calculation
    "sl_atr_mult": 1.5,                  # SL = ATR * 1.5 (balanced)
    "tp_atr_mult": 2.0,                  # TP = ATR * 2.0 (balanced)
    "risk_reward": 1.5,                  # [v3.9] RR 1.5 (เดิม 2.5 — TP ไกลเกินไปสำหรับ M1)
    "max_rr": 2.5,                       # [v3.9] Maximum allowed RR (capped)

    # =========================================================
    # 3. POSITION LIMITS AND TRADING RESTRICTIONS
    # =========================================================
    "max_positions": 5,                  # จำกัด 5 ไม้รวมทั้งพอร์ต (0 = ไม่จำกัด)
    "max_positions_total": 5,            # 0 = ไม่จำกัด
    "max_positions_per_symbol": 1,       # [v3.8] 1 symbol ต่อ 1 ไม้ (เดิม 0 = ไม่จำกัด)
    "max_positions_same_direction": 2,   # [v3.9] ไม้ทิศทางเดียวกันสูงสุด 2
    "max_total_positions_broker": 20,    # Broker limit (safety)
    "max_pending_orders": 5,             # Pending orders limit (unused if market orders only)
    "pyramid": False,                   # [v3.8] ห้ามเปิดเพิ่ม symbol เดิม (เดิม True)
    "pyramid_max_add": 2,                # Max additional entries per symbol

    # =========================================================
    # 4. SPREAD, COOLDOWN, AND TIMING
    # =========================================================
    "max_spread": 20000,                 # Max spread in points (balanced)
    "max_spread_atr_ratio": 20,          # Spread / ATR ratio filter
    "trade_cooldown_sec": 60,            # Minimum time between trades on same symbol
    "min_hold_bars": 2,                  # Minimum bars to hold before closing (unused)
    "signal_fresh_minutes": 2.0,         # Signal freshness
    "min_confidence": 50,                # [v3.9 MEDIUM] Minimum confidence % (โหมดกลาง)

    # =========================================================
    # 5. SESSION FILTER (optional)
    # =========================================================
    "session_filter": False,             # Enable trading sessions?
    "london_start": "07:00",
    "london_end": "16:00",
    "ny_start": "12:00",
    "ny_end": "21:00",

    # =========================================================
    # 6. POSITION MANAGEMENT (Trailing, Partial Close, Reversal)
    # =========================================================
    "use_partial_profit": True,          # [v3.9] Close half at RR=1 + move SL to breakeven
    "trailing_activation_rr": 1.5,       # RR to activate trailing
    "trailing_atr_mult": 2.0,            # Trailing distance as ATR multiple
    "use_smc_trailing": False,           # Smart Money trailing (SMC style)
    "close_on_reversal": False,          # Close position if signal reverses
    "trailing_lookback": 15,             # Lookback for trailing
    "manage_manual_orders": False,       # [v3.9] ไม่แตะออเดอร์ manual (magic=0) — ให้ตรงกับ FXCON5

    # =========================================================
    # 7. EXTERNAL SIGNAL INTEGRATION
    # =========================================================
    "use_external_signals": True,        # Enable external analyzers (Technical, Quantum, DiffEq, OnChain, Harmonic)
    "debug": True,                       # Print debug messages

    # =========================================================
    # 8. ORDER EXECUTION
    # =========================================================
    "enable_new_orders": True,           # Allow opening new orders
    "delete_pending_on_start": False,    # Delete pending orders at start?
    "use_market_orders": True,           # Use market orders (vs pending)
    "order_mode": "MARKET_ONLY",         # 'MARKET_ONLY' or 'PENDING_ONLY'
    "enable_market_orders": True,
    "enable_pending_orders": False,
    "pending_atr_buffer": 0.2,
    "pending_expire_minutes": 30,

    # =========================================================
    # 9. TP MODE (unused but kept for compatibility)
    # =========================================================
    "tp_mode": "FIXED",                  # 'ATR_MULT', 'FIXED', 'RR'
    "auto_switch_tp": True,
    "max_tp_pct_forex": 0.012,
    "max_tp_pct_gold": 0.04,
    "max_tp_pct_crypto": 0.03,

    # =========================================================
    # 10. LEGACY SMC + CANDLESTICK SETTINGS (used by SmartMoneyEA)
    # =========================================================
    "use_legacy": True,
    "legacy_weight": 0.25,
    "legacy_min_score": 4,
    "legacy_debug": True,

    # fx-candlestick-system v1 (candlestick_scanner5) — EA integration
    "use_candlestick_ea": True,              # MPN_EA อ่านสัญญาณ candlestick v1
    "candlestick_ea_weight": 0.25,           # agree=boost / opposite=penalty
    "candlestick_min_reliability": "Low",    # Low | Low/Moderate | Moderate | High
    "candlestick_use_filters": False,        # เปิด trend/volatility/volume filter ของ v1
    "use_candlestick_signal_file": False,    # True = อ่านไฟล์จาก publish_ea_signal() ก่อน

    "use_favorite": True,
    "use_bullish": True,
    "use_bearish": True,
    "use_confirmation": True,
    "use_institutional": True,
    "use_volume_confirm": False,
    "use_atr_filter": True,
    "use_trend_filter": True,
    "fast_ma": 21,
    "slow_ma": 55,
    "ma_method": "EMA",
    "atr_threshold_points": 80,
    "weight_bos": 3,
    "weight_choch": 3,
    "weight_sweep": 2,
    "weight_ob": 3,
    "weight_fvg": 2,
    "weight_trend": 3,
    "weight_candle": 4,
    "require_htf_bias": True,
    "require_liquidity_sweep": False,
    "require_bos_or_choch": False,       # [v3.9 MEDIUM] เดิม True — บล็อกเกือบทุกไม้
    "require_ob_or_fvg": False,          # [v3.9 MEDIUM] เดิม True — บล็อกเกือบทุกไม้
    "require_candlestick": True,
    "require_volume_spike": False,
    "volume_spike_mult": 1.0,
    "pinbar_strength_min": 1.2,
    "candle_patterns": ["BullEng","BearEng","Hammer","Pierce","DarkC","MStar","EStar"],

    # =========================================================
    # 11. WEIGHTED STRATEGY 30 CANDLE (MPN specific)
    # =========================================================
    "weighted_buy_threshold": 5,         # [v3.9 MEDIUM] Min net score to BUY (score range ±5..±8)
    "weighted_sell_threshold": -5,       # [v3.9 MEDIUM] Max net score to SELL
    "enable_dynamic_weights": True,      # Auto-adjust weights based on performance
    "lookback_performance": 50,
    "use_candle_confirmation": True,
    "candle_min_reliability": "Moderate",   # [v3.9 MEDIUM] เดิม High
    "candle_weight_high": 4.0,
    "candle_weight_moderate": 2.0,
    "candle_weight_low_moderate": 1.0,
    "candle_weight_low": 0.5,
    "candle_reversal_multiplier": 1.5,

    # =========================================================
    # 12. DIFFERENTIAL EQUATIONS ENGINE
    # =========================================================
    "use_diffeq": True,
    "weight_diffeq": 0.40,
    "diffeq_confidence_min": 25,
    "use_diffeq_indicators": True,       # difgeq_all_indicators -> external signal


    # =========================================================
    # 13. QUANTUM ENGINE
    # =========================================================
    "use_quantum": True,
    "weight_quantum": 0.40,
    "quantum_confidence_min": 25,

    # =========================================================
    # 14. TECHNICAL ANALYZER
    # =========================================================
    "use_technical": True,
    "weight_technical": 0.30,
    "technical_confidence_min": 25,
    "technical_min_score": 0.25,

    # =========================================================
    # 15. COMBINATION LOGIC
    # =========================================================
    "combine_threshold": 0.30,
    "combine_mode": "WEIGHTED_AVERAGE",

    # =========================================================
    # 16. ADVANCED CANDLESTICK SCANNER
    # =========================================================
    "use_advanced_scanner": True,
    "scanner_mode": "CONFLICT_RESOLVE",
    "scanner_weight": 1.2,
    "legacy_weight_scanner": 0.4,
    "weight_high": 4.0,
    "weight_moderate": 2.5,
    "weight_low_moderate": 1.5,
    "weight_low": 0.7,
    "reversal_multiplier": 1.8,
    "continuation_multiplier": 1.2,
    "require_reversal_only": False,
    "min_reliability": "Moderate",
    "scanner_debug": True,

    # =========================================================
    # 17. MATH ENHANCEMENTS (Kalman, Cycle, etc.)
    # =========================================================
    "use_math_enhance": True,
    "weight_accel": 2,
    "weight_curvature": 2,
    "use_kalman_trend": True,
    "use_cycle_adaptive": True,
    "kalman_process_variance": 1e-4,
    "kalman_measurement_variance": 0.03,
    "math_boost": 1.2,
    "pattern_min_body_points": 20,

    # =========================================================
    # 18. ADDITIONAL FLAGS (for future use)
    # =========================================================
    "use_risk_based_sizing": True,       # [v3.9] ใช้ risk-based sizing (ให้ตรงกับ FXCON5)
    "bos_choch_lookback": 5,             # [v3.9 MEDIUM] ตรวจ BOS/CHOCH/OB/FVG ย้อนหลัง 5 แท่ง
    "min_score": 4,                      # Legacy min score (duplicate, kept for compatibility)

    # =========================================================
    # 19. FX5.py COMPATIBILITY ALIASES
    # ---------------------------------------------------------
    # FX5.py อ่าน key เหล่านี้ (บางตัวชื่อต่างจาก MPN_EA.py)
    # เดิม FX5.py ใช้ .get(default) จึงไม่ crash แต่ได้ค่า default
    # ใส่ให้ครบเพื่อให้ MPN_CONFIG เป็น superset ของ FXCON5 จริง ๆ
    # =========================================================
    # --- alias: FX5 ใช้ weight_legacy / MPN ใช้ legacy_weight ---
    "weight_legacy": 0.25,               # = legacy_weight

    # --- Cost model (FX5.py: use_cost_model) ---
    "use_cost_model": False,             # ปิดไว้ (เดิม default False)
    "cost_n_events": 1000,
    "cost_sl_mult": 1.5,

    # --- DE Core engine (FX5.py: use_de_core) ---
    "use_de_core": False,
    "weight_de_core": 0.15,
    "de_confidence_min": 40,

    # --- Global Scan engine (FX5.py: use_global_scan) ---
    "use_global_scan": False,
    "weight_global_scan": 0.10,
    "gscan_confidence_min": 40,

    # --- On-chain engine (FX5.py: use_onchain) ---
    "use_onchain": True,
    "weight_onchain": 0.05,
    "onchain_confidence_min": 40,

    # --- Quantum ALL (FX5.py: use_quantum_all) ---
    "use_quantum_all": False,
    "weight_quantum_all": 0.10,
    "quantum_all_confidence_min": 40,

    # --- Multi-market position sizing ---
    "stock_default_shares": 100,         # หุ้น: จำนวนหุ้นเริ่มต้น
    "index_default_contracts": 1,        # ดัชนี: จำนวนสัญญาเริ่มต้น

    # =========================================================
    # 20. MPN.py (SmartMoneyEA) INTEGRATION — ใช้ใน FX5.py
    # ---------------------------------------------------------
    # MPN.py = SMC engine (BOS/CHOCH/MSS/FVG/OB/Liquidity/Fib/VWAP/POC)
    #          + WeightedStrategy30Candle + Candlestick Scanner
    # =========================================================
    "use_mpn": True,                     # เปิดใช้ MPN.py SmartMoneyEA ใน FX5
    "weight_mpn": 0.30,                  # น้ำหนักสัญญาณ MPN ใน combine
    "mpn_confidence_min": 50,            # [v3.9 MEDIUM] confidence ขั้นต่ำของ MPN signal
}

# ============================================================
# TIMEFRAME MAPPING FOR MT5
# ============================================================
# ถ้าไม่มี MT5 ให้ใช้ค่าคงที่ตามสเปก MT5 (TIMEFRAME_M1=1, M5=5, M15=15, M30=30, H1=16385)
if MT5_AVAILABLE:
    SCALPER_TIMEFRAMES = {
        "M1": mt5.TIMEFRAME_M1,
        "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1,
    }
else:
    SCALPER_TIMEFRAMES = {
        "M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 16385,
    }

# ============================================================
# ASSET PARAMS — พารามิเตอร์เฉพาะประเภทสินทรัพย์
# (ย้ายมาจาก FXCON5.py เพื่อให้ MPN_CONFIG ใช้แทนได้ครบ)
# ============================================================
ASSET_PARAMS = {
    "forex": {
        "min_sl_pips": 15,
        "point_multiplier": 10,
        "lot_step": 0.01,
        "min_lot": 0.01,
    },
    "stock": {
        "min_sl_points": 0.50,       # หน่วยราคาขั้นต่ำสำหรับ SL (บาท, USD, เยน)
        "lot_step": 100,             # จำนวนหุ้นต่อการเพิ่มครั้งละ 100 หุ้น
        "min_shares": 100,
    },
    "index": {
        "min_sl_points": 5.0,        # จุดดัชนี
        "lot_step": 1,
        "min_contracts": 1,
    },
    "commodity": {
        "min_sl_pips": 250,          # ทองคำ
        "point_multiplier": 10,
        "lot_step": 0.01,
        "min_lot": 0.01,
    },
    "crypto": {
        "min_sl_points": 50.0,
        "lot_step": 0.001,
        "min_lot": 0.001,
    },
}

# ============================================================
# GLOBAL DIRECTION — ทิศทางรวม (Global Override)
# ตัวเลือก: "PER_SYMBOL", "BUY_ONLY", "SELL_ONLY", "BOTH"
# ============================================================
GLOBAL_DIRECTION = "PER_SYMBOL"

# ============================================================
# SYMBOLS_CONFIG — property ที่ derive จาก CONFIG["symbols_config"]
# + เติม MT5 symbols ที่ยังไม่มี entry (auto-classify ตามชื่อ)
# ============================================================
# ชื่อขึ้นต้นด้วย XAU/GAU = ทองคำ (commodity), สกุล crypto = crypto
_CRYPTO_BASES = ('BTC', 'ETH', 'SOL', 'XRP', 'ADA', 'DOT', 'UNI', 'LTC',
                 'BCH', 'LINK', 'MATIC', 'AVAX', 'BNB', 'DOGE', 'TRX')


def _classify_mt5_symbol(sym):
    """เดา type จากชื่อ symbol (MT5 list ไม่มี metadata)"""
    s = sym.upper()
    if s.startswith(('XAU', 'GAU', 'XAG', 'XPT', 'XPD')):
        return 'commodity'
    if s.startswith(_CRYPTO_BASES):
        return 'crypto'
    return 'forex'


def _build_symbols_config():
    """รวม symbols_config (multi-market) + symbols (MT5 list) เป็น dict เดียว"""
    out = dict(CONFIG.get("symbols_config", {}))
    for sym in CONFIG.get("symbols", []):
        if isinstance(sym, str) and sym not in out:
            out[sym] = {"type": _classify_mt5_symbol(sym),
                        "direction": "BOTH", "data_source": "mt5"}
    return out


SYMBOLS_CONFIG = _build_symbols_config()

# ============================================================
# SCORING CONFIGURATION (used by MPN.py and external modules)
# ============================================================
SCORING_CONFIG = {
    "legacy": {
        "enabled": True,
        "weight": 0.70,
        "min_score": 6,
    },
    "candlestick_scanner": {
        "enabled": True,
        "weight": 0.50,
        "min_reliability": "Moderate",
        "pattern_bonus": {"reversal": 1.5, "continuation": 1.0},
        "score_mapping": {"High": 4.0, "Moderate": 2.5, "Low/Moderate": 1.5, "Low": 0.8}
    },
    "diffeq_enhancement": {
        "enabled": True,
        "weight": 0.70,
        "indicators": ["rsi", "macd", "bollinger", "stochastic", "adx", "cci", "mfi", "obv", "parabolic"],
        "confidence_min": 40,
        "trend_boost": 1.2,
    },
    "onchain_enhancement": {
        "enabled": True,
        "weight": 0.70,
        "assets": ["BTC", "ETH", "SOL", "ADA", "DOT"],
        "mvrv_threshold": 2.0,
        "hashrate_boost": 1.2,
        "confidence_min": 50,
    },
    "quantum_enhancement": {
        "enabled": True,
        "weight": 0.70,
        "confidence_min": 45,
        "indicators": ["rsi", "macd", "bollinger", "stochastic", "adx", "ao", "cci", "mfi", "obv"],
        "phase_boost": 1.2,
    },
    "technical_analyzer": {
        "enabled": True,
        "weight": 0.70,
        "min_score": 0.50,
        "confidence_min": 50,
    },
}

# ============================================================
# HELPER FUNCTION TO COMBINE SCORES
# ============================================================
def get_combined_score(legacy_score, scanner_score, diffeq_score, onchain_score, quantum_score, tech_score, config=SCORING_CONFIG):
    """
    Calculate weighted average of all enabled scores.
    Returns (combined_score, confidence_percentage)
    """
    total_weight = 0
    weighted_sum = 0

    if config["legacy"]["enabled"]:
        w = config["legacy"]["weight"]
        total_weight += w
        weighted_sum += legacy_score * w

    if config["candlestick_scanner"]["enabled"] and scanner_score > 0:
        w = config["candlestick_scanner"]["weight"]
        total_weight += w
        weighted_sum += scanner_score * w

    if config["diffeq_enhancement"]["enabled"] and diffeq_score > 0:
        w = config["diffeq_enhancement"]["weight"]
        total_weight += w
        weighted_sum += diffeq_score * w

    if config["onchain_enhancement"]["enabled"] and onchain_score > 0:
        w = config["onchain_enhancement"]["weight"]
        total_weight += w
        weighted_sum += onchain_score * w

    if config["quantum_enhancement"]["enabled"] and quantum_score > 0:
        w = config["quantum_enhancement"]["weight"]
        total_weight += w
        weighted_sum += quantum_score * w

    if config["technical_analyzer"]["enabled"] and tech_score > 0:
        w = config["technical_analyzer"]["weight"]
        total_weight += w
        weighted_sum += tech_score * w

    if total_weight == 0:
        return 0, 0

    combined = weighted_sum / total_weight
    confidence = min(100, combined * 20)  # map score to confidence (0-100)
    return combined, confidence


# ============================================================
# SELF-TEST (if run directly)
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("MPN_CONFIG loaded successfully")
    print("=" * 60)
    print(f"Symbols (MT5 list): {len(CONFIG['symbols'])}")
    print(f"Symbols (multi-market): {len(CONFIG.get('symbols_config', {}))}")
    print(f"SYMBOLS_CONFIG (merged): {len(SYMBOLS_CONFIG)}")
    print(f"Magic: {CONFIG['magic']}")
    print(f"Max positions: {CONFIG['max_positions']}")
    print(f"Risk per trade: {CONFIG['risk_per_trade']*100:.1f}%")
    print(f"Min confidence: {CONFIG['min_confidence']}%")
    print(f"Manage manual orders: {CONFIG['manage_manual_orders']}")
    print(f"Use external signals: {CONFIG['use_external_signals']}")
    print(f"GLOBAL_DIRECTION: {GLOBAL_DIRECTION}")
    print(f"ASSET_PARAMS types: {list(ASSET_PARAMS.keys())}")
    print("-" * 60)
    print("SCORING_CONFIG weights:")
    for key, val in SCORING_CONFIG.items():
        if val.get("enabled"):
            print(f"  {key}: weight={val.get('weight', 0)}")
    print("=" * 60)
