from src.validation.metrics import sharpe
def test_sharpe(): assert sharpe([0.01,0.02,0.01])>0
