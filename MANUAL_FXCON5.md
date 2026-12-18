# คู่มือการใช้งาน FXCON5.py

**โปรเจกต์:** FX Multi‑Market Bot – Version 3.0  
**ไฟล์:** `FXCON5.py`  
**อัปเดตล่าสุด:** 2026-12-18  
**ใช้กับ:** `FX5.py`, `FX5_EA.PY`, `dashboard_server_v5.py`, `FX5 System Launcher.bat`  
**แหล่ง watchlist หุ้น:** `YfinanceImport.py`

---

## 1. ภาพรวม

`FXCON5.py` เป็นไฟล์ config หลักของฝั่ง **FX5** ใช้กำหนด:

- รายการ symbol ทุกตลาด (Forex, Commodity, Crypto, หุ้น, ดัชนี)
- ชนิดสินทรัพย์ ทิศทางการเทรด และแหล่งข้อมูล
- ค่าความเสี่ยง (risk, lot, SL/TP, partial profit, trailing)
- ค่า Legacy / SMC / Candlestick และ engine ภายนอก
- การนำเข้าหุ้นจาก `YfinanceImport.py`
- metadata หมวดหมู่สำหรับ Dashboard

| รายการ | ค่า |
|---|---|
| Magic Number | **654321** |
| EA หลัก | `FX5_EA.PY` |
| Library | `FX5.py` |
| Launcher | `FX5 System Launcher.bat` |
| Dashboard | `http://localhost:9105/Dashboard.html` |
| Data WebSocket | `ws://localhost:9106` |
| Command WebSocket | `ws://localhost:9182` |
| Control API | `http://localhost:9010/status` |
| Config source ของ Dashboard | `FX5_DASH_CONFIG=FXCON5.py` |

> **สำคัญ:** FXCON5 คือ instance `magic=654321` ส่วน `MPN_CONFIG.py` คือ `magic=123456` — สองชุดนี้แยกกันแต่เปิดพร้อมกันได้ถ้าใช้พอร์ตคนละชุด

---

## 2. ไฟล์ที่เกี่ยวข้อง

| ไฟล์ | หน้าที่ |
|---|---|
| `FXCON5.py` | Config หลักของฝั่ง FX5 |
| `YfinanceImport.py` | Watchlist หุ้นไทย/US แบ่งหมวด (SET50, ไทยเพิ่มเติม, US โมเมนตัม, US เพิ่มเติม) |
| `FX5.py` | Multi-market engine + legacy evaluator + helpers + symbol DB sync |
| `FX5_EA.PY` | Trading Engine ที่ใช้ `CONFIG` และ `SYMBOLS_CONFIG` จาก FXCON5 |
| `symbols_master.json` | Symbol database เพิ่มเติม (merge ตอน `FX5.py` import) |
| `dashboard_server_v5.py` | อ่าน config ไปทำ Dashboard + grouped symbol dropdown |
| `FX5 System Launcher.bat` | เปิด Dashboard/EA/AI Hub/Diagnostic/Control server |
| `MPN_CONFIG.py` | Config ของ MPN instance (magic `123456`) — คนละไฟล์ |

---

## 3. เริ่มใช้งานเร็ว

1. ปิด `FX5_EA.PY`, Dashboard, HTTP server และหน้าต่าง `FX5 *` เดิม
2. แก้ไขค่าใน `FXCON5.py`
3. ตรวจสอบการ import:

```powershell
cd "D:\PYWWW\vihokai_com_complete\ai_super_platform\fintechsky\FX Multi‑Market Bot – Version 3.0"
python -c "import FXCON5 as f; print('symbols',len(f.SYMBOLS_CONFIG)); print('config symbols',len(f.CONFIG['symbols'])); print('magic',f.CONFIG['magic']); print('markets',len(f.get_symbol_groups()))"
```

4. เปิด `FX5 System Launcher.bat`
5. เข้า Dashboard: `http://localhost:9105/Dashboard.html`

> หลังแก้ config ต้อง restart `FX5_EA.PY` ผ่าน launcher ใหม่ทุกครั้ง

---

## 4. โครงสร้างไฟล์

### 4.1 ส่วน 0: Import YfinanceImport.py

```python
from YfinanceImport import (
    WATCHLIST_TH, WATCHLIST_US,
    WATCHLIST_TH_MORE, WATCHLIST_US_MORE,
)
```

