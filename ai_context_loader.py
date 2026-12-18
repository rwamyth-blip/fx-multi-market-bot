# ai_context_loader.py
# โหลด source code + runtime data จาก MPN.py, MPN_CONFIG.py, MPN_EA.py
# เพื่อป้อนให้ AI วิเคราะห์

import os
import json
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
BASE_DIR = Path(__file__).parent
CACHE_DIR = BASE_DIR / ".ai_cache"
CACHE_DIR.mkdir(exist_ok=True)

# ไฟล์ที่จะให้ AI อ่าน (source code)
SOURCE_FILES = {
    "MPN": BASE_DIR / "MPN.py",
    "MPN_CONFIG": BASE_DIR / "MPN_CONFIG.py",
    "MPN_EA": BASE_DIR / "MPN_EA.py",
}

# จำกัดขนาดเพื่อไม่ให้ prompt ยาวเกิน
MAX_FILE_CHARS = 8000       # ต่อไฟล์
MAX_TOTAL_CHARS = 20000     # รวมทุกไฟล์


# ------------------------------------------------------------
# Source code loader (พร้อม cache ตาม hash)
# ------------------------------------------------------------
def _file_hash(path: Path) -> str:
    try:
        return hashlib.md5(path.read_bytes()).hexdigest()[:12]
    except Exception:
        return "unknown"


def load_source_code(trim: bool = True) -> Dict[str, Any]:
    """
    โหลด source code ของแต่ละไฟล์
    - ถ้าไฟล์ใหญ่เกิน MAX_FILE_CHARS ให้ตัดเหลือเฉพาะส่วนสำคัญ (class/def)
    - cache ตาม hash ของไฟล์
    """
    result = {}
    total = 0
    for key, path in SOURCE_FILES.items():
        if not path.exists():
            result[key] = {"error": f"file not found: {path.name}"}
            continue

        try:
            raw = path.read_text(encoding="utf-8")
        except Exception as e:
            result[key] = {"error": f"read error: {e}"}
            continue

        # ตัด comment + docstring ยาว ๆ ออกถ้า trim=True
        if trim and len(raw) > MAX_FILE_CHARS:
            raw = _trim_source(raw, MAX_FILE_CHARS)

        # ถ้ารวมเกิน budget → ตัดต่อ
        remaining = MAX_TOTAL_CHARS - total
        if remaining <= 0:
            result[key] = {"error": "budget exceeded"}
            continue
        if len(raw) > remaining:
            raw = raw[:remaining] + "\n# ... (truncated)"

        total += len(raw)
        result[key] = {
            "path": str(path.name),
            "hash": _file_hash(path),
            "size": len(raw),
            "content": raw,
        }

    return result


def _trim_source(src: str, limit: int) -> str:
    """ตัด source ให้เหลือ class/def signatures สำคัญ"""
    lines = src.splitlines()
    out = []
    in_block = False
    for line in lines:
        stripped = line.strip()
        # เก็บ import + class + def signature
        if stripped.startswith(("import ", "from ", "class ", "def ", "@")):
            in_block = True
            out.append(line)
        elif in_block and (line.startswith("    ") or line.startswith("\t") or not stripped):
            # เก็บเฉพาะบรรทัดแรกของ block (signature) ไม่เอาตัว body ยาว ๆ
            if len(out) < 400:
                out.append(line[:120])
        else:
            in_block = False
        if sum(len(x) for x in out) > limit:
            break

    return "\n".join(out[:500])


