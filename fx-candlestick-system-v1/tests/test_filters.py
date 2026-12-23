from fx_candlestick.filters.volatility import volatility_ok
def test_vol(): assert volatility_ok({'body_atr':0.5})
