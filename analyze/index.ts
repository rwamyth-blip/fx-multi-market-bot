// ============================================================
// Types
// ============================================================
interface Env {
  AI: Ai;
  DB: D1Database;
  CACHE: KVNamespace;
  R2: R2Bucket;
  HYPERDRIVE: Hyperdrive;
  
  RULE_WEIGHT: string;
  AI_WEIGHT: string;
  
  DEEPSEEK_MODEL: string;
  GLM_MODEL: string;
  MUSE_MODEL: string;
  NEMOTRON_LIGHTNING_MODEL: string;
  QWEN_MODEL: string;
  KIMI_MODEL: string;
  GPT_OSS_MODEL: string;
  GPT_LUNA_MODEL: string;
  NEMOTRON_ULTRA_MODEL: string;
  MINIMAX_MODEL: string;
  
  AI_WEIGHTS_DEEPSEEK: string;
  AI_WEIGHTS_GLM: string;
  AI_WEIGHTS_MUSE: string;
  AI_WEIGHTS_NEMOTRON_LIGHTNING: string;
  AI_WEIGHTS_QWEN: string;
  AI_WEIGHTS_KIMI: string;
  AI_WEIGHTS_GPT_OSS: string;
  AI_WEIGHTS_GPT_LUNA: string;
  AI_WEIGHTS_NEMOTRON_ULTRA: string;
  AI_WEIGHTS_MINIMAX: string;
}

interface AnalyzeRequest {
  market: {
    symbol: string;
    direction: "BUY" | "SELL";
    timeframe: string;
    indicators: {
      rsi: number;
      macd: number;
      macdSignal: number;
      ema50: number;
      ema200: number;
      atr: number;
      price: number;
    };
  };
  config?: Record<string, any>;
  mpn_analysis?: {
    signal: number;
    confidence: number;
    htf_trend: string;
    reasons: string[];
    weighted_score: number;
  };
  base_confidence: number;
}


// ============================================================
// Router
// ============================================================
export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const cors = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { headers: cors });
    }

    try {
      if (url.pathname === "/health") {
        return json({ status: "ok", ts: Date.now() }, cors);
      }

      if (url.pathname === "/analyze" && request.method === "POST") {
        return await handleAnalyze(request, env, cors);
      }

      if (url.pathname === "/outcome" && request.method === "POST") {
        return await handleOutcome(request, env, cors);
      }

      if (url.pathname === "/analytics/winrate" && request.method === "GET") {
        return await handleWinrate(url, env, cors);
      }

      if (url.pathname === "/analytics/models" && request.method === "GET") {
        return await handleModelPerf(url, env, cors);
      }

      if (url.pathname === "/source" && request.method === "GET") {
        return await handleSourceList(env, cors);
      }

      return json({ error: "not found", path: url.pathname }, cors, 404);
    } catch (e: any) {
      return json({ error: e.message, stack: e.stack }, cors, 500);
    }
  },
};


// ============================================================
// Helper: JSON response
// ============================================================
function json(data: any, headers: Record<string, string> = {}, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json", ...headers },
  });
}