# ------------------------------------------------------------
# Runtime snapshot จาก MPN_CONFIG + MPN (SmartMoneyEA)
# ------------------------------------------------------------
def load_config_snapshot() -> Dict[str, Any]:
    """โหลด CONFIG ที่ใช้งานจริง (เฉพาะ key สำคัญ)"""
    try:
        from MPN_CONFIG import CONFIG, SCORING_CONFIG
    except Exception as e:
        return {"error": f"cannot import MPN_CONFIG: {e}"}

    # เลือกเฉพาะ key ที่ AI ควรรู้
    keep_keys = [
        "symbols", "magic", "lot_size", "risk_per_trade", "risk_per_trade_xau",
        "risk_base", "atr_period", "sl_atr_mult", "tp_atr_mult", "risk_reward",
        "max_positions", "pyramid", "trade_cooldown_sec", "min_confidence",
        "session_filter", "use_external_signals", "use_partial_profit",
        "use_smc_trailing", "close_on_reversal", "manage_manual_orders",
        "weighted_buy_threshold", "weighted_sell_threshold",
        "enable_dynamic_weights", "use_candle_confirmation",
        "use_diffeq", "use_quantum", "use_technical",
        "combine_threshold", "combine_mode",
    ]
    snapshot = {k: CONFIG.get(k) for k in keep_keys if k in CONFIG}
    snapshot["_scoring_weights"] = {
        k: v.get("weight") for k, v in SCORING_CONFIG.items() if v.get("enabled")
    }
    return snapshot


# ------------------------------------------------------------
# Runtime snapshot จาก MPN.py (SmartMoneyEA.analyze)
# ------------------------------------------------------------
def load_mpn_analysis_snapshot(df, config: Optional[Dict] = None) -> Dict[str, Any]:
    """
    รัน SmartMoneyEA.analyze(df) แล้วคืนเฉพาะผลลัพธ์ที่ AI ควรเห็น
    (ไม่ส่ง DataFrame ทั้งก้อน)
    """
    try:
        from MPN import SmartMoneyEA
    except Exception as e:
        return {"error": f"cannot import MPN: {e}"}

    if config is None:
        config = load_config_snapshot()

    try:
        ea = SmartMoneyEA(config)
        res = ea.analyze(df)
    except Exception as e:
        return {"error": f"analyze failed: {e}"}

    # เก็บเฉพาะผลลัพธ์ ไม่เอา DataFrame
    return {
        "signal": res.get("signal"),
        "confidence": res.get("confidence"),
        "stop_loss": res.get("stop_loss"),
        "take_profit": res.get("take_profit"),
        "htf_trend": res.get("htf_trend"),
        "rsi": res.get("rsi"),
        "adx": res.get("adx"),
        "session": res.get("session"),
        "pattern": res.get("pattern"),
        "weighted_score": res.get("weighted_score"),
        "weighted_signal": res.get("weighted_signal"),
        "candle_signal": res.get("candle_signal"),
        "candle_confidence": res.get("candle_confidence"),
        "reasons": (res.get("reasons") or [])[:15],
    }


# ------------------------------------------------------------
# Aggregate payload สำหรับ AI
# ------------------------------------------------------------
def build_ai_payload(
    df=None,
    symbol: str = "",
    direction: str = "",
    indicators: Optional[Dict] = None,
    include_source: bool = True,
    INCLUDE_SOURCE_DEFAULT = False   # ← เปลี่ยน default
) -> Dict[str, Any]:
    """
    สร้าง payload ครบสำหรับส่งให้ AI:
    {
        "meta": {...},
        "source": {MPN, MPN_CONFIG, MPN_EA},   # source code
        "config": {...},                        # runtime config
        "mpn_analysis": {...},                  # ผลจาก SmartMoneyEA
        "market": {symbol, direction, indicators}
    }
    """
    payload = {
        "meta": {
            "timestamp": datetime.now().isoformat(),
            "version": "ai_context_bridge.v1",
        },
        "config": load_config_snapshot(),
        "market": {
            "symbol": symbol,
            "direction": direction,
            "indicators": indicators or {},
        },
    }

    if include_source:
        payload["source"] = load_source_code()

    if df is not None:
        payload["mpn_analysis"] = load_mpn_analysis_snapshot(df, payload["config"])

    return payload


# ------------------------------------------------------------
# Self-test
# ------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("AI Context Loader — self test")
    print("=" * 60)

    src = load_source_code()
    for k, v in src.items():
        if "error" in v:
            print(f"  ❌ {k}: {v['error']}")
        else:
            print(f"  ✅ {k}: {v['size']} chars (hash={v['hash']})")

    print("\nCONFIG snapshot keys:", len(load_config_snapshot()))
    print("=" * 60)