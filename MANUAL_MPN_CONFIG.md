# คู่มือการใช้งาน MPN_CONFIG.py

**โปรเจกต์:** FX Multi‑Market Bot – Version 3.0  
**ไฟล์:** `MPN_CONFIG.py`  
**อัปเดตล่าสุด:** 2026-12-18  
**ใช้กับ:** `MPN_EA.py`, `MPN.py` (SmartMoneyEA), `dashboard_server_v5.py`, `BlueSigma Installation.bat`

---

## 1. ภาพรวม

`MPN_CONFIG.py` เป็นไฟล์ตั้งค่าของ **MPN / MarketPulse Nexus** เป็นชุดค่าที่ `MPN_EA.py` ใช้ตัดสินใจเปิด-ปิดออเดอร์ และยังใช้เป็น config source ของ Dashboard ฝั่ง MPN ด้วย

| รายการ | ค่า |
|---|---|
| Magic Number | **123456** |
| EA | `MPN_EA.py` |
| Launcher | `BlueSigma Installation.bat` |
| Dashboard | `http://localhost:9115/Dashboard.html` |
| Data WebSocket | `ws://localhost:9116` |
| Command WebSocket | `ws://localhost:9192` |
| Config source ของ Dashboard | `FX5_DASH_CONFIG=MPN_CONFIG.py` |
| ใช้ร่วมกับ FX5 ได้หรือไม่ | ได้ — FX5 ใช้ magic `654321` และพอร์ต `9105/9106/9182` |

> **สำคัญ:** `MPN_CONFIG.py` และ `FXCON5.py` เป็น config คนละชุดสำหรับ EA คนละตัว ต้องเปิดใช้คนละ magic และคนละพอร์ตตามตารางด้านบน

---

## 2. ไฟล์ที่เกี่ยวข้อง

| ไฟล์ | หน้าที่ |
|---|---|
| `MPN_CONFIG.py` | เก็บ `CONFIG`, `SYMBOLS_CONFIG`, `ASSET_PARAMS`, `GLOBAL_DIRECTION`, `SCORING_CONFIG` |
| `MPN_EA.py` | Trading Engine ฝั่ง MPN ใช้ `CONFIG` จากไฟล์นี้ |
| `MPN.py` | `SmartMoneyEA` — SMC, BOS/CHOCH/MSS, FVG, OB, Liquidity, Fib, VWAP, POC, WeightedStrategy30Candle |
| `dashboard_server_v5.py` | อ่าน `SYMBOLS_CONFIG` และ `CONFIG["magic"]` ไปแสดง Dashboard |
| `BlueSigma Installation.bat` | เปิด Dashboard (พอร์ต 9115/9116/9192) + `MPN_EA.py` + HTTP server |
| `FXCON5.py` | Config ของอีก instance (FX5_EA magic `654321`) — **ไม่ใช่ไฟล์เดียวกัน** |

---

## 3. เริ่มใช้งานเร็ว

1. ปิดหน้าต่าง `MPN EA - MarketPulse Nexus` หรือ EA ที่ใช้ `MPN_CONFIG.py` อยู่
2. แก้ไขค่าใน `CONFIG = { ... }` ตามที่ต้องการ
3. ตรวจสอบไฟล์ก่อนเปิดใช้:

```powershell
cd "D:\PYWWW\vihokai_com_complete\ai_super_platform\fintechsky\FX Multi‑Market Bot – Version 3.0"
python MPN_CONFIG.py
```

จะเห็นค่าสรุป เช่น magic, จำนวน symbols, max positions, risk per trade, min confidence

4. เปิด `BlueSigma Installation.bat`
5. เปิด Dashboard: `http://localhost:9115/Dashboard.html`

> หลังแก้ไฟล์แล้ว **ต้อง restart EA** เพราะ EA โหลด config ตอนเริ่มทำงานเท่านั้น

---

## 4. โครงสร้างไฟล์

### 4.1 `CONFIG`

Dictionary หลักของระบบ ประกอบด้วยค่าทั้งหมดของ EA

### 4.2 `SYMBOLS_CONFIG`

สร้างอัตโนมัติจาก:

```python
out = dict(CONFIG["symbols_config"])
for sym in CONFIG["symbols"]:
    if sym not in out:
        out[sym] = {"type": ..., "direction": "BOTH", "data_source": "mt5"}
```

