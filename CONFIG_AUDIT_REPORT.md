# รายงานตรวจสอบ Config กับ EA

**วันที่:** 2026-12-18  
**ขอบเขต:** `MPN_CONFIG.py` เทียบกับ `MPN_EA.py` / `MPN.py` และ `FXCON5.py` เทียบกับ `FX5_EA.PY` / `FX5.py` / `dashboard_server_v5.py`

---

## 1. สรุปผลการตรวจ

| รายการ | MPN_CONFIG.py | FXCON5.py |
|---|---|---|
| Magic | 123456 | 654321 |
| EA หลัก | MPN_EA.py | FX5_EA.PY |
| Launcher | BlueSigma Installation.bat | FX5 System Launcher.bat |
| Dashboard ports | 9115 / 9116 / 9192 | 9105 / 9106 / 9182 |
| Config source | `FX5_DASH_CONFIG=MPN_CONFIG.py` | `FX5_DASH_CONFIG=FXCON5.py` |
| จำนวน key ใน CONFIG (หลังแก้) | 158 | 147 |

**ผลหลังแก้ไข:**

- ไม่มี key ซ้ำใน `CONFIG` ของทั้งสองไฟล์แล้ว
- ค่าความเสี่ยงและ position limits ตรงกันทั้งหมด
- ค่าที่ต่างกันโดยเจตนามีเพียง:
  - `magic` (123456 vs 654321)
  - `symbols` (รายการ symbol ต่างกัน)
  - `pending_atr_buffer` (0.2 vs 0.3)
  - `pending_expire_minutes` (30 vs 60)
- ตรวจ syntax (AST) ผ่านทั้งสองไฟล์และ EA ทั้งสองตัว

---

## 2. สิ่งที่แก้ในการตรวจรอบนี้

### 2.1 ลบ key ซ้ำ

| ไฟล์ | key ซ้ำ | ผล |
|---|---|---|
| `MPN_CONFIG.py` | `tp_atr_mult` | ลบตัวซ้ำในส่วน TP MODE ออก คงค่า 2.0 |
| `MPN_CONFIG.py` | `atr_period` | ลบตัวซ้ำในส่วน Legacy ออก คงค่า 14 |
| `FXCON5.py` | `stock_default_shares` | ลบตัวหน้า (200) ออก เหลือค่าที่มีผลจริง 100 |
| `FXCON5.py` | `index_default_contracts` | ลบตัวซ้ำออก เหลือ 1 |

### 2.2 ปรับค่าให้ตรงกับ FXCON5

ใน `MPN_CONFIG.py`:

- `manage_manual_orders`: True → **False**
- `use_risk_based_sizing`: False → **True**
- `use_onchain`: False → **True**
- `mpn_confidence_min`: 50 → **60**

ใน `FXCON5.py`:

- `lot_size`: 1 → **0.01** (base volume fallback; ลดความเสี่ยงถ้ามีโค้ดเก่าอ่านค่านี้)

### 2.3 ค่าความเสี่ยงที่ตรงกันแล้ว

| Key | MPN_CONFIG | FXCON5 |
|---|---|---|
| `risk_per_trade` | 0.005 | 0.005 |
| `risk_per_trade_xau` | 0.005 | 0.005 |
| `risk_reward` | 1.5 | 1.5 |
| `max_rr` | 2.5 | 2.5 |
| `max_lot` | 0.5 | 0.5 |
| `max_positions` | 5 | 5 |
| `max_positions_total` | 5 | 5 |
| `max_positions_per_symbol` | 1 | 1 |
| `max_positions_same_direction` | 2 | 2 |
| `pyramid` | False | False |
| `min_confidence` | 60 | 60 |
| `use_partial_profit` | True | True |
| `use_smc_trailing` | False | False |
| `close_on_reversal` | False | False |
| `manage_manual_orders` | False | False |
| `debug` | True | True |

---

## 3. Key ที่ EA อ่านจริง

### 3.1 MPN_EA.py + MPN.py

### 3.1.1 ถูกใช้จริง (โดยตรงหรือผ่าน ai_bridge)

- symbol/magic: `symbols`, `magic`
- risk: `risk_per_trade`, `risk_per_trade_xau`, `risk_base`, `atr_period`, `sl_atr_mult`, `max_lot`, `use_min_sl`
- TP/SL: `risk_reward`, `tp_atr_mult` (ใช้ใน MPN indicator)
- limits: `max_positions`, `max_total_positions_broker`, `max_positions_same_direction`, `pyramid`
- spread/time: `max_spread`, `max_spread_atr_ratio`, `trade_cooldown_sec`, `min_confidence`
- session: `session_filter`, `london_start/end`, `ny_start/end`
- exit: `use_partial_profit`, `use_smc_trailing`, `close_on_reversal`, `trailing_atr_mult`
- manual orders: `manage_manual_orders`
- signals: `use_external_signals`, `fx5_pro_mode` (ผ่าน `ai_bridge`), `fx5_ai_enabled`, `ai_min_score_to_call`
- Weighted Strategy: `weighted_buy_threshold`, `weighted_sell_threshold`, `enable_dynamic_weights`, `lookback_performance`, `use_candle_confirmation`, `candle_min_reliability`, `candle_weight_*`, `candle_reversal_multiplier`
- SMC requirements: `require_htf_bias`, `require_liquidity_sweep`, `require_bos_or_choch`, `require_ob_or_fvg`, `min_confluence` (ถ้ามี)
- indicator weights (MPN internal): `fib_levels`, `min_confluence`, `sl_atr_mult`, `tp_atr_mult`, `atr_period`
- other: `enable_new_orders`, `debug`

