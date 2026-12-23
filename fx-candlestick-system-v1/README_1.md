# fx-candlestick-system

Unified candlestick system: detection (classical 40+ registry + sequence), features (ATR/BodyRatio/USR/LSR), reliability + confluence scoring, trend/volatility/volume filters, backtest (next_open, commission, slippage), and candlebench-style null calibration.

## Run
```bash
pip install -e .
fx-candlestick scan data/samples/EURUSD_sample.csv
fx-candlestick backtest data/samples/AAPL_sample.csv --filters
pytest -q
```
Optional: `pip install -e .[data,dashboard]`

> Edge-proof system, not a profit guarantee. Validate against random entry before trusting any signal.
