# FX Multi‑Market Bot — Version 1.0

[English](README.md) | **ไทย**

ระบบเทรดหลายตลาดสำหรับ Windows / MetaTrader 5 ประกอบด้วย 2 engine ที่เลือกใช้ได้:

- **FX5 Engine** (`FX5_EA.PY` + `FXCON5.py`) — magic **654321**
- **MPN / MarketPulse Nexus Engine** (`MPN_EA.py` + `MPN_CONFIG.py`) — magic **123456**

ทั้งสอง engine เปิดพร้อมกันได้ เพราะใช้ magic คนละค่า พอร์ตคนละชุด และ Dashboard คนละ instance

> **คำเตือนความเสี่ยง:** การเทรด Forex ทองคำ Crypto หุ้น และดัชนี มีความเสี่ยงสูงที่จะขาดทุน ซอฟต์แวร์นี้แจกจ่ายแบบ **as-is** เพื่อการศึกษาและงาน automation เท่านั้น **ไม่ใช่คำแนะนำทางการเงิน** ควรทดสอบกับบัญชี demo ก่อน และอย่าใช้เงินที่รับความเสี่ยงไม่ได้

---

## มีอะไรใหม่ใน 1.0.1

- ตัวสแกนแท่งเทียนเชื่อมกับ `fx-candlestick-system-v1` (`fx_candlestick`):
  42 classical patterns + sequence 3 แท่ง, reliability/confluence scoring,
  trend/volatility/volume filters, backtest และ null calibration
- `candlestick_scanner5.py` รองรับคอลัมน์ตัวพิมพ์เล็ก (`open/high/low/close`)
  และตัวพิมพ์ใหญ่ (แก้ปัญหาที่ `FX5.py` เรียกสแกนเนอร์แล้วตกไปใช้ fallback)
- `FX5_EA.PY` และ `MPN_EA.py` blend สัญญาณ candlestick
  (`use_candlestick_ea`, `candlestick_ea_weight`, `candlestick_min_reliability`)
- เพิ่ม `get_ea_candlestick_signal()`, JSON signal bridge
  (`publish_ea_signal` / `load_ea_signal`) และ `run_v1_pipeline()`

---

## คุณสมบัติ

- Symbol registry หลายตลาด: Forex, ทองคำ/Commodity, Crypto, หุ้นและดัชนี ไทย/US/JP/HK/EU/อินเดีย
- Trading Engine 2 ตัวแยก magic กัน
- Dashboard 2 instance จัดกลุ่ม symbol ตามตลาดและหมวดหมู่หุ้น
- ระบบควบคุมความเสี่ยง: risk ต่อไม้, เพดาน lot, จำนวนไม้สูงสุด, จำกัดทิศทางเดียวกัน, ไม่เปิดเพิ่มไม้ซ้ำ
- ตัวกรองเข้าไม้: confidence, trend TF ใหญ่ EMA (FX5), เงื่อนไข SMC แบบตั้งค่าได้ (BOS/CHOCH, OB/FVG, liquidity sweep)
- ระบบออกไม้: SL/TP ตาม ATR, partial profit ที่ 1R + breakeven, trailing/reversal แบบเลือกเปิดได้
- Legacy candlestick/SMC evaluator และการผสมน้ำหนัก engine
- Watchlist หุ้นจาก Yahoo Finance (`YfinanceImport.py`)
- AI Bridge (เลือกเปิดได้ ค่าเริ่มต้นปิด)
- Health check, Dashboard และ launcher

---

## สิ่งที่ต้องมี

- **Windows 10/11**
- **MetaTrader 5** และบัญชีที่ login ไว้
- **Python 3.10+** (พัฒนาและทดสอบบน Python 3.14)
- โบรกเกอร์ที่มี symbol ที่ต้องการเทรด

ติดตั้งไลบรารี:

```powershell
cd "FX Multi‑Market Bot – Version 1.0"
python -m pip install -r requirements.txt
```

`requirements_linux.txt` มีไว้สำหรับ component ที่ไม่ใช้ MT5 แต่การเทรดจริงต้องใช้ Windows และแพ็กเกจ `MetaTrader5`