// ============================================================
// /analyze — AI วิเคราะห์ setup
// ============================================================
async function handleAnalyze(
  request: Request,
  env: Env,
  cors: Record<string, string>
): Promise<Response> {
  const t0 = Date.now();
  const body: AnalyzeRequest = await request.json();
  const { market, config = {}, mpn_analysis, base_confidence } = body;

  if (!market?.symbol || !market?.direction) {
    return json({ error: "missing market.symbol or market.direction" }, cors, 400);
  }

  // 1. โหลด source code จาก R2 (optional — cache ใน KV)
  const sourceContext = await loadSourceContext(env);

  // 2. สร้าง prompt
  const systemPrompt = buildSystemPrompt();
  const userPrompt = buildUserPrompt(market, mpn_analysis, config, base_confidence, sourceContext);

  // 3. เรียก AI 3 ตัวแรก (เพิ่มได้ภายหลัง)
  const modelConfigs = [
    { name: env.DEEPSEEK_MODEL, weight: parseFloat(env.AI_WEIGHTS_DEEPSEEK) },
    { name: env.GLM_MODEL, weight: parseFloat(env.AI_WEIGHTS_GLM) },
    { name: env.QWEN_MODEL, weight: parseFloat(env.AI_WEIGHTS_QWEN) },
  ];

  const votes = await Promise.all(
    modelConfigs.map(async ({ name, weight }) => {
      const tModel = Date.now();
      try {
        const resp: any = await env.AI.run(name as any, {
          messages: [
            { role: "system", content: systemPrompt },
            { role: "user", content: userPrompt },
          ],
          max_tokens: 256,
          temperature: 0.2,
        });
        const text = typeof resp === "string"
          ? resp
          : resp.response ?? resp.choices?.[0]?.message?.content ?? "";
        const parsed = parseAIJson(text);
        return {
          model: name,
          weight,
          action: parsed.action,
          confidence: parsed.confidence,
          reasoning: parsed.reasoning,
          latency_ms: Date.now() - tModel,
          raw: text.slice(0, 500),
        };
      } catch (e: any) {
        return {
          model: name,
          weight,
          action: "NEUTRAL",
          confidence: 0,
          reasoning: `error: ${e.message}`,
          latency_ms: Date.now() - tModel,
          raw: "",
        };
      }
    })
  );

  // 4. Weighted aggregation
  const totalW = votes.reduce((s, v) => s + v.weight, 0) || 1;
  const aiScore = votes.reduce((s, v) => {
    const c = v.action === "BUY" ? v.confidence : v.action === "SELL" ? -v.confidence : 0;
    return s + c * v.weight;
  }, 0) / totalW;

  const aiAction =
    aiScore > 0.25 ? "BUY" : aiScore < -0.25 ? "SELL" : "NEUTRAL";
  const aiConfidence = Math.abs(aiScore);

  // 5. Merge กับ rule
  const merged = mergeSignal(
    market.direction,
    base_confidence ?? 0,
    aiAction,
    aiConfidence
  );

  // 6. บันทึก D1
  const ts = Date.now();
  let rowId: number | null = null;
  try {
    const insert = await env.DB.prepare(
      `INSERT INTO ai_signals
        (ts, symbol, direction, timeframe,
         rule_confidence, ai_action, ai_confidence, ai_mode, ai_reasoning, ai_votes,
         final_decision, final_confidence,
         indicators, mpn_reasons, mpn_htf_trend, mpn_weighted_score,
         outcome)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN')`
    ).bind(
      ts,
      market.symbol,
      market.direction,
      market.timeframe || "M1",
      base_confidence ?? 0,
      aiAction,
      aiConfidence,
      merged.mode,
      votes.map(v => `${v.model}: ${v.reasoning}`).join(" | ").slice(0, 1000),
      JSON.stringify(votes.map(v => ({ m: v.model, a: v.action, c: v.confidence }))),
      merged.decision,
      merged.confidence,
      JSON.stringify(market.indicators),
      JSON.stringify(mpn_analysis?.reasons ?? []),
      mpn_analysis?.htf_trend ?? null,
      mpn_analysis?.weighted_score ?? null
    ).run();
    rowId = insert.meta?.last_row_id ?? null;
  } catch (e: any) {
    console.error("D1 insert failed:", e.message);
  }

  return json({
    action: merged.decision,
    confidence: merged.confidence / 100,
    ai_action: aiAction,
    ai_confidence: aiConfidence,
    ai_mode: merged.mode,
    rule_score: base_confidence ?? 0,
    ai_score: aiScore,
    votes,
    row_id: rowId,
    elapsed_ms: Date.now() - t0,
    context: {
      has_source: sourceContext.length > 0,
      source_chars: sourceContext.length,
    },
  }, cors);
}