- `CONFIG["symbols"]` = รายชื่อ symbol ที่ `MPN_EA.py` วนเทรดจริง (Forex + Gold)
- `CONFIG["symbols_config"]` = metadata ของหุ้น/ดัชนี multi-market (ใช้กับ Dashboard/FX5)
- symbol ใน `symbols` ที่ไม่มีใน `symbols_config` จะถูก auto-classify:
  - ขึ้นต้น `XAU/GAU/XAG/XPT/XPD` → `commodity`
  - ขึ้นต้น `BTC/ETH/SOL/...` → `crypto`
  - ที่เหลือ → `forex`

### 4.3 `ASSET_PARAMS`

ค่าขั้นต่ำและขั้น lot แยกตามประเภทสินทรัพย์

| Type | ค่า |
|---|---|
| `forex` | `min_sl_pips=15`, `point_multiplier=10`, `lot_step=0.01`, `min_lot=0.01` |
| `stock` | `min_sl_points=0.50`, `lot_step=100`, `min_shares=100` |
| `index` | `min_sl_points=5.0`, `lot_step=1`, `min_contracts=1` |
| `commodity` | `min_sl_pips=250`, `point_multiplier=10`, `lot_step=0.01`, `min_lot=0.01` |
| `crypto` | `min_sl_points=50.0`, `lot_step=0.001`, `min_lot=0.001` |

### 4.4 `GLOBAL_DIRECTION`

ตัวเลือก:

| ค่า | ความหมาย |
|---|---|
| `"PER_SYMBOL"` | ใช้ `direction` ของแต่ละ symbol |
| `"BUY_ONLY"` | เปิดเฉพาะ BUY |
| `"SELL_ONLY"` | เปิดเฉพาะ SELL |
| `"BOTH"` | เปิดได้ทั้ง BUY และ SELL |

### 4.5 `SCORING_CONFIG`

ค่าถ่วงคะแนนของ engine ต่างๆ (ใช้โดย `MPN.py` และ modules ภายนอก):

| Engine | Weight | หมายเหตุ |
|---|---:|---|
| `legacy` | 0.70 | `min_score=6` |
| `candlestick_scanner` | 0.50 | `min_reliability=Moderate` |
| `diffeq_enhancement` | 0.70 | `confidence_min=40`, `trend_boost=1.2` |
| `onchain_enhancement` | 0.70 | `confidence_min=50`, assets BTC/ETH/SOL/ADA/DOT |
| `quantum_enhancement` | 0.70 | `confidence_min=45`, `phase_boost=1.2` |
| `technical_analyzer` | 0.70 | `min_score=0.50`, `confidence_min=50` |

ฟังก์ชัน `get_combined_score(...)` คำนวณ weighted average และแปลงเป็น confidence โดย `confidence = min(100, combined * 20)`

---

## 5. รายชื่อ Symbol ของ MPN

### 5.1 `CONFIG["symbols"]` — symbol ที่ MPN_EA เทรดจริง

ปัจจุบันเป็น **Forex + Gold จำนวน 27 ตัว**:

```text
EURUSD GBPUSD AUDUSD NZDUSD USDCAD USDCHF
EURAUD GBPAUD EURCAD GBPCAD AUDCAD AUDNZD EURGBP
USDJPY EURJPY AUDJPY NZDJPY CADJPY CHFJPY GBPJPY
USDCNH USDSEK USDTHB
XAUUSD XAUJPY XAUEUR XAUCNH
```

> Crypto ใน `symbols` ถูก comment ไว้ (`BTCUSD`, `ETHUSD`, ...) ถ้าต้องการเปิดให้ uncomment

### 5.2 `CONFIG["symbols_config"]` — metadata multi-market

มี 13 รายการ: หุ้นไทย (SET50, SET100, ADVANC, PTT), ดัชนีญี่ปุ่น (`^N225`), หุ้นญี่ปุ่น (`7203.T`), ฮ่องกง (`^HSI`, `0700.HK`), สหรัฐ (`^GSPC`, `AAPL`, `MSFT`), EU (`DAX`, `^STOXX50E`)

รูปแบบ:

```python
"ADVANC.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
"PTT.BK":    {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
```

> หมายเหตุ: `MPN_EA.py` วนเทรดจาก `CONFIG["symbols"]` เท่านั้น ส่วน `symbols_config` ใช้กับ Dashboard และ compatibility กับ FX5

### 5.3 วิธีเพิ่ม/ลบ Symbol