---

## เริ่มใช้งานอย่างรวดเร็ว

### 1. ตั้งค่า MT5

คัดลอกไฟล์ตัวอย่างแล้วใส่ค่าของคุณเอง:

```powershell
Copy-Item mt5.env.example mt5.env
notepad mt5.env
```

หรือ

```powershell
Copy-Item mt5_config.example.json mt5_config.json
notepad mt5_config.json
```

ไฟล์เหล่านี้อยู่ใน `.gitignore` ห้าม commit ข้อมูล login จริง

### 2. ตั้งค่า AI API key (ถ้าต้องการ)

ค่าเริ่มต้น AI ปิดอยู่ ถ้าจะเปิด ให้สร้าง `ai.env`:

```env
VIHOKAI_API_KEY=your_key_here
```

แล้วตั้ง `fx5_pro_mode: True` และ `fx5_ai_enabled: True` ใน config ที่เกี่ยวข้อง

### 3. เปิดระบบ

**FX5 (magic 654321):**

```powershell
.\FX5 System Launcher.bat
```

- Dashboard: http://localhost:9105/Dashboard.html
- Data WebSocket: `ws://localhost:9106`
- Command WebSocket: `ws://localhost:9182`
- Control API: http://localhost:9010/status

**MPN / BlueSigma (magic 123456):**

```powershell
.\BlueSigma Installation.bat
```

- Dashboard: http://localhost:9115/Dashboard.html
- Data WebSocket: `ws://localhost:9116`
- Command WebSocket: `ws://localhost:9192`

### 4. ตรวจสอบก่อนใช้เงินจริง

```powershell
python -c "import FXCON5 as f; print(f.CONFIG['magic'], len(f.CONFIG['symbols']))"
python -c "import MPN_CONFIG as m; print(m.CONFIG['magic'], len(m.CONFIG['symbols']))"
```

หลังแก้ config ต้อง restart EA ทุกครั้ง

---

## การแยก 2 Instance

| รายการ | FX5 | MPN |
|---|---|---|
| EA | `FX5_EA.PY` | `MPN_EA.py` |
| Config | `FXCON5.py` | `MPN_CONFIG.py` |
| Magic | **654321** | **123456** |
| Launcher | `FX5 System Launcher.bat` | `BlueSigma Installation.bat` |
| HTTP | 9105 | 9115 |
| Data WS | 9106 | 9116 |
| Command WS | 9182 | 9192 |
| Dashboard config source | `FX5_DASH_CONFIG=FXCON5.py` | `FX5_DASH_CONFIG=MPN_CONFIG.py` |

ถ้าเปิดทั้งสอง engine พร้อมกัน ความเสี่ยงรวมจะเพิ่มเป็นสองเท่า แต่ละ engine นับจำนวนไม้จาก magic ของตัวเองเท่านั้น

---

## ค่าความเสี่ยงเริ่มต้น (Version 1.0)

| ค่า | ค่าเริ่มต้น |
|---|---|
| Risk ต่อไม้ | 0.5% ของ equity |
| Risk ต่อไม้ XAU | 0.5% |
| Risk ต่อไม้ Crypto | 0.3% (FX5) |
| เพดาน lot ต่อออเดอร์ | 0.5 |
| เพดาน lot Crypto | 0.05 (FX5) |
| จำนวนไม้สูงสุด | 5 |
| จำนวนไม้ต่อ symbol | 1 |
| จำนวนไม้ทิศทางเดียวกันสูงสุด | 2 |
| Pyramiding | ปิด |
| Confidence ขั้นต่ำ | 50% (โหมด Medium) |
| Weighted score thresholds | ±5 |
| Candle min reliability | Moderate |
| Risk/Reward | 1.5 |
| Partial profit | เปิด (ปิดครึ่งที่ 1R + breakeven) |
| Higher-timeframe filter (FX5) | M15 EMA20/EMA50 |

ค่าเหล่านี้เป็นค่าเริ่มต้นที่เน้นความปลอดภัย ไม่ได้การันตีกำไร ควรทบทวนก่อนใช้บัญชีจริง