### 3.1.2 ไม่มีผลกับ MPN_EA ในโค้ดปัจจุบัน

กลุ่มส่วนใหญ่เป็น **FX5 compatibility** หรือ reserved:

```text
symbols_config (ใช้สร้าง SYMBOLS_CONFIG ให้ Dashboard)
max_positions_total, max_positions_per_symbol, max_pending_orders, pyramid_max_add
min_hold_bars, use_market_orders, order_mode, enable_market_orders, enable_pending_orders
pending_atr_buffer, pending_expire_minutes
tp_mode, auto_switch_tp, max_tp_pct_gold, max_tp_pct_crypto
legacy_debug, use_legacy, legacy_weight, legacy_min_score
use_favorite, use_bullish, use_bearish, use_confirmation, use_institutional,
use_volume_confirm, use_atr_filter, use_trend_filter, fast_ma, slow_ma, ma_method,
atr_threshold_points, weight_bos, weight_choch, weight_sweep, weight_ob,
weight_fvg, weight_trend, weight_candle
require_candlestick, require_volume_spike, volume_spike_mult, pinbar_strength_min, candle_patterns
scanner_mode, scanner_weight, legacy_weight_scanner, continuation_multiplier,
require_reversal_only, min_reliability, scanner_debug
use_kalman_trend, use_cycle_adaptive, math_boost, pattern_min_body_points
use_risk_based_sizing, bos_choch_lookback, onchain_confidence_min
use_diffeq, weight_diffeq, diffeq_confidence_min
use_quantum, weight_quantum, quantum_confidence_min
use_technical, weight_technical, technical_confidence_min, technical_min_score
combine_threshold, combine_mode
use_advanced_scanner
use_math_enhance, weight_accel, weight_curvature,
kalman_process_variance, kalman_measurement_variance
weight_legacy, use_cost_model, cost_n_events, cost_sl_mult,
use_de_core, weight_de_core, de_confidence_min,
use_global_scan, weight_global_scan, gscan_confidence_min,
use_onchain, weight_onchain,
use_quantum_all, weight_quantum_all, quantum_all_confidence_min,
stock_default_shares, index_default_contracts,
use_mpn, weight_mpn, mpn_confidence_min
```

> หมายเหตุ: `use_legacy`, `use_favorite`, `weight_bos`, `fast_ma` ฯลฯ ถูกใช้ใน `FX5.py` แต่ **ไม่ถูกใช้ใน `MPN_EA.py → MPN.py (SmartMoneyEA)`** และไม่ควรคาดหวังว่าค่าเหล่านี้จะเปลี่ยนพฤติกรรม MPN_EA
>
> `fx5_pro_mode` ถูกอ่านผ่าน `ai_bridge` ไม่ได้อ่านใน `MPN_EA.py` โดยตรง แต่มีผลกับ AI gate จริง

### 3.2 FX5_EA.PY + FX5.py

### 3.2.1 ถูกใช้จริง

- symbol/magic: `symbols`, `SYMBOLS_CONFIG`, `magic`
- risk: `risk_per_trade`, `risk_per_trade_xau`, `risk_per_trade_crypto`, `risk_base`,
  `max_lot`, `crypto_max_lot`, `use_min_sl`
- position: `max_positions`, `pyramid`, `max_positions_same_direction`, `STOP/partial/trailing`
- SL/TP: `sl_atr_mult`, `sl_atr_mult_crypto`, `atr_period`, `risk_reward`,
  `max_rr` (FX5.py), `entry_htf_filter`, `entry_htf_timeframe`, `entry_htf_ema_fast/slow`
- confidence: `min_confidence`, `mpn_confidence_min` (FX5.py/MPN layer)
- legacy: `use_legacy`, `legacy_weight`, `legacy_min_score`, `use_favorite`, `use_bullish`,
  `use_bearish`, `use_confirmation`, `use_institutional`, `use_volume_confirm`,
  `use_atr_filter`, `use_trend_filter`, `fast_ma`, `slow_ma`, `ma_method`,
  `atr_threshold_points`, `atr_period`, `weight_bos/choch/sweep/ob/fvg/trend/candle`
- requirements: `require_htf_bias`, `require_liquidity_sweep`, `require_bos_or_choch`,
  `require_ob_or_fvg`