ถ้า import ไม่ได้ ระบบจะยังทำงานต่อโดยใช้ `SYMBOLS_CONFIG` ที่เขียนไว้ใน FXCON5 เท่านั้น

### 4.2 ส่วน 1: `SYMBOLS_CONFIG`

Dictionary ของ symbol แต่ละตัว รูปแบบ:

```python
"EURUSD": {
    "type": "forex",
    "direction": "BOTH",
    "data_source": "mt5",
},
"ADVANC.BK": {
    "type": "stock",
    "direction": "BUY_ONLY",
    "data_source": "yfinance",
},
```

| Field | ค่า | ความหมาย |
|---|---|---|
| `type` | `forex`, `stock`, `index`, `commodity`, `crypto` | ชนิดสินทรัพย์ |
| `direction` | `BOTH`, `BUY_ONLY`, `SELL_ONLY` | ทิศทางที่อนุญาต |
| `data_source` | `mt5`, `yfinance`, `synthetic` | แหล่งข้อมูล (ไม่แนะนำ synthetic) |
| `market` | `TH`, `US`, `JP`, `HK`, `KR`, `CN`, `UK`, `DE`, `FR`, `NL`, `CH`, `IN`, `FX`, `COMMODITY`, `CRYPTO`, `OTHER` | ตลาด (ใช้จัดกลุ่ม Dashboard) |
| `category` / `category_name` | เช่น `th_set50`, `us_momentum` | หมวดหมู่หุ้น |
| `name` | ชื่อย่อ | ใช้แสดงผล |

### 4.3 การรวมหุ้นจาก YfinanceImport.py

FXCON5 แบ่งหุ้นเป็น 4 หมวด:

| หมวด | Market | Direction |
|---|---|---|
| `th_set50` | TH | `BUY_ONLY` |
| `th_more` | TH | `BUY_ONLY` |
| `us_momentum` | US | `BOTH` |
| `us_more` | US | `BOTH` |

- symbol ที่มีอยู่แล้วจะถูกเติม metadata `market`/`category` โดยไม่ทับ type/direction/data_source เดิม
- หุ้นที่เพิ่มใหม่จะถูกเพิ่มเข้า `SYMBOLS_CONFIG` และ `CONFIG["symbols"]` อัตโนมัติ
- หลัง import FXCON5 มี **489 symbols** (ก่อน `FX5.py` merge `symbols_master.json`)
- เมื่อ `FX5.py` sync master DB จะเพิ่ม symbol อีกชุด (ปัจจุบันประมาณ 496 symbols)
- Dashboard จะกรอง symbol ที่ `data_source="mt5"` และโบรกเกอร์ไม่มีออก (yfinance ไม่ถูกกรองด้วย broker)

### 4.4 วิธีเพิ่ม symbol

เพิ่มใน `SYMBOLS_CONFIG`:

```python
"NEW.BK": {
    "type": "stock",
    "direction": "BUY_ONLY",
    "data_source": "yfinance",
    "name": "NEW",
},
```

ถ้าเป็นหุ้นไทย/US ที่อยู่ใน watchlist ให้เพิ่มใน `YfinanceImport.py` แทน แล้ว restart/import ใหม่

### 4.5 `GLOBAL_DIRECTION`

| ค่า | ความหมาย |
|---|---|
| `"PER_SYMBOL"` | ใช้ direction ของ symbol |
| `"BUY_ONLY"` | BUY เท่านั้น |
| `"SELL_ONLY"` | SELL เท่านั้น |
| `"BOTH"` | ทั้งสองทาง |

### 4.6 Helper Functions

#### `get_symbol_groups(symbols_config=None, allowed_symbols=None)`

คืนรายการกลุ่มตามตลาด → หมวดหมู่ → symbols:

```python
[
  {
    "market": "TH",
    "label": "หุ้นไทย (SET)",
    "categories": [
      {"id": "th_set50", "label": "หุ้นไทย SET50", "symbols": ["ADVANC.BK", ...]},
    ],
  },
]
```

Dashboard ใช้ฟังก์ชันนี้สร้าง dropdown แบบ `<optgroup>`

#### `get_symbol_group_summary(symbols_config=None)`

คืนสรุปจำนวน symbol ต่อตลาด/หมวด เช่น

```python
{"total": 489, "markets": [{"market": "TH", "count": 136, "categories": [...]}, ...]}
```

---

## 5. ค่าความเสี่ยงหลักของ FXCON5 (ค่าปัจจุบัน)

### 5.1 Money Management

