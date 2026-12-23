from fx_candlestick.backtest.metrics import metrics
def test_metrics(): assert metrics([0.01,-0.005])['n']==2
