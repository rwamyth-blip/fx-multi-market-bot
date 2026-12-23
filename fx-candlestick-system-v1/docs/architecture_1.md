# Architecture

Pipeline: feeds → features → classical+sequence → reliability → filters → confluence → backtest(next_open) → null calibration → storage → CLI/Dashboard.

ATR is the single volatility standard. min_signals default = 30.
