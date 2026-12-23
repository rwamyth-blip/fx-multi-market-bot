# fx-candlestick-system

Unified candlestick system: detection (classical 40+ registry + sequence), features (ATR/BodyRatio/USR/LSR), reliability + confluence scoring, trend/volatility/volume filters, backtest (next_open, commission, slippage), and candlebench-style null calibration.

## Run
```bash
pip install -e .
fx-candlestick scan data/samples/EURUSD_sample.csv
fx-candlestick backtest data/samples/AAPL_sample.csv --filters
pytest -q
```
Optional: `pip install -e .[data,dashboard]`

> Edge-proof system, not a profit guarantee. Validate against random entry before trusting any signal.

---

## เชื่อมกับระบบ Trade EA (FX5_EA.PY / MPN_EA.py)

ไฟล์ `candlestick_scanner5.py` ที่อยู่โฟลเดอร์หลักถูกปรับให้ทำงานร่วมกับแพ็กเกจนี้แล้ว:

- นำเข้า `fx_candlestick` อัตโนมัติจาก `fx-candlestick-system-v1/src`
  (ถ้าไม่พบจะถอยกลับไปใช้ตัวสแกนแบบเดิมได้ตามปกติ)
- `scan_candlestick_patterns()` ยังคืนคอลัมน์เดิม (`Pattern_Signal`,
  `Pattern_Trend`, `Pattern_Type`, `Pattern_Reliability`) และเพิ่ม
  `Pattern_Score` / `Pattern_Reliability_Score` (0–100) จาก v1
- ระบบ v1 (42 classical + sequence `Seq_GGR/RRG/GRG/RGR`) ถูกรวมเข้ากับ
  ชุด pattern เดิมของ `candlestick_scanner5.py` โดยแมปชื่อให้ตรงกัน
- `get_ea_candlestick_signal(df, ...)` คืนสัญญาณสำหรับ EA:

```python
from candlestick_scanner5 import get_ea_candlestick_signal

signal = get_ea_candlestick_signal(df_m1, symbol="EURUSD", magic=654321)
# {'signal': 1/-1/0, 'confidence': 0-100, 'decision': 'BUY'/'SELL'/'HOLD',
#  'pattern': 'Engulfing Bullish', 'patterns': [...],
#  'reliability': 'Moderate', 'reliability_score': 63.0,
#  'confluence': 75.0, 'engine': 'fx_candlestick_v1', ...}
```

- ค่า `confidence` = 0.55 × reliability (v1 prior) + 0.45 × confluence
  (EMA20/EMA50, RSI, volume) + โบนัสเมื่อมี pattern ทิศทางเดียวกันหลายตัว
- ใช้แท่งที่ปิดแล้ว (ตัดแท่งล่าสุดที่ยังไม่ปิดด้วย `drop_last=True`)
- `use_filters=True` จะใช้ trend / volatility / volume filter ของ v1
- `run_v1_pipeline(csv_path, use_filters=False)` รัน pipeline เต็มของ v1
  (scan + backtest + null calibration) สำหรับงานวิจัย/ทดสอบย้อนหลัง

### การต่อเข้ากับ EA

ทั้ง `FX5_EA.PY` และ `MPN_EA.py` เรียก `get_ea_candlestick_signal()` ทุกครั้งที่สแกน
แล้ว blend คะแนนแบบเดียวกับ legacy (ทิศทางตรงกัน = เพิ่มความมั่นใจ,
ขัดกัน = ลดความมั่นใจ) โดย candlestick เพียงอย่างเดียว **ไม่เปิดออเดอร์เอง**
ต้องมีทิศทางจาก MPN/External ก่อน ตั้งค่าได้ใน `FXCON5.py` และ `MPN_CONFIG.py`:

| Key | Default | Meaning |
|---|---|---|
| `use_candlestick_ea` | `True` | เปิด/ปิดการอ่านสัญญาณ candlestick ใน EA |
| `candlestick_ea_weight` | `0.25` | น้ำหนัก agree/penalty |
| `candlestick_min_reliability` | `"Low"` | Low / Low/Moderate / Moderate / High |
| `candlestick_use_filters` | `False` | ใช้ v1 trend/volatility/volume filter |
| `use_candlestick_signal_file` | `False` | True = อ่านสัญญาณจากไฟล์ก่อนสแกนสด |

### ส่งสัญญาณข้ามโปรเซส (JSON bridge)

```python
from candlestick_scanner5 import get_ea_candlestick_signal, publish_ea_signal, load_ea_signal

publish_ea_signal(get_ea_candlestick_signal(df_m1, symbol="EURUSD", magic=654321))
signal = load_ea_signal("EURUSD", 654321, max_age_sec=180)   # None ถ้าไฟล์เก่า/ไม่มี
```

ไฟล์ถูกเขียนแบบ atomic ไปที่ `bot_states/candlestick_signals/<SYMBOL>_<MAGIC>.json`
และถูกเก็บไว้ 180 วินาทีก่อนถูกมองว่าเก่า