- **เพิ่ม symbol ที่ EA ควรเทรด**: เพิ่มใน `CONFIG["symbols"]`
- **เพิ่ม metadata/หุ้นให้ Dashboard**: เพิ่มใน `CONFIG["symbols_config"]`
- **ลบ symbol**: ลบออกจาก list/dict ที่เกี่ยวข้อง

---

## 6. ค่าความเสี่ยงและ Position Sizing (ค่าปัจจุบัน)

| Key | ค่า | ความหมาย |
|---|---|---|
| `lot_size` | `0.01` | fallback เท่านั้น ไม่ใช่เพดาน |
| `max_lot` | **0.5** | เพดาน lot ต่อออเดอร์ Forex/Commodity |
| `use_min_sl` | `True` | บังคับระยะ SL ขั้นต่ำ |
| `risk_per_trade` | **0.005** | เสี่ยง 0.5% ต่อไม้ |
| `risk_per_trade_xau` | **0.005** | ทองคำเสี่ยง 0.5% |
| `risk_base` | `"equity"` | ใช้ equity เป็นฐานคำนวณ (`equity` / `balance` / `free_margin`) |
| `atr_period` | `14` | ATR period |
| `sl_atr_mult` | `1.5` | SL = ATR × 1.5 |
| `tp_atr_mult` | `2.0` | TP = ATR × 2.0 (สำหรับ MPN engine) |
| `risk_reward` | **1.5** | EA ใช้ RR นี้กำหนด TP |
| `max_rr` | **2.5** | เพดาน RR |

> `MPN_EA.py` ใช้ risk-based sizing โดยคำนวณจาก `risk_per_trade`; ค่า `use_risk_based_sizing` เป็นค่า compatibility ไม่ได้สลับโหมดใน EA

---

## 7. Position Limits และ Trading Restrictions

| Key | ค่า | ความหมาย |
|---|---|---|
| `max_positions` | **5** | เปิดพร้อมกันสูงสุด 5 ไม้ |
| `max_positions_total` | **5** | เพดานรวม |
| `max_positions_per_symbol` | **1** | 1 symbol ต่อ 1 ไม้ |
| `max_positions_same_direction` | **2** | ไม้ทิศทางเดียวกันสูงสุด 2 |
| `max_total_positions_broker` | `20` | เพดาน safety ระดับ broker |
| `max_pending_orders` | `5` | จำนวน pending สูงสุด (ถ้าใช้โหมด pending) |
| `pyramid` | **False** | ห้ามเปิดไม้เพิ่ม symbol เดิม |
| `pyramid_max_add` | `2` | จำนวนไม้เพิ่มต่อ symbol (ใช้เมื่อ `pyramid=True`) |

---

## 8. Spread, Cooldown และ Timing

| Key | ค่า | ความหมาย |
|---|---|---|
| `max_spread` | `20000` | spread สูงสุด (points) |
| `max_spread_atr_ratio` | `20` | spread / ATR ratio |
| `trade_cooldown_sec` | `60` | เว้นเวลาเทรดซ้ำ symbol เดิม |
| `min_hold_bars` | `2` | **unused** (เก็บไว้เพื่อ compatibility) |
| `signal_fresh_minutes` | `2.0` | อายุสัญญาณสูงสุด |
| `min_confidence` | **50** | confidence ขั้นต่ำก่อนเปิดไม้ (โหมดกลาง) |

---

## 9. Session Filter

| Key | ค่า | ความหมาย |
|---|---|---|
| `session_filter` | `False` | ปิดใช้งานตัวกรองเวลา |
| `london_start` / `london_end` | `07:00` / `16:00` | เวลา London (UTC) |
| `ny_start` / `ny_end` | `12:00` / `21:00` | เวลา New York (UTC) |

ถ้าเปิด `session_filter=True` EA จะเทรดเฉพาะช่วงเวลาที่กำหนด

---

## 10. Position Management (Exit Rules)

| Key | ค่า | ความหมาย |
|---|---|---|
| `use_partial_profit` | **True** | ปิดครึ่งไม้ที่ RR ≈ 1.0 และย้าย SL ไป breakeven |
| `trailing_activation_rr` | `1.5` | RR ที่เริ่ม trailing |
| `trailing_atr_mult` | `2.0` | ระยะ trailing = ATR × 2.0 |
| `use_smc_trailing` | `False` | เปิด SMC trailing หรือไม่ |
| `close_on_reversal` | `False` | ปิดไม้เมื่อสัญญาณกลับทางหรือไม่ |
| `trailing_lookback` | `15` | lookback ของ trailing |
| `manage_manual_orders` | **False** | ไม่แตะออเดอร์ manual (magic=0) — ตรงกับ FXCON5 |

