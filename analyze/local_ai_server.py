# ------------------------------------------------------------
# /signal — endpoint สำหรับ payload ง่าย (backward compatible)
# ------------------------------------------------------------
from pydantic import BaseModel

class Indicators(BaseModel):
    rsi: float
    macd: float
    macdSignal: float
    ema50: float
    ema200: float
    atr: float
    price: float

class SignalRequest(BaseModel):
    pair: str
    direction: str
    timeframe: str = "M1"
    indicators: Indicators

@app.post("/signal")
async def signal_endpoint(req: SignalRequest):
    """แปลง payload ง่าย → เรียก logic เดียวกับ /analyze"""
    t0 = time.time()
    
    payload = {
        "market": {
            "symbol": req.pair,
            "direction": req.direction,
            "timeframe": req.timeframe,
            "indicators": req.indicators.dict(),
        },
        "base_confidence": 50,   # ส่ง default
    }
    
    result = _mock_ai_reasoning(payload)
    result["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
    return JSONResponse(result)