| Key | ค่า | ความหมาย |
|---|---|---|
| `magic` | **654321** | EA identifier |
| `lot_size` | `0.01` | base volume fallback (ไม่ใช่ขนาดไม้จริงของ FX5_EA) |
| `max_lot` | **0.5** | เพดาน lot ต่อออเดอร์ Forex/Commodity |
| `crypto_max_lot` | **0.05** | เพดาน lot ต่อออเดอร์ Crypto |
| `stock_default_shares` | **100** (ค่าท้ายสุดใน dict) | จำนวนหุ้นเริ่มต้น |
| `index_default_contracts` | `1` | จำนวนสัญญาเริ่มต้น |
| `use_min_sl` | `True` | บังคับ SL ขั้นต่ำ |
| `use_risk_based_sizing` | `True` | ระบุโหมด risk-based (FX5_EA คำนวณ risk-based อยู่แล้ว) |
| `risk_per_trade` | **0.005** | เสี่ยง 0.5% ต่อไม้ |
| `risk_per_trade_xau` | **0.005** | ทองคำ 0.5% |
| `risk_per_trade_crypto` | **0.003** | Crypto 0.3% |
| `risk_base` | `"equity"` | ฐานคำนวณ risk |

> หมายเหตุ: ใน `CONFIG` มีคีย์ `stock_default_shares` และ `index_default_contracts` ซ้ำกันสองจุด ค่าที่มีผลจริงคือค่าที่ปรากฏท้ายสุด (`100` และ `1`)

### 5.2 Position Limits

| Key | ค่า | ความหมาย |
|---|---|---|
| `max_positions` | **5** | เปิดพร้อมกันสูงสุด |
| `max_positions_total` | **5** | เพดานรวม |
| `max_positions_per_symbol` | **1** | 1 symbol ต่อ 1 ไม้ |
| `max_positions_same_direction` | **2** | ไม้ทิศทางเดียวกันสูงสุด 2 (กัน correlated basket) |
| `pyramid` | **False** | ห้ามเปิดเพิ่ม symbol เดิม |

> `FX5_EA.PY` นับจำนวนไม้จาก `magic` ของตัวเองเท่านั้น

### 5.3 Spread, Timing และ Entry Quality

| Key | ค่า | ความหมาย |
|---|---|---|
| `max_spread` | `20000` | spread สูงสุด (points) |
| `max_spread_atr_ratio` | `20` | spread / ATR |
| `risk_reward` | **1.5** | RR ที่ใช้กำหนด TP |
| `max_rr` | **2.5** | เพดาน RR |
| `min_score` | `4` | legacy score ขั้นต่ำ |
| `trade_cooldown_sec` | `60` | cooldown ต่อ symbol |
| `signal_fresh_minutes` | `2.0` | freshness ของ signal |
| `session_filter` | `False` | เปิด/ปิด session filter |
| `min_confidence` | **50** | confidence ขั้นต่ำ (%) |

### 5.4 Session Filter

ถ้าเปิด `session_filter=True` จะเทรดเฉพาะ:

- London `07:00–16:00` UTC
- New York `12:00–21:00` UTC

### 5.5 SL/TP

| Key | ค่า | ความหมาย |
|---|---|---|
| `sl_atr_mult` | `1.5` | SL = ATR(M15) × 1.5 |
| `sl_atr_mult_crypto` | `2.0` | SL crypto กว้างขึ้น |
| `atr_period` | `14` | ATR period |
| `tp_atr_mult` | `2.0` | ใช้ในโหมด TP/engine บางตัว |
| `tp_mode` | `"FIXED"` | โหมด TP (compatibility) |
| `auto_switch_tp` | `True` | สลับ TP อัตโนมัติ (compatibility) |
| `max_tp_pct_forex` | `0.012` | เพดาน TP FX (ใช้ใน FX5.py) |
| `max_tp_pct_gold` | `0.04` | เพดาน TP ทอง |

### 5.6 Exit Management

| Key | ค่า | ความหมาย |
|---|---|---|
| `use_partial_profit` | **True** | ปิดครึ่งไม้ที่ RR 1 + ย้าย SL ไป breakeven |
| `trailing_activation_rr` | `1.5` | RR เริ่ม trailing |
| `trailing_atr_mult` | `2.0` | ระยะ trailing = ATR × 2.0 |
| `close_on_reversal` | `False` | ปิดไม้เมื่อ signal กลับทาง |
| `use_smc_trailing` | `False` | เปิด SMC trailing |
| `trailing_lookback` | `15` | lookback trailing |

