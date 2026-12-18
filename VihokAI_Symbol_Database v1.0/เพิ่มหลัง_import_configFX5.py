# FX5.py — เพิ่มหลัง import config
import json
from pathlib import Path

MASTER_DB = Path(__file__).parent / "backend/app/data/symbols_master.json"

def sync_symbols_from_master():
    """โหลด master database และ merge เข้า SYMBOLS_CONFIG"""
    if not MASTER_DB.exists():
        return
    master = json.loads(MASTER_DB.read_text(encoding="utf-8"))
    added = 0
    for mcode, mkt in master["markets"].items():
        for sym in mkt["symbols"]:
            code = sym["code"]
            if code in SYMBOLS_CONFIG:
                continue
            SYMBOLS_CONFIG[code] = {
                "type": sym["type"],
                "direction": sym.get("direction", "BOTH"),
                "data_source": sym.get("data_source",
                    "mt5" if mcode in ("FX", "COMMODITY", "CRYPTO") else "yfinance"),
            }
            added += 1
    print(f"✅ Synced {added} new symbols from master DB "
          f"(total: {len(SYMBOLS_CONFIG)})")