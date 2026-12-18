# ai_bridge.py
# ส่ง AI payload (จาก ai_context_loader) ไปยัง endpoint และรับคำตอบ

import json
import os
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, Optional

# คอนโซล Windows ภาษาไทย (cp874) เข้ารหัส emoji/อักษรบางตัวไม่ได้ →
# print() โยน UnicodeEncodeError กลาง call_ai; บังคับ stdout/stderr เป็น UTF-8 แบบ replace
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _load_env_file() -> None:
    """โหลดค่า KEY=VALUE จาก ai.env / .env ในโฟลเดอร์โปรเจกต์ (ไม่ทับ env ที่มีอยู่).
    ช่วยให้รัน python ตรง ๆ โดยไม่ต้องผ่าน .bat ที่ set key ไว้"""
    for name in ("ai.env", ".env"):
        path = Path(__file__).with_name(name)
        if not path.is_file():
            continue
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        except OSError:
            pass


_load_env_file()

# ------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------
# Production: vihokai-siri Worker (/analyze = 3 โมเดลโหวต + D1 log) — ต้องมี Bearer key
# Rollback local: "http://127.0.0.1:8080/analyze" (local_ai_server.py)
AI_ENDPOINT = os.environ.get("MPN_AI_ENDPOINT", "https://vihokai-siri.rwamyth.workers.dev/analyze")
AI_API_KEY = os.environ.get("VIHOKAI_API_KEY", "")  # sk-thai-xxx (KV API_KEYS)
# 3 โมเดลโหวตขนานใช้เวลา ~8-15s; log เคยเห็น 29.2s ซึ่งชน timeout เดิม 30s
AI_TIMEOUT = float(os.environ.get("MPN_AI_TIMEOUT", "20"))
AI_DEBUG = True

# Circuit breaker (ตั้งผ่าน env ได้)
_BREAKER_FAILS = int(os.environ.get("MPN_AI_BREAKER_FAILS", "3"))
_BREAKER_COOLDOWN = float(os.environ.get("MPN_AI_BREAKER_COOLDOWN", "300"))

# cache payload → response (TTL 180s — สัญญาณเดิมใน 3 นาทีไม่ต้องเสีย call, key ไม่มี timestamp อยู่แล้ว)
_cache: Dict[str, Dict[str, Any]] = {}
_cache_ttl = 180


def _cache_key(payload: Dict[str, Any]) -> str:
    """hash จากส่วนที่เปลี่ยนบ่อย (symbol/direction/indicators)"""
    m = payload.get("market", {})
    ind = m.get("indicators", {})
    return f"{m.get('symbol')}:{m.get('direction')}:{ind.get('rsi', 0):.1f}:{ind.get('macd', 0):.5f}"


def _get_cache(key: str) -> Optional[Dict[str, Any]]:
    e = _cache.get(key)
    if e and time.time() - e["_t"] < _cache_ttl:
        return e
    return None


def _set_cache(key: str, val: Dict[str, Any]):
    val["_t"] = time.time()
    _cache[key] = val


# ------------------------------------------------------------
# numpy → native Python (np.int64/np.float64 จาก DataFrame ของ EA
# ทำ json.dumps พัง: "Object of type int64 is not JSON serializable")
# ------------------------------------------------------------
def _json_default(o):
    if hasattr(o, "item"):
        try:
            return o.item()
        except Exception:
            pass
    if isinstance(o, (bytes, bytearray)):
        return o.decode("utf-8", "ignore")
    return str(o)


# ------------------------------------------------------------
# สวิตช์เปิด/ปิด AI (ผู้ใช้ตั้งเอง)
# ------------------------------------------------------------
def _flag(name: str, env_name: str) -> bool:
    """อ่านค่าบูลีนแบบเดียวกันทั้งโปรเจกต์: env → CONFIG (MPN_CONFIG/FXCON5) → default False"""
    env = os.environ.get(env_name, "").strip().lower()
    if env in ("1", "true", "yes", "on"):
        return True
    if env in ("0", "false", "no", "off"):
        return False
    for mod in ("MPN_CONFIG", "FXCON5"):
        try:
            cfg = __import__(mod).CONFIG
        except Exception:
            continue
        if name in cfg:
            return bool(cfg[name])
    return False


