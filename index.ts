// src/index.ts (เพิ่ม endpoint)
if (url.pathname === "/analyze" && request.method === "POST") {
  return handleAnalyze(request, env);
}

async function handleAnalyze(request: Request, env: Env): Promise<Response> {
  const payload = await request.json();
  const { market, config, mpn_analysis } = payload;
  
  // Prompt สำหรับ AI
  const systemPrompt = `You are a Forex trading analyst. Analyze the setup and respond in JSON:
{"action": "BUY"|"SELL"|"NEUTRAL", "confidence": 0.0-1.0, "reasoning": "short"}`;
  
  const userPrompt = `
Symbol: ${market.symbol}
Direction: ${market.direction}
RSI: ${market.indicators.rsi}
MACD: ${market.indicators.macd} / Signal: ${market.indicators.macdSignal}
Price: ${market.indicators.price}
ATR: ${market.indicators.atr}

MPN Analysis:
- Signal: ${mpn_analysis?.signal}
- Confidence: ${mpn_analysis?.confidence}
- HTF Trend: ${mpn_analysis?.htf_trend}
- Reasons: ${(mpn_analysis?.reasons || []).join(", ")}

Config:
- Min Confidence: ${config.min_confidence}
- Weighted Buy Threshold: ${config.weighted_buy_threshold}

Should we execute this ${market.direction}?`;

  // เรียก AI 3 ตัวขนาน
  const models = [
    { name: env.DEEPSEEK_MODEL, weight: 0.15 },
    { name: env.GLM_MODEL, weight: 0.12 },
    { name: env.QWEN_MODEL, weight: 0.12 },
  ];

  const votes = await Promise.all(models.map(async (m) => {
    try {
      const resp = await env.AI.run(m.name as any, {
        messages: [
          { role: "system", content: systemPrompt },
          { role: "user", content: userPrompt },
        ],
      });
      const text = resp.response ?? "";
      const match = text.match(/\{[\s\S]*\}/);
      const parsed = match ? JSON.parse(match[0]) : { action: "NEUTRAL", confidence: 0 };
      return { ...parsed, model: m.name, weight: m.weight };
    } catch (e) {
      return { action: "NEUTRAL", confidence: 0, model: m.name, weight: m.weight };
    }
  }));

  // Weighted aggregation
  const total_w = votes.reduce((s, v) => s + v.weight, 0);
  const score = votes.reduce((s, v) => {
    const c = v.action === "BUY" ? v.confidence : v.action === "SELL" ? -v.confidence : 0;
    return s + c * v.weight;
  }, 0) / total_w;

  return new Response(JSON.stringify({
    action: score > 0.25 ? "BUY" : score < -0.25 ? "SELL" : "NEUTRAL",
    confidence: Math.abs(score),
    votes,
  }), { headers: { "content-type": "application/json" } });
}