Partial profit ของโค้ดล่าสุด:
- ใช้ `volume_min` ของ broker ในการตรวจว่าปิดครึ่งได้หรือไม่
- เก็บ `partial_done` ต่อ ticket เพื่อไม่ให้ปิดครึ่งซ้ำ

### 5.7 Higher-Timeframe Filter (FX5_EA)

| Key | ค่า | ความหมาย |
|---|---|---|
| `entry_htf_filter` | `True` | บังคับให้ไม้ใหม่ต้องสอดคล้อง trend TF ใหญ่ |
| `entry_htf_timeframe` | `"M15"` | TF ที่ใช้กรอง |
| `entry_htf_ema_fast` | `20` | EMA เร็ว |
| `entry_htf_ema_slow` | `50` | EMA ช้า |

เงื่อนไข:
- BUY ต้อง EMA20 > EMA50 และราคาปิด > EMA50
- SELL ต้อง EMA20 < EMA50 และราคาปิด < EMA50
- sideways หรือไม่พอข้อมูล → ข้ามสัญญาณ

---

## 6. Legacy / SMC / Candlestick

### 6.1 ค่าพื้นฐาน

| Key | ค่า |
|---|---|
| `use_legacy` | `True` |
| `legacy_weight` | `0.25` |
| `legacy_min_score` | `4` |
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

`fast_ma` / `slow_ma` / `ma_method` ถูกใช้ใน `FX5.add_indicators()` และส่งผลต่อ Legacy signal

### 6.2 SMC Weights

| Key | ค่า |
|---|---|
| `weight_bos` | `3` |
| `weight_choch` | `3` |
| `weight_sweep` | `2` |
| `weight_ob` | `3` |
| `weight_fvg` | `2` |
| `weight_trend` | `3` |
| `weight_candle` | `4` |

### 6.3 Requirement Flags (บังคับใน MPN SmartMoneyEA)

| Key | ค่า |
|---|---|
| `require_htf_bias` | `True` |
| `require_liquidity_sweep` | `False` |
| `require_bos_or_choch` | `False` (โหมดกลาง) |
| `require_ob_or_fvg` | `False` (โหมดกลาง) |
| `pinbar_strength_min` | `1.2` (ยังไม่บังคับในโค้ดปัจจุบัน) |
| `candle_patterns` | `["BullEng","BearEng","Hammer","Pierce","DarkC","MStar","EStar"]` (ยังไม่ใช้เป็น whitelist) |

### 6.4 การทำงานของ Legacy ใน EA

`FX5_EA.PY` ใช้ `get_legacy_signal()` เรียก `FX5.evaluate_bar()` กับข้อมูล M1:

- Legacy ตรงทางกับ MPN/External → boost confidence ตาม `legacy_weight`
- Legacy สวนทาง → ลด confidence ตาม `legacy_weight`
- Legacy เพียงลำพังไม่เปิดไม้ ต้องมีทิศทางจาก MPN/External ก่อน
- log จะแสดง `📊 Legacy: ...`

---

## 7. Engine ภายนอกและ AI

### 7.1 DiffEq

`use_diffeq=True`, `weight_diffeq=0.40`, `diffeq_confidence_min=25`

### 7.2 Quantum

`use_quantum=True`, `weight_quantum=0.40`, `quantum_confidence_min=25`

### 7.3 Technical

`use_technical=True`, `weight_technical=0.30`, `technical_confidence_min=25`, `technical_min_score=0.25`

### 7.4 Quantum All / OnChain

| Key | ค่า |
|---|---|
| `use_quantum_all` | `False` |
| `weight_quantum_all` | `0.10` |
| `quantum_all_confidence_min` | `40` |
| `use_onchain` | `True` |
| `weight_onchain` | `0.05` |
| `onchain_confidence_min` | `40` |

> น้ำหนัก engine ส่วนใหญ่ใช้ใน `FX5.py` combination ส่วน `FX5_EA.PY` ใช้ logic MPN + External + Legacy ของตัวเอง

### 7.5 AI Bridge

| Key | ค่า | ความหมาย |
|---|---|---|
| `fx5_ai_enabled` | `False` | ปิด AI → ใช้ rule ล้วน |
| `ai_min_score_to_call` | `60` | ขั้นต่ำ confidence ที่จะเรียก AI |
| `combine_threshold` | `0.30` | threshold รวม signal |
| `combine_mode` | `"WEIGHTED_AVERAGE"` | โหมดรวม |