def pro_mode() -> bool:
    """โหมด Pro ของ Fintechsky — ค่าเริ่มต้น = ปิด

    เปิด: ตั้ง "fx5_pro_mode": True ใน MPN_CONFIG.py หรือ env FX5_PRO_MODE=1
    """
    return _flag("fx5_pro_mode", "FX5_PRO_MODE")


def ai_enabled() -> bool:
    """AI ทำงานเฉพาะเมื่อ "เปิดโหมด Pro" และ "เปิดสวิตช์ AI" พร้อมกันเท่านั้น

    ค่าเริ่มต้น = ปิดทั้งคู่ → สัญญาณทั้งหมดมาจาก Python (rule) ล้วน ไม่มีค่าใช้จ่าย AI
      1) fx5_pro_mode / FX5_PRO_MODE   (ปุ่มโหมด Pro)
      2) fx5_ai_enabled / FX5_AI_ENABLED  (สวิตช์ AI เปิดได้เฉพาะในโหมด Pro)
    """
    if not _flag("fx5_ai_enabled", "FX5_AI_ENABLED"):
        return False
    return pro_mode()


def ai_disabled_reason() -> str:
    """เหตุผลที่ AI ไม่ทำงาน — ใช้ใส่ในผลลัพธ์เพื่อให้ log อ่านรู้เรื่อง"""
    if not pro_mode():
        return "AI ต้องเปิดโหมด Pro ก่อน (fx5_pro_mode / FX5_PRO_MODE=1)"
    if not _flag("fx5_ai_enabled", "FX5_AI_ENABLED"):
        return "สวิตช์ AI ปิดอยู่ (fx5_ai_enabled / FX5_AI_ENABLED=1)"
    return ""


# ------------------------------------------------------------
# Circuit breaker: endpoint ที่ช้าหรือล่มไม่ควรทำให้ loop ค้าง 30 วิ/symbol
# (log เคยแสดง AI ใช้ 29.2 วิ/symbol → 28 symbols = เกือบ 14 นาทีต่อรอบ)
# ------------------------------------------------------------
_breaker_state = {"fails": 0, "until": 0.0, "logged": False}


def _breaker_open() -> bool:
    return time.time() < _breaker_state["until"]


def _breaker_fail() -> None:
    _breaker_state["fails"] += 1
    if _breaker_state["fails"] >= _BREAKER_FAILS:
        _breaker_state["until"] = time.time() + _BREAKER_COOLDOWN
        if not _breaker_state["logged"]:
            print(f"   🔌 AI circuit open for {_BREAKER_COOLDOWN:.0f}s after "
                  f"{_breaker_state['fails']} consecutive failures — ใช้ rule (Python) แทน")
            _breaker_state["logged"] = True


def _breaker_ok() -> None:
    _breaker_state["fails"] = 0
    _breaker_state["until"] = 0.0
    _breaker_state["logged"] = False


