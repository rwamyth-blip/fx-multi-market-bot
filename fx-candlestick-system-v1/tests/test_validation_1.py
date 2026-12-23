from fx_candlestick.validation.detection_power import false_positive_check
def test_fp(): assert false_positive_check(0.01)['significant']