> ค่าเริ่มต้นคือ `False` เพื่อไม่ให้ EA ไปแก้ SL/TP ของออเดอร์ที่เปิดด้วยมือ (magic=0) ถ้าต้องการให้จัดการออเดอร์ manual ให้เปลี่ยนเป็น `True`

> การปิดครึ่งไม้ใช้เงื่อนไข `pos.volume > volume_min * 1.2` และมี `partial_done` กันปิดซ้ำต่อ ticket

---

## 11. External Signals, AI และ Pro Mode

| Key | ค่า | ความหมาย |
|---|---|---|
| `use_external_signals` | `True` | ใช้ Technical, Quantum, DiffEq, OnChain, Harmonic |
| `debug` | `True` | พิมพ์ log รายละเอียด |
| `fx5_pro_mode` | `False` | ปิด Pro mode |
| `fx5_ai_enabled` | `False` | ปิด AI (Python only) |

การเปิด AI ต้องเปิดทั้งสอง:

1. `fx5_pro_mode = True`
2. `fx5_ai_enabled = True`

หรือใช้ environment variable:

```powershell
set FX5_PRO_MODE=1
set FX5_AI_ENABLED=1
```

> ปิด AI = ไม่มีการเรียก AI และไม่มีค่าใช้จ่าย AI

---

## 12. Order Execution

| Key | ค่า | ความหมาย |
|---|---|---|
| `enable_new_orders` | `True` | อนุญาตเปิดออเดอร์ใหม่ |
| `delete_pending_on_start` | `False` | ลบ pending ตอนเริ่ม |
| `use_market_orders` | `True` | ใช้ market order |
| `order_mode` | `"MARKET_ONLY"` | โหมดส่งออเดอร์ |
| `enable_market_orders` | `True` | เปิด market order |
| `enable_pending_orders` | `False` | ปิด pending order |
| `pending_atr_buffer` | `0.2` | ระยะ buffer ของ pending |
| `pending_expire_minutes` | `30` | อายุ pending |

---

## 13. TP Mode (ส่วนใหญ่เป็น compatibility)

| Key | ค่า |
|---|---|
| `tp_mode` | `"FIXED"` |
| `tp_atr_mult` | `2.0` |
| `auto_switch_tp` | `True` |
| `max_tp_pct_forex` | `0.012` |
| `max_tp_pct_gold` | `0.04` |
| `max_tp_pct_crypto` | `0.03` |

> `tp_mode`, `auto_switch_tp` และ `max_tp_pct_*` ถูกเก็บไว้เพื่อ compatibility; `MPN_EA.py` ใช้ `risk_reward` ในการคำนวณ TP เป็นหลัก

---

## 14. Legacy / SMC / Candlestick

> **หมายเหตุสำคัญ:** ค่าในข้อ 14.1–14.2 (`use_favorite`, `use_bullish`, `weight_bos`, `fast_ma`, ...) เป็นชุดที่ `FX5.py` ใช้ประเมิน legacy bar ไม่ได้ถูกเรียกในเส้นทาง `MPN_EA.py → MPN.py (SmartMoneyEA)` ปัจจุบัน จึงไม่มีผลกับ MPN_EA โดยตรง
>
> ค่าในข้อ 14.3 (`require_*`) ถูกบังคับใช้จริงใน `MPN.py` แล้ว

### 14.1 ค่าพื้นฐาน

| Key | ค่า |
|---|---|
| `use_legacy` | `True` |
| `legacy_weight` | `0.25` |
| `legacy_min_score` | `4` |
| `legacy_debug` | `True` |
| `use_favorite` | `True` |
| `use_bullish` | `True` |
| `use_bearish` | `True` |
| `use_confirmation` | `True` |
| `use_institutional` | `True` |
| `use_volume_confirm` | `False` |
| `use_atr_filter` | `True` |
| `use_trend_filter` | `True` |
| `fast_ma` | `21` |
| `slow_ma` | `55` |
| `ma_method` | `"EMA"` |
| `atr_period` | `14` |
| `atr_threshold_points` | `80` |

### 14.2 ค่าน้ำหนัก SMC

