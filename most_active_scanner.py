# most_active_scanner.py — REALTIME "Most Active VALUE + VOLUME" stock scanner
# =====================================================================
# หน้าที่: ตรวจจับหุ้น Most Active รายวัน "แบบเรียลไทม์" แทนการยึดลิสต์คงที่ใน FXCON5
#   - VALUE  = มูลค่าซื้อขาย (turnover = ราคาปิดล่าสุด × ปริมาณ) สูงสุด Top N
#   - VOLUME = ปริมาณซื้อขาย (หุ้น) สูงสุด Top N
#   - แยกตลาด: ไทย (SET100) / ญี่ปุ่น (TSE) / ฮ่องกง (HKEX) / สหรัฐ (NASDAQ/NYSE) / ยุโรป
#   - เติมสัญลักษณ์ที่ตรวจจับได้เข้า SYMBOLS_CONFIG แบบ merge (ไม่ลบของเดิม)
#   - เขียน state JSON ไว้ที่ bot_states/ ให้ AI_EA / dashboard อ่านต่อ
#
# แหล่งข้อมูล: Yahoo chart API (User-Agent แบบ browser — ผ่านการทดสอบแล้ว
#   เหมือนที่ fintechsky/backend/app/fx5/data.py ใช้)
# ใช้ stdlib เท่านั้น (urllib + concurrent.futures) — ไม่ต้องติดตั้งอะไรเพิ่ม
#
# การตั้งค่า (อ่านจาก CONFIG / FXCON5.py — มี default ครบ ใช้กับ config เก่าได้):
#   use_most_active_scanner : bool   เปิด/ปิดระบบ
#   most_active_rescan_hours: int    สแกนใหม่ทุกกี่ชั่วโมง (default 24)
#   most_active_count       : int    Top N ตามมูลค่า + Top N ตามปริมาณ (default 10)
#   most_active_markets     : list   ตลาดที่สแกน (default ครบ 5 ตลาด)
# =====================================================================
from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