---

## โครงสร้าง Repository

```text
FX Multi‑Market Bot – Version 1.0/
├─ FX5 System Launcher.bat        # launcher ฝั่ง FX5
├─ BlueSigma Installation.bat     # launcher ฝั่ง MPN
├─ FX5.py / FX5_EA.PY             # FX5 engine + library
├─ FXCON5.py                      # config ฝั่ง FX5
├─ MPN_EA.py                      # trading engine ฝั่ง MPN
├─ MPN.py                         # SmartMoneyEA / SMC engine
├─ MPN_CONFIG.py                  # config ฝั่ง MPN
├─ YfinanceImport.py              # watchlist หุ้นไทย/US
├─ dashboard_server_v5.py         # WebSocket dashboard server
├─ Dashboard.html                 # หน้า Dashboard
├─ fx5_control_server.py          # control API start/stop
├─ mt5_credentials.py             # helper เชื่อมต่อ MT5
├─ symbols_master.json            # symbol database หลายตลาด
├─ requirements.txt               # dependencies สำหรับ Windows
├─ requirements_linux.txt         # dependencies สำหรับ non-MT5
├─ mt5.env.example                # ตัวอย่างค่า MT5
├─ mt5_config.example.json        # ตัวอย่าง config MT5
├─ MANUAL_FXCON5.md               # คู่มือ FXCON5
├─ MANUAL_MPN_CONFIG.md           # คู่มือ MPN_CONFIG
├─ CONFIG_AUDIT_REPORT.md         # รายงานตรวจ config กับ EA
├─ analyze/                       # AI hub / worker / AI server
├─ Debugdiff/                     # Differential-equation research stack
├─ Quantum/                       # Quantum helper modules
└─ VihokAI_Symbol_Database v1.0/  # symbol database helper routes
```

---

## เอกสาร Config

- [คู่มือ FXCON5 (ไทย)](MANUAL_FXCON5.md)
- [คู่มือ MPN_CONFIG (ไทย)](MANUAL_MPN_CONFIG.md)
- [รายงานตรวจสอบ Config กับ EA (ไทย)](CONFIG_AUDIT_REPORT.md)

ข้อสำคัญจากรายงาน:

- `MPN_EA.py` เทรดเฉพาะ `CONFIG["symbols"]` (27 ตัว Forex/Gold) ส่วนหุ้น/ดัชนีใน `symbols_config` ใช้กับ Dashboard และ FX5
- ค่า Legacy candlestick/SMC ใน `MPN_CONFIG.py` **ไม่ถูกใช้ใน MPN_EA** แต่ยังเก็บไว้เพื่อ compatibility กับ FX5
- `use_risk_based_sizing` เป็นค่าข้อมูลในโค้ด EA ปัจจุบัน เพราะทั้งสอง EA คำนวณขนาดไม้จาก risk อยู่แล้ว
- `max_positions_total` และ `max_positions_per_symbol` ยังไม่ถูกอ่านโดย EA โดยตรง ตัวควบคุมจริงคือ `max_positions`, `pyramid` และ `max_positions_same_direction`

---

## ความปลอดภัย

ห้าม commit:

- `.env`, `ai.env`, `mt5.env`
- `mt5_config.json` หรือไฟล์ที่มีข้อมูล login MT5 จริง
- `bot_states/`, `DATA/`, logs และประวัติบัญชี

`.gitignore` ของ repo นี้ป้องกันไฟล์เหล่านี้ไว้แล้ว ถ้า secret หลุด ให้เปลี่ยน key/password ทันที

---

## ข้อจำกัดความรับผิด

โครงการนี้เป็นเครื่องมือ automation สำหรับการเทรด ไม่ได้สัญญาว่าจะมีกำไร สภาวะตลาด การ execute ของโบรกเกอร์ spread slippage และการเชื่อมต่อ อาจทำให้เกิดการขาดทุนได้ คุณต้องรับผิดชอบในการทดสอบ ติดตามผล และปฏิบัติตามกฎหมาย/กฎของโบรกเกอร์ที่เกี่ยวข้อง

**Version:** 1.0.1
