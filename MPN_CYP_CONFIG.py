# MPN_CONFIG.py - Configuration for MarketPulse Nexus EA
# Version: 1.0 - Adapted from FX4S_CONFIG for MPN.PY and MPN_EA.py
# Optimized for WeightedStrategy30Candle, Dynamic Weight, Candle Confirmation

import MetaTrader5 as mt5   # จำเป็นสำหรับ SCALPER_TIMEFRAMES

CONFIG = {
    # ========== Symbols and Magic ==========
    "symbols": [
        #'EURUSD', 'AUDUSD', 'USDJPY', 'EURAUD', 'GBPAUD', 'USDCAD','GBPUSD',
        #'NZDUSD', 'AUDCAD', 'CADJPY', 'CHFJPY', 'EURCAD', 'GBPJPY', 'USDCHF', 'USDCNH',
        #'USDSEK', 'EURJPY', 'AUDJPY', 'NZDJPY', 'AUDNZD', 'GBPCAD', 'USDTHB','EURGBP',#'USDSGD',
        'XAUUSD','XAUJPY','XAUEUR','GAUUSD','XAUCNH',
        #'BTCUSD', 'ETHUSD', 'SOLUSD', 'XRPUSD', 'ADAUSD', 'DOTUSD', 
        #'UNIUSD', 'LTCUSD', 'BCHUSD', 'LINKUSD', 'MATICUSD', 'AVAXUSD',
    ],
    "magic": 123456,
    
    # ========== Risk Management ==========
    "lot_size": 5,  
    "use_min_sl": True,
    "use_risk_based_sizing": True,
    "risk_per_trade": 0.01,          # 5% (ปรับตามความเสี่ยง)
    "risk_per_trade_xau": 0.01,      # Risk เฉพาะ XAUUSD (2%)
    "atr_period": 14,
    "sl_atr_mult": 1.2,              # ใช้ในกรณีที่ Weighted Strategy ไม่ระบุ
    "tp_atr_mult": 1.2,
    "risk_base": "equity",

    # ========== Position Limits ==========
    "max_positions": 100,
    "max_positions_total": 100,
    "max_positions_per_symbol": 100,
    "max_total_positions_broker": 100,
    "max_pending_orders": 100,
    "pyramid": False,
    "pyramid_max_add": 3,

    # ========== Spread and Risk ==========
    "max_spread": 200,
    "max_spread_atr_ratio": 1.5,
    "risk_reward": 1,
    "max_rr": 2.5,
    "min_score": 6,
    "trade_cooldown_sec": 60,
    "min_hold_bars": 2,
    "signal_fresh_minutes": 1.0,

    # ========== Session Filter ==========
    "session_filter": False,                                                                  
    "london_start": "07:00",
    "london_end": "16:00",
    "ny_start": "12:00",
    "ny_end": "21:00",
                              
    # ========== Position Management ==========
    "use_partial_profit": False,
    "trailing_activation_rr": 0.8,
    "trailing_atr_mult": 1.0,
    "close_on_reversal": False,
    "use_smc_trailing": False,
    "trailing_lookback": 10,
    "manage_manual_orders": True,          # 🔥 เปิดใช้งานการจัดการออเดอร์ที่เปิดด้วยมือ

    # ========== Legacy (Candlestick + SMC) - ใช้ใน MPN SmartMoneyEA ==========
    "use_legacy": True,
    "legacy_weight": 0.35,
    "legacy_min_score": 6,
    "legacy_debug": True,

    "use_favorite": True,
    "use_bullish": True,
    "use_bearish": True,
    "use_confirmation": True,
    "use_institutional": True,
    "use_volume_confirm": True,
    "use_atr_filter": True,
    "use_trend_filter": True,
    "fast_ma": 21,
    "slow_ma": 50,
    "ma_method": "EMA",
    "atr_period": 10,
    "atr_threshold_points": 40,
    "weight_bos": 5,
    "weight_choch": 5,
    "weight_sweep": 5,
    "weight_ob": 5,
    "weight_fvg": 5,
    "weight_trend": 5,
    "weight_candle": 5,
    "require_htf_bias": True,
    "require_liquidity_sweep": True,
    "require_bos_or_choch": True,
    "require_ob_or_fvg": True,
    "require_candlestick": True,
    "require_volume_spike": False,
    "volume_spike_mult": 1.0,
    "pinbar_strength_min": 1.0,
    "candle_patterns": ["BullEng","BearEng","Hammer","Pierce","MStar","EStar","Sweep_Bull","Sweep_Bear"],

    # ========== WeightedStrategy30Candle (MPN Specific) ==========
    "weighted_buy_threshold": 50,      # คะแนนรวมที่ต้องสูงกว่าเพื่อ BUY
    "weighted_sell_threshold": -50,    # คะแนนรวมที่ต้องต่ำกว่าเพื่อ SELL
    "enable_dynamic_weights": True,   # เปิด/ปิดการปรับน้ำหนักกลุ่มอัตโนมัติ (ยังไม่สมบูรณ์)
    "lookback_performance": 50,        # จำนวนแท่งที่ใช้ในการประเมินประสิทธิภาพ (ถ้าเปิด dynamic)
    "use_candle_confirmation": True,   # ใช้การกรองสัญญาณขัดแย้งด้วย Candlestick
    "candle_min_reliability": "High",  # ระดับความน่าเชื่อถือขั้นต่ำ (Low, Low/Moderate, Moderate, High)
    "candle_weight_high": 4.0,
    "candle_weight_moderate": 2.0,
    "candle_weight_low_moderate": 1.0,
    "candle_weight_low": 0.5,
    "candle_reversal_multiplier": 1.5,

    # ========== Differential Equations Engine ==========
    "use_diffeq": True,
    "weight_diffeq": 0.70,
    "diffeq_confidence_min": 40,

    # ========== Quantum Engine ==========
    "use_quantum": True,
    "weight_quantum": 0.70,
    "quantum_confidence_min": 40,

    # ========== Technical Analyzer ==========
    "use_technical": True,
    "weight_technical": 0.70,
    "technical_confidence_min": 50,
    "technical_min_score": 0.30,

    # ========== Combination Threshold ==========
    "combine_threshold": 0.30,
    "combine_mode": "WEIGHTED_AVERAGE",
    "debug": True,

    # ========== Advanced Candlestick Scanner ==========
    "use_advanced_scanner": True,
    "scanner_mode": "CONFLICT_RESOLVE",
    "scanner_weight": 1.0,
    "legacy_weight_scanner": 0.5,
    "weight_high": 4.0,
    "weight_moderate": 2.5,
    "weight_low_moderate": 1.5,
    "weight_low": 0.7,
    "reversal_multiplier": 1.5,
    "continuation_multiplier": 1.0,
    "require_reversal_only": False,
    "min_reliability": "Moderate",
    "scanner_debug": True,

    # ========== Math Enhancements ==========
    "use_math_enhance": True,
    "weight_accel": 2,
    "weight_curvature": 2,
    "use_kalman_trend": True,
    "use_cycle_adaptive": True,
    "kalman_process_variance": 1e-4,
    "kalman_measurement_variance": 0.03,
    "math_boost": 1.2,
    "pattern_min_body_points": 20,

    # ========== TP Mode ==========
    "tp_mode": "ATR_MULT",
    "tp_atr_mult": 1.5,
    "auto_switch_tp": False,
    "max_tp_pct_forex": 0.015,
    "max_tp_pct_gold": 0.02,
    "max_tp_pct_crypto": 0.03,

    # ========== Order Execution ==========
    "enable_new_orders": True,
    "delete_pending_on_start": False,
    "use_market_orders": True,
    "order_mode": "MARKET_ONLY",
    "enable_market_orders": True,
    "enable_pending_orders": False,
    "pending_atr_buffer": 0.2,
    "pending_expire_minutes": 30,
    "bos_choch_lookback": 2,
}