UA = (
    "Mozilla/5.0 (Windows NT 10.0;Win64;x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
REQ_TIMEOUT = 10
MAX_WORKERS = 8

# ตลาด -> ส่วนท้ายสัญลักษณ์ (usa = ไม่มี suffix, ห้ามขึ้นต้น ^)
MARKET_SUFFIXES: List[Tuple[str, Tuple[str, ...]]] = [
    ("thai", (".BK",)),
    ("japan", (".T",)),
    ("hk", (".HK",)),
    ("eu", (".DE", ".PA", ".AS", ".SW", ".L")),
]
# ทิศทางการเทรดเริ่มต้นของหุ้นที่สแกนเจอ (หุ้นไทย Long Only ตามนโยบาย FXCON5)
MARKET_DIRECTION = {"thai": "BUY_ONLY"}


def _market_of(symbol: str) -> Optional[str]:
    """จำแนกตลาดจากสัญลักษณ์ (ตัดดัชนีที่ขึ้นต้น ^ ออก)"""
    if symbol.startswith("^"):
        return None
    for market, suffixes in MARKET_SUFFIXES:
        if symbol.endswith(suffixes):
            return market
    if re.fullmatch(r"[A-Z0-9.\-]+", symbol):  # USA: AAPL, MSFT, BRK.B
        return "usa"
    return None


def _http_json(url: str) -> Any:
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=REQ_TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _quote_one(symbol: str) -> Optional[Dict[str, float]]:
    """ดึงราคา/ปริมาณย้อนหลัง ~1 เดือน (รายวัน) ของ 1 สัญลักษณ์ → แท่งล่าสุด + แท่งก่อน"""
    url = (
        "https://query2.finance.yahoo.com/v8/finance/chart/"
        f"{urllib.parse.quote(symbol)}?interval=1d&range=1mo"
    )
    try:
        d = _http_json(url)
        res = d["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        closes = [c for c in (q.get("close") or []) if isinstance(c, (int, float))]
        vols = [v for v in (q.get("volume") or []) if isinstance(v, (int, float))]
        if not closes or not vols:
            return None
        close = float(closes[-1])
        prev_close = float(closes[-2]) if len(closes) >= 2 else close
        return {
            "close": close,
            "prev_close": prev_close,
            "volume": float(vols[-1]),
            "turnover": close * float(vols[-1]),  # มูลค่าซื้อขาย (สกุลเงินท้องถิ่น)
        }
    except Exception:
        return None


def fetch_daily_quotes(symbols: List[str]) -> Dict[str, Dict[str, float]]:
    """ดึง quote หลายสัญลักษณ์พร้อมกัน (thread pool) — คืนเฉพาะตัวที่สำเร็จ"""
    out: Dict[str, Dict[str, float]] = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(_quote_one, s): s for s in symbols}
        for fut in as_completed(futs):
            sym = futs[fut]
            try:
                r = fut.result()
            except Exception:
                r = None
            if r:
                out[sym] = r
    return out


def rank_most_active(
    quotes: Dict[str, Dict[str, float]], count: int
) -> Dict[str, Dict[str, List[Tuple[str, float]]]]:
    """จัดอันดับ Top N ต่อตลาด: by_value (turnover) + by_volume"""
    by_market: Dict[str, Dict[str, List[Tuple[str, float]]]] = {}
    for sym, q in quotes.items():
        m = _market_of(sym)
        if not m:
            continue
        slot = by_market.setdefault(m, {"by_value": [], "by_volume": []})
        slot["by_value"].append((sym, q["turnover"]))
        slot["by_volume"].append((sym, q["volume"]))
    for m, slot in by_market.items():
        slot["by_value"] = sorted(slot["by_value"], key=lambda x: x[1], reverse=True)[:count]
        slot["by_volume"] = sorted(slot["by_volume"], key=lambda x: x[1], reverse=True)[:count]
    return by_market


def _state_file() -> Path:
    state_dir = Path(__file__).parent / "bot_states"
    state_dir.mkdir(parents=True, exist_ok=True)
    return state_dir / "most_active_state.json"


def _load_state() -> Dict[str, Any]:
    try:
        with open(_state_file(), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_state(state: Dict[str, Any]) -> None:
    try:
        with open(_state_file(), "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def scan_and_apply(
    symbols_config: Dict[str, Dict[str, Any]],
    config: Dict[str, Any],
    magic: Optional[int] = None,
) -> List[str]:
    """
    หัวใจของระบบ: สแกน Most Active VALUE + VOLUME แล้วเติมเข้า SYMBOLS_CONFIG
    คืนลิสต์สัญลักษณ์ "ใหม่" ที่เพิ่งถูกเติมรอบนี้ (merge — ไม่ลบของเดิมเด็ดขาด)
    ถ้า upstream ล่ม → re-apply ลิสต์ล่าสุดจาก state แทน (บอทไม่หยุดทำงาน)
    """
    markets = config.get("most_active_markets") or ["thai", "japan", "hk", "usa", "eu"]
    count = int(config.get("most_active_count", 10) or 10)
    debug = bool(config.get("debug", False))

    pools: Dict[str, List[str]] = {m: [] for m in markets}
    for sym in symbols_config:
        m = _market_of(sym)
        if m in pools:
            pools[m].append(sym)

    all_syms = [s for pool in pools.values() for s in pool]
    quotes = fetch_daily_quotes(all_syms)

    if not quotes:
        prev = _load_state()
        reapply: List[str] = []
        for m, syms in (prev.get("by_market") or {}).items():
            for sym in syms:
                if sym not in symbols_config:
                    symbols_config[sym] = {
                        "type": "stock",
                        "direction": MARKET_DIRECTION.get(m, "BOTH"),
                        "data_source": "yfinance",
                    }
                    reapply.append(sym)
        print(f"⚠️ Most Active scanner: upstream ล่ม — re-apply ลิสต์เดิม {len(reapply)} ตัว")
        return reapply

    ranked = rank_most_active(quotes, count)
    picked_by_market: Dict[str, List[str]] = {}
    applied: List[str] = []
    for m, slot in ranked.items():
        merged: List[str] = []
        for sym, _ in slot["by_value"] + slot["by_volume"]:
            if sym not in merged:
                merged.append(sym)
        picked_by_market[m] = merged
        for sym in merged:
            if sym not in symbols_config:
                symbols_config[sym] = {
                    "type": "stock",
                    "direction": MARKET_DIRECTION.get(m, "BOTH"),
                    "data_source": "yfinance",
                }
                applied.append(sym)

    _save_state(
        {
            "updated": datetime.now(timezone.utc).isoformat(),
            "magic": magic,
            "mode": "Most Active VALUE + VOLUME",
            "count_per_list": count,
            "by_market": picked_by_market,
            "by_value": {m: [s for s, _ in slot["by_value"]] for m, slot in ranked.items()},
            "by_volume": {m: [s for s, _ in slot["by_volume"]] for m, slot in ranked.items()},
            "new_applied": applied,
        }
    )

    if debug:
        print(f"🎯 Most Active scanner — mode: VALUE+VOLUME, Top {count}/ลิสต์")
        for m, syms in picked_by_market.items():
            print(f"   {m:6s}: {', '.join(syms)}")
        print(f"   เติมใหม่ {len(applied)} ตัว → รวมทั้งหมด {len(symbols_config)} symbols")
    return applied


def refresh_most_active(
    symbols_config: Dict[str, Dict[str, Any]],
    config: Dict[str, Any],
    magic: Optional[int] = None,
) -> List[str]:
    """ชื่อเรียกจาก FX5.py (alias ของ scan_and_apply)"""
    return scan_and_apply(symbols_config, config, magic)


def is_due(last_scan_ts: float, config: Dict[str, Any], now: Optional[float] = None) -> bool:
    """เช็คแบบเบา ๆ ว่าถึงเวลาสแกนใหม่หรือยัง (ใช้ใน main loop)"""
    hours = float(config.get("most_active_rescan_hours", 24) or 24)
    return (now or time.time()) - last_scan_ts >= hours * 3600.0


if __name__ == "__main__":
    # ทดสอบยืนยันเดี่ยว: โหลด FXCON5 ในโฟลเดอร์เดียวกันแล้วสแกนจริง 1 รอบ
    import sys

    from importlib.machinery import SourceFileLoader
    from importlib.util import module_from_spec, spec_from_loader

    fxcon5_path = Path(__file__).parent / "FXCON5.py"
    loader = SourceFileLoader("fxcon5_selftest", str(fxcon5_path))
    spec = spec_from_loader("fxcon5_selftest", loader)
    mod = module_from_spec(spec)
    loader.exec_module(mod)

    t0 = time.time()
    new_syms = scan_and_apply(mod.SYMBOLS_CONFIG, mod.CONFIG, mod.CONFIG.get("magic"))
    dt = time.time() - t0
    print(f"\n⏱ ใช้เวลา {dt:.1f}s — เติมใหม่ {len(new_syms)} ตัว")
    print(f"📄 state: {_state_file()}")
    sys.exit(0)