เปิด AI ได้ด้วย:

- ตั้ง `fx5_ai_enabled=True` ใน config
- หรือ `FX5_AI_ENABLED=1` (env override)
- `FX5_AI_ENABLED=0` = ปิดบังคับ

### 7.6 Advanced Scanner / Math

- `use_advanced_scanner=True`, `scanner_mode="CONFLICT_RESOLVE"`, `scanner_weight=1.2`
- `use_math_enhance=True`, `weight_accel=2`, `weight_curvature=2`
- `use_kalman_trend=True`, `use_cycle_adaptive=True`

### 7.7 Most Active Scanner

| Key | ค่า |
|---|---|
| `use_most_active_scanner` | `True` |
| `most_active_rescan_hours` | `24` |
| `most_active_count` | `10` |
| `most_active_markets` | `["thai", "japan", "hk", "usa", "eu"]` |

ใช้กับ `FX5.py` / `most_active_scanner.py` ในการเติม symbol ที่ active เข้า `SYMBOLS_CONFIG`

---

## 8. Order Execution

| Key | ค่า |
|---|---|
| `enable_new_orders` | `True` |
| `delete_pending_on_start` | `False` |
| `use_market_orders` | `True` |
| `order_mode` | `"MARKET_ONLY"` |
| `pending_atr_buffer` | `0.3` |
| `pending_expire_minutes` | `60` |
| `bos_choch_lookback` | `5` |
| `manage_manual_orders` | `False` |
| `use_external_signals` | `True` |

---

## 9. Symbol Database และ `CONFIG["symbols"]`

### 9.1 `symbols_master.json`

| Key | ค่า | ความหมาย |
|---|---|---|
| `use_symbol_db` | `True` | merge master DB เข้า `SYMBOLS_CONFIG` |
| `symbol_db_verbose` | `True` | พิมพ์สรุปตอน sync |
| `symbol_db_path` | `""` | ค้นหาอัตโนมัติ |

`FX5.py` จะ merge symbol จาก master DB ที่ยังไม่มีใน FXCON5 โดยไม่ทับของเดิม

### 9.2 การ sync `CONFIG["symbols"]`

ตอนท้ายของ FXCON5 จะเติม symbol ทุกตัวจาก `SYMBOLS_CONFIG` เข้า `CONFIG["symbols"]` ถ้ายังไม่มี เพื่อให้ EA อ่านครบรวมถึงหุ้นจาก `YfinanceImport.py`

> หลัง `FX5.py` sync master DB จำนวน symbol อาจเพิ่มจาก 489 เป็นประมาณ 496

---

## 10. การใช้กับ Dashboard

Dashboard ฝั่ง FX5:

- URL: `http://localhost:9105/Dashboard.html`
- WebSocket: `ws://localhost:9106`
- config source: `FX5_DASH_CONFIG=FXCON5.py`
- dropdown จัดกลุ่มตามตลาดและหมวดหมู่หุ้นจาก `get_symbol_groups()`
- symbol ที่ `data_source="yfinance"` จะไม่ถูกกรองด้วย broker
- symbol `data_source="mt5"` ที่โบรกเกอร์ไม่มีจะถูกตัดออก

ตัวอย่างกลุ่ม:

```text
หุ้นไทย (SET) · หุ้นไทย SET50
หุ้นไทย (SET) · หุ้นไทยเพิ่มเติม
หุ้นสหรัฐอเมริกา (US) · หุ้นสหรัฐฯ โมเมนตัมสูง
หุ้นสหรัฐอเมริกา (US) · หุ้นสหรัฐฯ เพิ่มเติม
```

---

## 11. การเปิดพร้อมกับ MPN (magic 123456)

| รายการ | FXCON5 / FX5 | MPN_CONFIG / MPN |
|---|---|---|
| Magic | **654321** | **123456** |
| EA | `FX5_EA.PY` | `MPN_EA.py` |
| Config | `FXCON5.py` | `MPN_CONFIG.py` |
| HTTP Dashboard | `9105` | `9115` |
| Data WS | `9106` | `9116` |
| Command WS | `9182` | `9192` |
| Launcher | `FX5 System Launcher.bat` | `BlueSigma Installation.bat` |

เปิดพร้อมกันได้ แต่ความเสี่ยงรวมจะเพิ่มขึ้น ควรตรวจจำนวนไม้รวมทั้งสอง magic

