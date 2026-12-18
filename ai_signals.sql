-- migrations/0001_ai_signals.sql
CREATE TABLE ai_signals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER NOT NULL,                    -- unix ms
  symbol TEXT NOT NULL,
  direction TEXT NOT NULL,                -- BUY/SELL
  rule_confidence REAL,
  ai_action TEXT,
  ai_confidence REAL,
  final_decision TEXT,
  final_confidence REAL,
  ai_mode TEXT,                           -- confirmed/rejected/override
  indicators TEXT,                        -- JSON
  mpn_reasons TEXT,                       -- JSON
  outcome TEXT,                           -- WIN/LOSS/BREAKEVEN (update ทีหลัง)
  pnl REAL,                               -- update จาก MT5
  closed_at INTEGER,
  ticket INTEGER,
  FOREIGN KEY (ticket) REFERENCES positions(ticket)
);

CREATE INDEX idx_ai_signals_symbol_ts ON ai_signals(symbol, ts DESC);
CREATE INDEX idx_ai_signals_outcome ON ai_signals(outcome);