- external engines: `use_diffeq`, `use_quantum`, `use_technical`, `use_onchain`,
  `use_quantum_all` และ weights/confidence_min ที่เกี่ยวข้อง
- AI: `fx5_ai_enabled`, `ai_min_score_to_call`, `fx5_pro_mode` (ผ่าน ai_bridge)
- scanner: `use_most_active_scanner`, `most_active_rescan_hours`, `most_active_count`,
  `most_active_markets` (อ่านใน `most_active_scanner.py`)
- execution: `enable_new_orders`, `delete_pending_on_start`, `trade_cooldown_sec`,
  `signal_fresh_minutes`, `session_filter`
- symbol DB: `use_symbol_db`, `symbol_db_verbose`
- display/debug: `debug`

### 3.2.2 ไม่ถูกอ่านในโมดูลหลัก (ตรวจแล้ว)

```text
use_risk_based_sizing (FX5_EA ใช้ risk-based อยู่แล้ว)
max_positions_total, max_positions_per_symbol (pyramid/max_positions ครอบคลุม)
pinbar_strength_min, candle_patterns
onchain_confidence_min
scanner_mode, scanner_weight, legacy_weight_scanner, continuation_multiplier,
require_reversal_only, min_reliability, scanner_debug
use_kalman_trend, use_cycle_adaptive
tp_mode, auto_switch_tp, max_tp_pct_gold
use_market_orders, order_mode, pending_atr_buffer, pending_expire_minutes
bos_choch_lookback
symbol_db_path (FX5 ค้นหาไฟล์อัตโนมัติอยู่แล้ว)
```

> `most_active_rescan_hours/count/markets` ถูกอ่านใน `most_active_scanner.py` จึงไม่ใช่คีย์ตาย

---

## 4. ข้อควรระวังจากการตรวจ

1. **MPN_EA เทรดเฉพาะ `CONFIG["symbols"]` (27 ตัว)** ไม่ได้เทรดหุ้น/ดัชนีใน `symbols_config` — `symbols_config` ใช้กับ Dashboard/FX5
2. **Legacy block ใน MPN_CONFIG ไม่มีผลกับ MPN_EA** — ถ้าต้องการให้มีผล ต้องเพิ่มการเรียก `evaluate_bar` ใน MPN_EA หรือใช้ FX5_EA แทน
3. **`manage_manual_orders`** ถูกปรับเป็น `False` ทั้งสอง EA เพื่อไม่ให้ไปแก้ไม้ manual โดยไม่ตั้งใจ
4. **`lot_size`** ไม่ใช่ขนาดไม้จริงใน FX5_EA/MPN_EA (ใช้ risk-based sizing) แต่ปรับเป็น `0.01` เพื่อความปลอดภัยของโค้ดเก่าที่อ่านค่านี้
5. **`max_positions_total` และ `max_positions_per_symbol`** ยังไม่ถูกอ่านโดย EA โดยตรง (ใช้ `max_positions`, `pyramid`, `max_positions_same_direction` แทน)
6. **การเปิดทั้งสอง EA พร้อมกัน** เพิ่ม exposure รวมเป็นสองเท่า ต้องติดตามจำนวนไม้รวม

---

## 5. คำสั่งตรวจสอบซ้ำ

```powershell
cd "D:\PYWWW\vihokai_com_complete\ai_super_platform\fintechsky\FX Multi‑Market Bot – Version 3.0"
python -c "import MPN_CONFIG as m, FXCON5 as f; print('MPN magic',m.CONFIG['magic']); print('FX magic',f.CONFIG['magic']); print('MPN symbols',len(m.CONFIG['symbols']),'merged',len(m.SYMBOLS_CONFIG)); print('FX symbols',len(f.SYMBOLS_CONFIG),'config symbols',len(f.CONFIG['symbols']))"
```

```powershell
python -c "import MPN_CONFIG as m, FXCON5 as f; keys=['risk_per_trade','risk_reward','max_lot','max_positions','max_positions_same_direction','min_confidence','pyramid','use_partial_profit','manage_manual_orders']; [print(k, m.CONFIG.get(k), f.CONFIG.get(k)) for k in keys]"
```

---

## 6. สรุป

- **แก้แล้ว:** key ซ้ำทั้งหมด, ค่า risk/exit/position limit ที่ไม่ตรงกัน, `manage_manual_orders`, `use_onchain`, `use_risk_based_sizing`, `mpn_confidence_min`, `lot_size`
- **ยืนยันแล้ว:** ทั้งสอง config import ได้, AST ผ่าน, magic/พอร์ตแยกกัน, ค่าความเสี่ยงตรงกัน
- **ยังไม่ตรงกับความคาดหวังของชื่อคีย์:** Legacy scoring keys ของ `MPN_CONFIG.py` ไม่มีผลกับ MPN_EA (มีผลเฉพาะ FX5.py), และคีย์ reserved บางตัวยังไม่ถูกอ่าน — ระบุไว้ในรายการด้านบนแล้ว