| Key | ค่า |
|---|---|
| `weight_bos` | `3` |
| `weight_choch` | `3` |
| `weight_sweep` | `2` |
| `weight_ob` | `3` |
| `weight_fvg` | `2` |
| `weight_trend` | `3` |
| `weight_candle` | `4` |

### 14.3 Requirement Flags

| Key | ค่า | ผลกับ MPN SmartMoneyEA |
|---|---|---|
| `require_htf_bias` | `True` | signal ต้องสอดคล้อง trend |
| `require_liquidity_sweep` | `False` | ไม่บังคับ sweep |
| `require_bos_or_choch` | `False` | ไม่บังคับในโหมดกลาง (เดิม True) |
| `require_ob_or_fvg` | `False` | ไม่บังคับในโหมดกลาง (เดิม True) |
| `require_candlestick` | `True` | **ยังไม่ถูกบังคับใน MPN_EA ปัจจุบัน** |
| `require_volume_spike` | `False` | **ยังไม่ถูกบังคับใน MPN_EA ปัจจุบัน** |
| `volume_spike_mult` | `1.0` | เก็บไว้สำหรับส่วนขยาย |
| `pinbar_strength_min` | `1.2` | **ยังไม่ถูกบังคับใน MPN_EA ปัจจุบัน** |
| `candle_patterns` | `["BullEng","BearEng","Hammer","Pierce","DarkC","MStar","EStar"]` | **รายการอ้างอิง ยังไม่ถูกใช้เป็น whitelist ใน MPN_EA ปัจจุบัน** |

---

## 15. Weighted Strategy 30 Candle และ Engine ภายนอก

### 15.1 Weighted Strategy

| Key | ค่า |
|---|---|
| `weighted_buy_threshold` | `5` |
| `weighted_sell_threshold` | `-5` |
| `enable_dynamic_weights` | `True` |
| `lookback_performance` | `50` |
| `use_candle_confirmation` | `True` |
| `candle_min_reliability` | `"Moderate"` |
| `candle_weight_high` | `4.0` |
| `candle_weight_moderate` | `2.0` |
| `candle_weight_low_moderate` | `1.0` |
| `candle_weight_low` | `0.5` |
| `candle_reversal_multiplier` | `1.5` |

### 15.2 DiffEq

`use_diffeq=True`, `weight_diffeq=0.40`, `diffeq_confidence_min=25`

### 15.3 Quantum

`use_quantum=True`, `weight_quantum=0.40`, `quantum_confidence_min=25`

### 15.4 Technical Analyzer

`use_technical=True`, `weight_technical=0.30`, `technical_confidence_min=25`, `technical_min_score=0.25`

### 15.5 Combination

`combine_threshold=0.30`, `combine_mode="WEIGHTED_AVERAGE"`

### 15.6 Advanced Scanner

`use_advanced_scanner=True`, `scanner_mode="CONFLICT_RESOLVE"`, `scanner_weight=1.2`, `legacy_weight_scanner=0.4`, `weight_high=4.0`, `weight_moderate=2.5`, `weight_low_moderate=1.5`, `weight_low=0.7`, `reversal_multiplier=1.8`, `continuation_multiplier=1.2`, `require_reversal_only=False`, `min_reliability="Moderate"`, `scanner_debug=True`

### 15.7 Math Enhancements

`use_math_enhance=True`, `weight_accel=2`, `weight_curvature=2`, `use_kalman_trend=True`, `use_cycle_adaptive=True`, `kalman_process_variance=1e-4`, `kalman_measurement_variance=0.03`, `math_boost=1.2`, `pattern_min_body_points=20`

---

## 16. Compatibility / FX5 Aliases

คีย์กลุ่มนี้มีไว้ให้ `FX5.py` หรือโมดูลอื่นอ่านได้ ไม่ทำให้ config นี้เป็น FXCON5:

| Key | ค่า |
|---|---|
| `weight_legacy` | `0.25` |
| `use_cost_model` | `False` |
| `cost_n_events` | `1000` |
| `cost_sl_mult` | `1.5` |
| `use_de_core` | `False` |
| `weight_de_core` | `0.15` |
| `de_confidence_min` | `40` |
| `use_global_scan` | `False` |
| `weight_global_scan` | `0.10` |
| `gscan_confidence_min` | `40` |
| `use_onchain` | `True` |
| `weight_onchain` | `0.05` |
| `onchain_confidence_min` | `40` |
| `use_quantum_all` | `False` |
| `weight_quantum_all` | `0.10` |
| `quantum_all_confidence_min` | `40` |
| `stock_default_shares` | `100` |
| `index_default_contracts` | `1` |
| `use_mpn` | `True` |
| `weight_mpn` | `0.30` |
| `mpn_confidence_min` | `50` |

