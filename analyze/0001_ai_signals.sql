-- migrations/0001_ai_signals.sql
-- ตารางเก็บ AI signal + outcome สำหรับวิเคราะห์ win-rate

CREATE TABLE IF NOT EXISTS ai_signals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  
  -- เวลาและบริบท
  ts INTEGER NOT NULL,                    -- unix ms ตอน AI วิเคราะห์
  symbol TEXT NOT NULL,
  direction TEXT NOT NULL,                -- BUY/SELL ที่ rule เสนอ
  timeframe TEXT DEFAULT 'M1',
  
  -- Rule-based
  rule_confidence REAL,                   -- 0-100
  
  -- AI
  ai_action TEXT,                         -- BUY/SELL/NEUTRAL
  ai_confidence REAL,                     -- 0.0-1.0
  ai_mode TEXT,                           -- confirmed/rejected/override/weak/unavailable
  ai_reasoning TEXT,
  ai_votes TEXT,                          -- JSON array ของแต่ละ model
  ai_latency_ms REAL,
  
  -- Final decision
  final_decision TEXT,                    -- BUY/SELL/HOLD
  final_confidence REAL,
  
  -- Market context (JSON)
  indicators TEXT,                        -- JSON
  mpn_reasons TEXT,                       -- JSON array
  mpn_htf_trend TEXT,
  mpn_weighted_score REAL,
  
  -- Trade link
  ticket INTEGER,                         -- MT5 ticket (update หลังเปิดออเดอร์)
  entry_price REAL,
  sl REAL,
  tp REAL,
  
  -- Outcome (update เมื่อปิดออเดอร์)
  outcome TEXT,                           -- WIN/LOSS/BREAKEVEN/OPEN
  pnl REAL,
  pnl_pips REAL,
  closed_at INTEGER,
  
  created_at INTEGER DEFAULT (strftime('%s','now') * 1000)
);

CREATE INDEX IF NOT EXISTS idx_ai_signals_symbol_ts
  ON ai_signals(symbol, ts DESC);

CREATE INDEX IF NOT EXISTS idx_ai_signals_outcome
  ON ai_signals(outcome);

CREATE INDEX IF NOT EXISTS idx_ai_signals_mode
  ON ai_signals(ai_mode);

CREATE INDEX IF NOT EXISTS idx_ai_signals_ticket
  ON ai_signals(ticket);


-- ตาราง model performance (aggregate รายวัน)
CREATE TABLE IF NOT EXISTS model_performance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  date TEXT NOT NULL,                     -- YYYY-MM-DD
  model_name TEXT NOT NULL,
  predictions INTEGER DEFAULT 0,
  correct INTEGER DEFAULT 0,
  accuracy REAL,
  avg_confidence REAL,
  updated_at INTEGER DEFAULT (strftime('%s','now') * 1000),
  UNIQUE(date, model_name)
);

CREATE INDEX IF NOT EXISTS idx_model_perf_date
  ON model_performance(date DESC, model_name);