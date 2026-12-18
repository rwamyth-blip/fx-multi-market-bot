# local_ai_server.py  (เวอร์ชัน 2 — รับ context bridge)
# รัน: python local_ai_server.py

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn
import time
import re

app = FastAPI(title="MPN AI Context Server")


# ------------------------------------------------------------
# Rule-based scoring (อ้างอิง logic จาก MPN.py)
# ------------------------------------------------------------
def _rule_score_from_indicators(ind: dict, direction: str) -> float:
    if not ind:
        return 0.0
    score = 0.0
    dir_ = 1 if direction == "BUY" else -1

    rsi = ind.get("rsi", 50)
    if direction == "BUY" and rsi < 30:
        score += 0.30
    elif direction == "SELL" and rsi > 70:
        score += 0.30
    elif direction == "BUY" and 50 < rsi < 70:
        score += 0.10
    elif direction == "SELL" and 30 < rsi < 50:
        score += 0.10

    macd = ind.get("macd", 0)
    macd_sig = ind.get("macdSignal", 0)
    if dir_ * (macd - macd_sig) > 0:
        score += 0.25

    ema50 = ind.get("ema50", 0)
    ema200 = ind.get("ema200", 0)
    if direction == "BUY" and ema50 > ema200:
        score += 0.20
    elif direction == "SELL" and ema50 < ema200:
        score += 0.20

    price = ind.get("price", 0)
    if direction == "BUY" and price > ema50:
        score += 0.15
    elif direction == "SELL" and price < ema50:
        score += 0.15

    return max(-1.0, min(1.0, score * dir_))


# ------------------------------------------------------------
# "AI" mock — ใช้ rule + mpn_analysis + source hints
# ------------------------------------------------------------
def _mock_ai_reasoning(payload: dict) -> dict:
    market = payload.get("market", {})
    mpn = payload.get("mpn_analysis", {})
    direction = market.get("direction", "")
    indicators = market.get("indicators", {})

    rule = _rule_score_from_indicators(indicators, direction)

    # ดึง mpn signal มาเป็น anchor
    mpn_sig = mpn.get("signal", 0)
    mpn_conf = mpn.get("confidence", 0)
    mpn_aligned = (mpn_sig == 1 and direction == "BUY") or (mpn_sig == -1 and direction == "SELL")

    # รวม
    base = rule * 0.5
    if mpn_sig != 0:
        base += (mpn_conf / 100.0) * (1 if mpn_aligned else -1) * 0.4

    # htf_trend ขัดทิศทาง → หักคะแนนหนัก (จำลอง LLM ที่เห็น context ขัดแย้งชัดเจน)
    htf = str(mpn.get("htf_trend") or "").lower()
    if direction == "BUY" and htf == "bearish":
        base -= 0.50
    elif direction == "SELL" and htf == "bullish":
        base -= 0.50

    # deterministic (ไม่ใส่ noise — กัน test flaky)
    combined = base

    if combined > 0.20:
        action = "BUY" if direction == "BUY" else "SELL"
        confidence = min(1.0, 0.5 + abs(combined))
    elif combined < -0.20:
        # setup ขัดแย้งชัดเจน → โหวตฝั่งตรงข้าม (conf ≥ 0.4 → merge จะได้ ai_rejected)
        action = "SELL" if direction == "BUY" else "BUY"
        confidence = round(min(1.0, 0.4 + abs(combined)), 3)
    else:
        action = "NEUTRAL"
        confidence = round(min(1.0, abs(combined)), 3)

    reasons = []
    if mpn_sig != 0:
        reasons.append(f"MPN signal={mpn_sig} conf={mpn_conf}")
    if rule > 0.3:
        reasons.append(f"Indicators support {direction}")
    elif rule < -0.3:
        reasons.append("Indicators oppose setup")
    if indicators.get("rsi"):
        reasons.append(f"RSI={indicators['rsi']:.1f}")

    # ตรวจ risk flags จาก config
    risk_flags = []
    cfg = payload.get("config", {})
    if cfg.get("session_filter") is False:
        risk_flags.append("session_filter_disabled")
    if cfg.get("max_positions", 0) >= 50:
        risk_flags.append("high_max_positions")

    return {
        "action": action,
        "confidence": round(confidence, 3),
        "reasoning": " | ".join(reasons) or "no clear setup",
        "risk_flags": risk_flags,
        "rule_score": round(rule, 3),
        "mpn_aligned": mpn_aligned,
    }


def _merge_signal(base_decision, base_confidence, ai_action, ai_confidence):
    """เกณฑ์เดียวกับ worker.ts mergeSignal (ai_min_conf=0.4, boost=0.3)"""
    if base_decision == "HOLD":
        if ai_action in ("BUY", "SELL") and ai_confidence >= 0.75:
            return ai_action, ai_confidence * 100, "ai_override"
        return "HOLD", 0.0, "ai_abstain"
    if ai_action == base_decision and ai_confidence >= 0.4:
        return base_decision, min(100, base_confidence + ai_confidence * 100 * 0.3), "ai_confirmed"
    if ai_action == "NEUTRAL" or ai_confidence < 0.4:
        return base_decision, max(0, base_confidence * 0.9), "ai_weak"
    return "HOLD", 0.0, "ai_rejected"


# ------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------
@app.post("/analyze")
async def analyze(request: Request):
    t0 = time.time()
    try:
        payload = await request.json()
    except Exception as e:
        return JSONResponse({"error": f"bad json: {e}"}, status_code=400)

    # log เบา ๆ ว่ามี source context ส่งมาด้วยไหม
    has_source = "source" in payload and len(payload.get("source", {})) > 0
    n_source_chars = sum(v.get("size", 0) for v in payload.get("source", {}).values() if isinstance(v, dict))

    ai = _mock_ai_reasoning(payload)

    # merge กับ rule — เกณฑ์เดียวกับ worker.ts mergeSignal / ai_bridge.merge_with_signal
    base_decision = payload.get("market", {}).get("direction") or "HOLD"
    base_confidence = float(
        payload.get("base_confidence")
        or payload.get("mpn_analysis", {}).get("confidence")
        or 50
    )
    decision, conf100, mode = _merge_signal(
        base_decision, base_confidence, ai["action"], ai["confidence"]
    )

    result = {
        # shape เดียวกับ Worker vihokai-siri /analyze
        "action": decision,
        "confidence": round(conf100 / 100, 3),
        "ai_action": ai["action"],
        "ai_confidence": ai["confidence"],
        "ai_mode": mode,
        "rule_score": round(base_confidence, 1),
        "ai_score": ai["confidence"],
        "reasoning": ai["reasoning"],
        "risk_flags": ai["risk_flags"],
        "elapsed_ms": round((time.time() - t0) * 1000, 1),
        "context": {
            "has_source": has_source,
            "source_chars": n_source_chars,
            "symbol": payload.get("market", {}).get("symbol"),
        },
    }
    return JSONResponse(result)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "context-v2"}


if __name__ == "__main__":
    print("=" * 60)
    print("🚀 MPN AI Context Server")
    print("   POST http://127.0.0.1:8080/analyze")
    print("   GET  http://127.0.0.1:8080/health")
    print("=" * 60)
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")