---

## 12. ตรวจสอบค่าจริง

```powershell
cd "D:\PYWWW\vihokai_com_complete\ai_super_platform\fintechsky\FX Multi‑Market Bot – Version 3.0"
python -c "import FXCON5 as f; c=f.CONFIG; print('magic',c['magic']); print('symbols',len(f.SYMBOLS_CONFIG)); print('config_symbols',len(c['symbols'])); print('max_lot',c['max_lot']); print('max_positions',c['max_positions']); print('same_dir',c['max_positions_same_direction']); print('risk',c['risk_per_trade']); print('RR',c['risk_reward']); print('min_confidence',c['min_confidence']); print('partial',c['use_partial_profit']); print('pyramid',c['pyramid'])"
```

ตรวจกลุ่ม symbol:

```powershell
python -c "import FXCON5 as f; print(f.get_symbol_group_summary()['total']); [print(m['market'], m['label'], m['count']) for m in f.get_symbol_group_summary()['markets']]"
```

---

## 13. ปัญหาที่พบบ่อย

| อาการ | สาเหตุ | วิธีแก้ |
|---|---|---|
| `[WARN] โหลด YfinanceImport.py ไม่ได้` | ไฟล์หาย/ชื่อไม่ตรง | ตรวจไฟล์ `YfinanceImport.py` ในโฟลเดอร์เดียวกับ FXCON5 |
| symbol หายจาก Dashboard | `data_source="mt5"` และ broker ไม่มี symbol | ใช้ symbol ที่ broker รองรับ หรือเปลี่ยนเป็น yfinance ถ้าเป็นหุ้น |
| EA ไม่เปิดไม้ | `max_positions=5`, `max_positions_same_direction=2`, `entry_htf_filter`, `min_confidence=50` | ตรวจ log และสถานะพอร์ต |
| เปิดไม้เดิมซ้ำ | `pyramid=False` | ตั้งใจลดความเสี่ยง |
| ไม้ไม่ถูก partial | ใช้โค้ดเก่า/`volume_min` ไม่ผ่าน | ใช้โค้ดล่าสุดและ restart |
| Dashboard แสดงคนละ symbol กับ EA | Dashboard โหลด FXCON5 แต่ EA อาจโหลด MPN_CONFIG | ตรวจ `FX5_DASH_CONFIG` และ config source ใน log |
| Magic ชนกับ MPN | ใช้ 654321 กับ 123456 ซ้ำหรือไม่ | ตรวจ `magic` ของทั้งสอง EA |
| Symbol เข้าไม่ครบ | `use_symbol_db=False` หรือไฟล์ master หาย | ตรวจ `symbols_master.json` และ log sync |

---

## 14. Checklist ก่อนใช้งานจริง

- [ ] `magic=654321`
- [ ] `max_lot=0.5`, `risk_per_trade=0.005`, `risk_reward=1.5`
- [ ] `max_positions=5`, `max_positions_same_direction=2`, `pyramid=False`
- [ ] `min_confidence=50`
- [ ] `use_partial_profit=True`
- [ ] `entry_htf_filter=True` และค่า EMA ตรงกับแผน
- [ ] `YfinanceImport.py` อยู่ครบ
- [ ] `use_symbol_db=True` และ `symbols_master.json` มีอยู่
- [ ] เปิดด้วย `FX5 System Launcher.bat` และพอร์ต `9105/9106/9182`
- [ ] Dashboard เปิดได้และ symbol groups ถูกต้อง
- [ ] ไม่มี `magic` ซ้ำกับ `MPN_CONFIG.py`

---

## 15. หมายเหตุด้านความเสี่ยง

- การเพิ่ม symbol เยอะๆ ไม่ได้แปลว่าจะเปิดไม้เยอะ เพราะมี `max_positions` และ `max_positions_same_direction`
- `target` ของ TP ถูกปรับเป็น RR 1.5 เพื่อให้เหมาะกับสัญญาณ M1 มากขึ้น
- `use_partial_profit=True` ช่วยปิดครึ่งไม้ที่ 1R และย้าย SL ไป breakeven
- ถ้าเปิด FX5 และ MPN พร้อมกัน ให้เฝ้าระวัง exposure รวมและหลีกเลี่ยงการเปิดไม้ทิศทางเดียวกันพร้อมกันหลายคู่
- ควรทดสอบบน demo หรือ period สั้นก่อนใช้เงินจริง