# ------------------------------------------------------------
# Main API
# ------------------------------------------------------------
def call_ai(payload: Dict[str, Any], use_cache: bool = True) -> Dict[str, Any]:
    """
    ส่ง payload ไป AI และคืนผลลัพธ์:
    {
        "action": "BUY"|"SELL"|"NEUTRAL",
        "confidence": 0.0-1.0,
        "reasoning": "...",
        "risk_flags": [...],       # optional
        "ok": True/False,
        "error": None|str,
        "latency_ms": float,
    }
    """
    # 🚦 สวิตช์ปิด (ค่าเริ่มต้น) → ไม่ยิง AI เลย ประหยัดค่าใช้จ่าย และสัญญาณยังเป็นของ Python ล้วน
    #    merge_with_signal() เห็น ok=False จะคง decision/confidence ของ rule ไว้
    if not ai_enabled():
        return {
            "action": "NEUTRAL",
            "confidence": 0.0,
            "reasoning": f"AI ปิด — {ai_disabled_reason() or 'ใช้ rule (Python) ล้วน'}",
            "ok": False,
            "error": None,
            "disabled": True,
            "latency_ms": 0.0,
        }

    if _breaker_open():
        return {
            "action": "NEUTRAL",
            "confidence": 0.0,
            "reasoning": "AI circuit open — ใช้ rule (Python) แทน",
            "ok": False,
            "error": "circuit-open",
            "latency_ms": 0.0,
        }

    if use_cache:
        key = _cache_key(payload)
        cached = _get_cache(key)
        if cached is not None:
            if AI_DEBUG:
                print(f"   🧠 AI[cached]: {cached['action']} conf={cached['confidence']:.2f}")
            # อย่าส่ง row_id ค้างจาก cache — ผูก ticket ผิดแถว D1
            cached = dict(cached)
            cached.pop("row_id", None)
            return cached

    body = json.dumps(payload, default=_json_default).encode("utf-8")
    # Cloudflare บน workers.dev บล็อค default UA "Python-urllib/3.x" ด้วย 403
    # → ต้องส่ง UA ที่ดูเหมือน browser เสมอ
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MPN-EA/1.0",
    }
    if AI_API_KEY:
        headers["Authorization"] = f"Bearer {AI_API_KEY}"
    req = urllib.request.Request(
        AI_ENDPOINT,
        data=body,
        headers=headers,
        method="POST",
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=AI_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            data["ok"] = True
            data["error"] = None
            data["latency_ms"] = round((time.time() - t0) * 1000, 1)
            _breaker_ok()
            if use_cache:
                _set_cache(_cache_key(payload), data)
            if AI_DEBUG:
                print(
                    f"   🧠 AI[{data.get('action')}] "
                    f"conf={data.get('confidence', 0):.2f} "
                    f"({data['latency_ms']}ms)"
                )
            return data

    except urllib.error.HTTPError as e:
        err = f"HTTP {e.code}: {e.reason}"
        # 401/403 = ตั้ง key ผิด (เร็ว ไม่ต้องเปิด breaker); 5xx = server ล่ม
        if e.code >= 500 or e.code == 429:
            _breaker_fail()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        err = f"{type(e).__name__}: {getattr(e, 'reason', e)}"
        _breaker_fail()
    except Exception as e:
        err = f"{type(e).__name__}: {e}"

    if AI_DEBUG:
        print(f"   ⚠️ AI call failed: {err}")

    return {
        "action": "NEUTRAL",
        "confidence": 0.0,
        "reasoning": "",
        "ok": False,
        "error": err,
    }


# ------------------------------------------------------------
# Helper: ตัดสินใจรวม AI กับ signal เดิม
# ------------------------------------------------------------
def merge_with_signal(
    base_decision: str,
    base_confidence: float,
    ai_result: Dict[str, Any],
    ai_min_conf: float = 0.40,
    boost_factor: float = 0.30,
) -> Dict[str, Any]:
    """
    รวม AI result เข้ากับ signal เดิม:
    - ถ้า AI เห็นด้วย → boost confidence
    - ถ้า AI เป็นกลาง/ไม่มั่นใจ → คงค่าเดิม (แต่ลด confidence เล็กน้อย)
    - ถ้า AI เห็นตรงข้ามชัดเจน → HOLD
    """
    out = {
        "decision": base_decision,
        "confidence": base_confidence,
        "ai_action": ai_result.get("action", "NEUTRAL"),
        "ai_confidence": ai_result.get("confidence", 0.0),
        "ai_reasoning": ai_result.get("reasoning", ""),
        "ai_ok": ai_result.get("ok", False),
        "row_id": ai_result.get("row_id"),  # ai_signals.id จาก Worker — ผูกกับ ticket ตอนเปิดออเดอร์
        "mode": "rule_only",
    }

    if not ai_result.get("ok"):
        out["mode"] = "ai_unavailable"
        return out

    ai_action = ai_result["action"]
    ai_conf = ai_result["confidence"]

    if base_decision == "HOLD":
        # ถ้า rule HOLD แต่ AI มั่นใจมาก → เปิดตาม AI (ถ้าอนุญาต)
        if ai_action in ("BUY", "SELL") and ai_conf >= 0.75:
            out["decision"] = ai_action
            out["confidence"] = ai_conf * 100
            out["mode"] = "ai_override"
        else:
            out["mode"] = "ai_abstain"
        return out

    if ai_action == base_decision and ai_conf >= ai_min_conf:
        # เห็นด้วย → boost
        out["confidence"] = min(100.0, base_confidence + ai_conf * 100 * boost_factor)
        out["mode"] = "ai_confirmed"
    elif ai_action == "NEUTRAL" or ai_conf < ai_min_conf:
        # AI ไม่ชัด → ลด confidence เล็กน้อย
        out["confidence"] = max(0.0, base_confidence * 0.9)
        out["mode"] = "ai_weak"
    else:
        # ขัดแย้ง → HOLD
        out["decision"] = "HOLD"
        out["confidence"] = 0.0
        out["mode"] = "ai_rejected"

    return out