> ค่า `mpn_confidence_min` ถูกปรับเป็น `50` ให้ตรงกับ `FXCON5.py` แล้ว (โหมดกลาง)

---

## 17. ตรวจสอบค่าจริงหลังแก้

```powershell
cd "D:\PYWWW\vihokai_com_complete\ai_super_platform\fintechsky\FX Multi‑Market Bot – Version 3.0"
python -c "import MPN_CONFIG as m; c=m.CONFIG; print('magic',c['magic']); print('symbols',len(c['symbols'])); print('symbols_config',len(c['symbols_config'])); print('max_lot',c['max_lot']); print('risk',c['risk_per_trade']); print('RR',c['risk_reward']); print('max_positions',c['max_positions']); print('min_confidence',c['min_confidence'])"
```

หรือดูสรุปจาก self-test:

```powershell
python MPN_CONFIG.py
```

---

## 18. ปัญหาที่พบบ่อย

| อาการ | สาเหตุที่เป็นไปได้ | วิธีแก้ |
|---|---|---|
| เปิด EA แล้ว error `cannot access local variable 'reasons'` | ยังรันโค้ดเก่า | ปิด EA / launcher ทั้งหมดแล้ว restart |
| EA ไม่เปิดไม้ใหม่ | `max_positions` เต็ม 5 หรือ `max_positions_same_direction` เต็ม 2 | รอไม้เดิมปิด หรือตรวจสอบพอร์ต |
| เปิดไม้เดิมซ้ำไม่ได้ | `pyramid=False` | ตั้งใจให้เป็นแบบนี้เพื่อลด risk |
| ไม้เล็กไม่ปิดครึ่ง | โค้ดเวอร์ชันเก่า | ใช้โค้ดล่าสุดที่ใช้ `volume_min` |
| EA ไม่ทำงาน | `enable_new_orders=False` หรือ `min_confidence` สูงเกิน | ตรวจสอบค่า |
| Dashboard ขึ้น symbol ไม่ครบ | Dashboard หรือ EA ใช้คนละ config/พอร์ต | ตรวจ URL 9115 และ env `FX5_DASH_CONFIG=MPN_CONFIG.py` |
| เปิดพร้อม FX5 แล้วชนกัน | ใช้พอร์ตซ้ำหรือ magic ซ้ำ | FX5 = 654321 / MPN = 123456 และแยกพอร์ต 9115/9116/9192 |
| EA ไปแก้ไม้ manual | `manage_manual_orders=True` | เปลี่ยนเป็น `False` ถ้าไม่ต้องการ |

---

## 19. Checklist ก่อนใช้งานจริง

- [ ] `magic` เป็น `123456` และไม่ซ้ำกับ FX5 (`654321`)
- [ ] เปิดด้วย `BlueSigma Installation.bat` และพอร์ต `9115/9116/9192`
- [ ] `max_lot=0.5`, `risk_per_trade=0.005`, `max_positions=5`, `max_positions_same_direction=2`
- [ ] `pyramid=False`, `min_confidence=50`
- [ ] `risk_reward=1.5`, `use_partial_profit=True`
- [ ] `manage_manual_orders=False` (ค่าเริ่มต้น)
- [ ] ปิด/restart EA หลังแก้ไฟล์
- [ ] ตรวจ log ว่าไม่มี error `reasons`
- [ ] ตรวจพอร์ตใน MT5 ว่า magic แยกกันถูกต้อง

---

## 20. หมายเหตุด้านความเสี่ยง

- `MPN_EA` และ `FX5_EA` ใช้บัญชี MT5 เดียวกันได้ แต่ความเสี่ยงรวมจะเพิ่มขึ้นถึงสองเท่า
- ถ้าเปิดทั้งสองตัว ควรตรวจจำนวนไม้รวมไม่ให้เกินแผน risk ที่รับได้
- ค่า `use_partial_profit=True` ช่วยล็อกกำไรบางส่วนและลดความเสี่ยง แต่ไม่ได้การันตีกำไร
- หลังปรับค่าควรทดสอบบนบัญชี demo หรือ period สั้นๆ ก่อนใช้เงินจริง
