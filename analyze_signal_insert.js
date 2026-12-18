// หลังได้ผล AI
const aiResult = {...};

// Insert ลง D1
await env.DB.prepare(
  `INSERT INTO ai_signals
   (ts, symbol, direction, rule_confidence, ai_action, ai_confidence,
    final_decision, final_confidence, ai_mode, indicators, mpn_reasons)
   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
).bind(
  Date.now(),
  market.symbol,
  market.direction,
  mpn_analysis?.confidence ?? 0,
  aiResult.action,
  aiResult.confidence,
  finalDecision,
  finalConfidence,
  aiResult.mode,
  JSON.stringify(market.indicators),
  JSON.stringify(mpn_analysis?.reasons || [])
).run();