# Additional timeframes for scalper (M1, M5, M15, M30, H1)
SCALPER_TIMEFRAMES = {
    "M1": mt5.TIMEFRAME_M1,
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1": mt5.TIMEFRAME_H1,
}

# -------------------------------------------------------------------
# SCORING WEIGHTS (ปรับให้เหมาะสมกับ MPN)
# -------------------------------------------------------------------
SCORING_CONFIG = {
    "legacy": {
        "enabled": True,
        "weight": 0.70,           # MPN SmartMoneyEA (SMC + Candlestick + WeightedStrategy30Candle)
        "min_score": 6,
    },
    "candlestick_scanner": {
        "enabled": True,
        "weight": 0.50,           # ใช้ร่วมกับ MPN แต่ลดน้ำหนักเพราะ MPN มี Candle อยู่แล้ว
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

# -------------------------------------------------------------------
# Helper function for combining scores (optional)
# -------------------------------------------------------------------
def get_combined_score(legacy_score, scanner_score, diffeq_score, onchain_score, quantum_score, tech_score, config=SCORING_CONFIG):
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
    confidence = min(100, combined * 20)
    return combined, confidence

if __name__ == "__main__":
    print("MPN_CONFIG loaded successfully")
    print(f"Symbols: {len(CONFIG['symbols'])}")
    print(f"Magic: {CONFIG['magic']}")
    print(f"WeightedStrategy30Candle threshold: BUY>{CONFIG['weighted_buy_threshold']}, SELL<{CONFIG['weighted_sell_threshold']}")