// ============================================================
// Prompt builders
// ============================================================
function buildSystemPrompt(): string {
  return `You are a conservative Forex/Crypto trading analyst.
Analyze the proposed setup and respond ONLY with valid JSON:
{"action": "BUY"|"SELL"|"NEUTRAL", "confidence": 0.0-1.0, "reasoning": "max 80 chars"}

Rules:
- Confirm only high-probability setups aligned with HTF trend.
- If indicators conflict with the proposed direction, return NEUTRAL.
- Confidence < 0.4 means weak/unclear — prefer NEUTRAL.
- Never invent data not provided.`;
}

function buildUserPrompt(
  market: AnalyzeRequest["market"],
  mpn: AnalyzeRequest["mpn_analysis"],
  config: Record<string, any>,
  baseConf: number,
  sourceCtx: string
): string {
  const i = market.indicators;
  return `## Proposed Setup
Symbol: ${market.symbol}
Direction: ${market.direction}
Timeframe: ${market.timeframe || "M1"}
Rule confidence: ${baseConf.toFixed(1)}%

## Indicators
- Price: ${i.price}
- RSI(14): ${i.rsi.toFixed(2)}
- MACD: ${i.macd.toFixed(5)} / Signal: ${i.macdSignal.toFixed(5)}
- EMA50: ${i.ema50.toFixed(5)}
- EMA200: ${i.ema200.toFixed(5)}
- ATR: ${i.atr.toFixed(5)}

## MPN Analysis
- Signal: ${mpn?.signal ?? "n/a"}
- Confidence: ${mpn?.confidence ?? "n/a"}%
- HTF Trend: ${mpn?.htf_trend ?? "n/a"}
- Weighted Score: ${mpn?.weighted_score ?? "n/a"}
- Reasons: ${(mpn?.reasons ?? []).slice(0, 8).join(", ") || "none"}

## Config
- Min Confidence: ${config.min_confidence ?? "n/a"}
- Weighted Buy Threshold: ${config.weighted_buy_threshold ?? "n/a"}

${sourceCtx ? `## Reference (Source Code Excerpt)\n${sourceCtx}\n` : ""}
Should we execute this ${market.direction}? Respond in JSON only.`;
}

function parseAIJson(text: string): { action: string; confidence: number; reasoning: string } {
  try {
    const m = text.match(/\{[\s\S]*?\}/);
    if (!m) return { action: "NEUTRAL", confidence: 0, reasoning: "no json" };
    const p = JSON.parse(m[0]);
    return {
      action: ["BUY", "SELL", "NEUTRAL"].includes(p.action) ? p.action : "NEUTRAL",
      confidence: Math.max(0, Math.min(1, Number(p.confidence) || 0)),
      reasoning: String(p.reasoning ?? "").slice(0, 200),
    };
  } catch {
    return { action: "NEUTRAL", confidence: 0, reasoning: "parse error" };
  }
}


// ============================================================
// Merge AI กับ rule
// ============================================================
function mergeSignal(
  baseDecision: string,
  baseConfidence: number,   // 0-100
  aiAction: string,
  aiConfidence: number,     // 0-1
  aiMinConf = 0.4,
  boost = 0.3
): { decision: string; confidence: number; mode: string } {
  if (baseDecision === "HOLD") {
    if (aiAction !== "NEUTRAL" && aiConfidence >= 0.75) {
      return { decision: aiAction, confidence: aiConfidence * 100, mode: "ai_override" };
    }
    return { decision: "HOLD", confidence: 0, mode: "ai_abstain" };
  }

  if (aiAction === baseDecision && aiConfidence >= aiMinConf) {
    return {
      decision: baseDecision,
      confidence: Math.min(100, baseConfidence + aiConfidence * 100 * boost),
      mode: "ai_confirmed",
    };
  }

  if (aiAction === "NEUTRAL" || aiConfidence < aiMinConf) {
    return {
      decision: baseDecision,
      confidence: baseConfidence * 0.9,
      mode: "ai_weak",
    };
  }

  // ขัดแย้ง
  return { decision: "HOLD", confidence: 0, mode: "ai_rejected" };
}


// ============================================================
// /outcome — EA เรียกเมื่อปิดออเดอร์
// ============================================================
async function handleOutcome(
  request: Request,
  env: Env,
  cors: Record<string, string>
): Promise<Response> {
  const body = await request.json() as {
    ticket: number;
    outcome: "WIN" | "LOSS" | "BREAKEVEN";
    pnl: number;
    pnl_pips?: number;
    entry_price?: number;
    sl?: number;
    tp?: number;
    signal_row_id?: number;
  };

  if (!body.ticket) {
    return json({ error: "missing ticket" }, cors, 400);
  }

  const closedAt = Date.now();

  // อัปเดตตาม ticket (ถ้า EA ส่ง row_id มา → ใช้ row_id แม่นกว่า)
  let result;
  if (body.signal_row_id) {
    result = await env.DB.prepare(
      `UPDATE ai_signals
         SET outcome = ?, pnl = ?, pnl_pips = ?, closed_at = ?,
             entry_price = COALESCE(?, entry_price),
             sl = COALESCE(?, sl),
             tp = COALESCE(?, tp)
       WHERE id = ?`
    ).bind(
      body.outcome, body.pnl, body.pnl_pips ?? null, closedAt,
      body.entry_price ?? null, body.sl ?? null, body.tp ?? null,
      body.signal_row_id
    ).run();
  } else {
    result = await env.DB.prepare(
      `UPDATE ai_signals
         SET outcome = ?, pnl = ?, pnl_pips = ?, closed_at = ?
       WHERE ticket = ? AND outcome = 'OPEN'`
    ).bind(body.outcome, body.pnl, body.pnl_pips ?? null, closedAt, body.ticket).run();
  }

  return json({
    ok: true,
    updated: result.meta?.changes ?? 0,
  }, cors);
}


// ============================================================
// /analytics/winrate
// ============================================================
async function handleWinrate(
  url: URL,
  env: Env,
  cors: Record<string, string>
): Promise<Response> {
  const days = parseInt(url.searchParams.get("days") || "30");
  const since = Date.now() - days * 86400_000;

  const overall = await env.DB.prepare(`
    SELECT
      ai_mode,
      COUNT(*) AS total,
      SUM(CASE WHEN outcome='WIN' THEN 1 ELSE 0 END) AS wins,
      SUM(CASE WHEN outcome='LOSS' THEN 1 ELSE 0 END) AS losses,
      SUM(CASE WHEN outcome='BREAKEVEN' THEN 1 ELSE 0 END) AS breakeven,
      ROUND(AVG(CASE WHEN outcome='WIN' THEN 1.0 ELSE 0.0 END) * 100, 2) AS win_rate,
      ROUND(AVG(pnl), 2) AS avg_pnl,
      ROUND(SUM(pnl), 2) AS total_pnl
    FROM ai_signals
    WHERE ts >= ? AND outcome IS NOT NULL AND outcome != 'OPEN'
    GROUP BY ai_mode
    ORDER BY total DESC
  `).bind(since).all();

  const bySymbol = await env.DB.prepare(`
    SELECT
      symbol,
      COUNT(*) AS total,
      SUM(CASE WHEN outcome='WIN' THEN 1 ELSE 0 END) AS wins,
      ROUND(AVG(CASE WHEN outcome='WIN' THEN 1.0 ELSE 0.0 END) * 100, 2) AS win_rate,
      ROUND(SUM(pnl), 2) AS total_pnl
    FROM ai_signals
    WHERE ts >= ? AND outcome IS NOT NULL AND outcome != 'OPEN'
    GROUP BY symbol
    HAVING total >= 5
    ORDER BY win_rate DESC
  `).bind(since).all();

  const confirmedVsRejected = await env.DB.prepare(`
    SELECT
      CASE
        WHEN ai_mode='ai_confirmed' THEN 'AI_CONFIRMED'
        WHEN ai_mode='ai_rejected' THEN 'AI_REJECTED'
        WHEN ai_mode='ai_override' THEN 'AI_OVERRIDE'
        WHEN ai_mode='ai_weak' THEN 'AI_WEAK'
        ELSE 'OTHER'
      END AS category,
      COUNT(*) AS total,
      ROUND(AVG(CASE WHEN outcome='WIN' THEN 1.0 ELSE 0.0 END) * 100, 2) AS win_rate,
      ROUND(AVG(pnl), 2) AS avg_pnl
    FROM ai_signals
    WHERE ts >= ? AND outcome IS NOT NULL AND outcome != 'OPEN'
    GROUP BY category
  `).bind(since).all();

  return json({
    window_days: days,
    since,
    overall: overall.results,
    by_symbol: bySymbol.results,
    by_ai_mode: confirmedVsRejected.results,
  }, cors);
}


// ============================================================
// /analytics/models — performance แยกตามโมเดล
// ============================================================
async function handleModelPerf(
  url: URL,
  env: Env,
  cors: Record<string, string>
): Promise<Response> {
  const days = parseInt(url.searchParams.get("days") || "30");
  const since = Date.now() - days * 86400_000;

  // ดู win-rate ของแต่ละโมเดล — ดูจาก vote ใน ai_votes JSON
  // (วิธีง่าย: ดึงข้อมูลมา parse ที่ Worker)
  const rows = await env.DB.prepare(`
    SELECT ai_votes, outcome
    FROM ai_signals
    WHERE ts >= ? AND outcome IS NOT NULL AND outcome != 'OPEN' AND ai_votes IS NOT NULL
    LIMIT 5000
  `).bind(since).all();

  const stats: Record<string, { total: number; correct: number; sum_conf: number }> = {};

  for (const row of rows.results as any[]) {
    let votes: any[] = [];
    try { votes = JSON.parse(row.ai_votes); } catch { continue; }
    for (const v of votes) {
      if (!stats[v.m]) stats[v.m] = { total: 0, correct: 0, sum_conf: 0 };
      stats[v.m].total++;
      stats[v.m].sum_conf += v.c ?? 0;
      if (
        (v.a === "BUY" && row.outcome === "WIN") ||
        (v.a === "SELL" && row.outcome === "WIN") ||
        (v.a === "NEUTRAL" && row.outcome === "BREAKEVEN")
      ) {
        stats[v.m].correct++;
      }
    }
  }

  const result = Object.entries(stats).map(([model, s]) => ({
    model,
    predictions: s.total,
    correct: s.correct,
    accuracy: s.total ? +(s.correct / s.total * 100).toFixed(2) : 0,
    avg_confidence: s.total ? +(s.sum_conf / s.total).toFixed(3) : 0,
  })).sort((a, b) => b.accuracy - a.accuracy);

  return json({ window_days: days, models: result }, cors);
}


// ============================================================
// /source — list source files ใน R2
// ============================================================
async function handleSourceList(
  env: Env,
  cors: Record<string, string>
): Promise<Response> {
  const list = await env.R2.list({ prefix: "source/" });
  return json({
    files: list.objects.map(o => ({
      key: o.key,
      size: o.size,
      uploaded: o.uploaded,
    })),
  }, cors);
}


// ============================================================
// R2 Source loader (cache ใน KV 5 นาที)
// ============================================================
async function loadSourceContext(env: Env): Promise<string> {
  const CACHE_KEY = "source:context";
  const TTL = 300; // seconds

  // ลอง cache ก่อน
  try {
    const cached = await env.CACHE.get(CACHE_KEY);
    if (cached) return cached;
  } catch {}

  // อ่านจาก R2
  const files = ["MPN.py", "MPN_CONFIG.py", "MPN_EA.py"];
  let combined = "";
  for (const f of files) {
    try {
      const obj = await env.R2.get(`source/${f}`);
      if (!obj) continue;
      const text = await obj.text();
      // trim: เอาเฉพาะ 2000 chars แรกของแต่ละไฟล์
      combined += `### ${f}\n${text.slice(0, 2000)}\n\n`;
    } catch (e) {
      // ignore
    }
  }

  // จำกัดรวม
  combined = combined.slice(0, 8000);

  // เก็บ cache
  if (combined) {
    try {
      await env.CACHE.put(CACHE_KEY, combined, { expirationTtl: TTL });
    } catch {}
  }

  return combined;
}