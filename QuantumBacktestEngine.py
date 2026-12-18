# QuantumBacktestEngine.py
# Fully compatible with quantum_forex_engine.py, no external dependencies except numpy/pandas/scipy
import pandas as pd
import numpy as np
from itertools import product
from typing import Dict, List, Tuple, Any, Optional
import warnings
warnings.filterwarnings('ignore')


class QuantumBacktestEngine:
    """
    Automated backtesting engine for QuantumForexEngine.
    Simulates trading, calculates performance metrics, and performs grid search.

    Parameters
    ----------
    quantum_engine : QuantumForexEngine
        An instance of the quantum engine that provides compute_weighted_score().
    df : pd.DataFrame
        Must contain at least 'close' column. Other columns like 'open','high','low','volume' are optional.
    initial_capital : float
        Starting capital in quote currency.
    commission : float
        Trading fee as a fraction (e.g., 0.001 = 0.1%).
    slippage : float
        Slippage as a fraction (e.g., 0.0005 = 0.05%).
    """
    
    def __init__(self, quantum_engine, df: pd.DataFrame,
                 initial_capital: float = 10000.0,
                 commission: float = 0.001,
                 slippage: float = 0.0005):
        self.engine = quantum_engine
        self.df = df.copy()
        self.initial_capital = initial_capital
        self.commission = commission
        self.slippage = slippage
        self._signal_cache = {}  # optional cache for performance

    def generate_signals(self, score_threshold: float = 0.25,
                         use_confidence_filter: bool = True,
                         min_confidence: float = 0.5,
                         use_cache: bool = True) -> pd.DataFrame:
        """
        Generate trading signals based on quantum engine's weighted score.

        Parameters
        ----------
        score_threshold : float
            Absolute score above which a signal is generated (default 0.25).
        use_confidence_filter : bool
            If True, also requires confidence >= min_confidence.
        min_confidence : float
            Minimum confidence (0-1) to accept a signal.
        use_cache : bool
            If True, reuse previously computed quantum results for the same window length.

        Returns
        -------
        pd.DataFrame
            Original DataFrame with added columns:
            'signal' : 1 (BUY), -1 (SELL), 0 (HOLD)
            'quantum_score' : raw total_score from compute_weighted_score
            'quantum_confidence' : confidence (0-1)
        """
        signals = []
        scores = []
        confidences = []
        total_rows = len(self.df)

        for idx in range(total_rows):
            # Need at least 10 bars for quantum engine (as per compute_weighted_score)
            if idx < 10:
                signals.append(0)
                scores.append(0.0)
                confidences.append(0.0)
                continue

            window_df = self.df.iloc[:idx+1]
            # Cache key: length of window (if using cache)
            cache_key = idx+1
            if use_cache and cache_key in self._signal_cache:
                result = self._signal_cache[cache_key]
            else:
                result = self.engine.compute_weighted_score(window_df)
                if use_cache:
                    self._signal_cache[cache_key] = result

            score = result.get('total_score', 0.0)
            confidence = result.get('confidence', 0.0) / 100.0   # convert from percentage

            scores.append(score)
            confidences.append(confidence)

            # Signal logic
            if use_confidence_filter:
                if score > score_threshold and confidence >= min_confidence:
                    signals.append(1)
                elif score < -score_threshold and confidence >= min_confidence:
                    signals.append(-1)
                else:
                    signals.append(0)
            else:
                if score > score_threshold:
                    signals.append(1)
                elif score < -score_threshold:
                    signals.append(-1)
                else:
                    signals.append(0)

        self.df['signal'] = signals
        self.df['quantum_score'] = scores
        self.df['quantum_confidence'] = confidences
        return self.df

    def run_backtest(self, score_threshold: float = 0.25,
                     use_confidence_filter: bool = True,
                     min_confidence: float = 0.5,
                     direction: str = 'long_only') -> Dict[str, Any]:
        """
        Run a complete backtest simulation.

        Parameters
        ----------
        score_threshold : float
            Threshold for generating signals.
        use_confidence_filter : bool
            Whether to filter by confidence.
        min_confidence : float
            Minimum confidence (0-1) when filter is active.
        direction : str
            'long_only' : only long positions (default)
            'long_short' : both long and short (not implemented yet, placeholder)

        Returns
        -------
        dict
            Performance metrics:
            - initial_capital, final_equity, total_return, sharpe_ratio
            - max_drawdown, win_rate, num_trades, equity_curve, trades
        """
        # Generate signals if not already present
        if 'signal' not in self.df.columns:
            self.generate_signals(score_threshold, use_confidence_filter, min_confidence)

        capital = self.initial_capital
        position = 0.0          # number of units (shares)
        trades = []
        equity_curve = [capital]

        for i in range(1, len(self.df)):
            signal = self.df['signal'].iloc[i]
            price = self.df['close'].iloc[i]

            # Execution price with slippage
            exec_price = price * (1 + self.slippage if signal == 1 else 1 - self.slippage)

            if direction == 'long_only':
                # Buy signal and currently not holding
                if signal == 1 and position == 0:
                    shares = capital / exec_price
                    position = shares
                    capital = 0.0
                    trades.append({
                        'date': self.df.index[i],
                        'type': 'BUY',
                        'price': exec_price,
                        'shares': shares,
                        'capital': capital
                    })
                # Sell signal and holding a long position
                elif signal == -1 and position > 0:
                    capital = position * exec_price * (1 - self.commission)
                    position = 0.0
                    trades.append({
                        'date': self.df.index[i],
                        'type': 'SELL',
                        'price': exec_price,
                        'shares': position,
                        'capital': capital
                    })
            # For long_short (future extension) - currently same as long_only
            else:
                # fallback to long_only
                if signal == 1 and position == 0:
                    shares = capital / exec_price
                    position = shares
                    capital = 0.0
                    trades.append({
                        'date': self.df.index[i],
                        'type': 'BUY',
                        'price': exec_price,
                        'shares': shares,
                        'capital': capital
                    })
                elif signal == -1 and position > 0:
                    capital = position * exec_price * (1 - self.commission)
                    position = 0.0
                    trades.append({
                        'date': self.df.index[i],
                        'type': 'SELL',
                        'price': exec_price,
                        'shares': position,
                        'capital': capital
                    })

            # Update equity curve (mark-to-market)
            current_equity = capital + (position * price if position > 0 else 0)
            equity_curve.append(current_equity)

        # Close any remaining position at the end
        if position > 0:
            final_price = self.df['close'].iloc[-1]
            capital = position * final_price * (1 - self.commission)
            trades.append({
                'date': self.df.index[-1],
                'type': 'CLOSE',
                'price': final_price,
                'shares': position,
                'capital': capital
            })
            equity_curve[-1] = capital   # final equity

        # Calculate metrics
        equity_curve = np.array(equity_curve)
        returns = np.diff(equity_curve) / (equity_curve[:-1] + 1e-10)
        returns = returns[~np.isnan(returns)]

        total_return = (equity_curve[-1] - self.initial_capital) / self.initial_capital
        if len(returns) > 1 and np.std(returns) > 0:
            sharpe = np.mean(returns) / np.std(returns) * np.sqrt(252)
        else:
            sharpe = 0.0

        # Drawdown
        peak = np.maximum.accumulate(equity_curve)
        drawdown = (peak - equity_curve) / (peak + 1e-10)
        max_drawdown = np.max(drawdown)

        # Win rate from trades
        total_trades = 0
        profitable_trades = 0
        for j in range(1, len(trades)):
            if trades[j]['type'] == 'SELL' and trades[j-1]['type'] == 'BUY':
                total_trades += 1
                buy_price = trades[j-1]['price']
                sell_price = trades[j]['price']
                if sell_price > buy_price:
                    profitable_trades += 1

        win_rate = profitable_trades / total_trades if total_trades > 0 else 0.0

        return {
            'initial_capital': self.initial_capital,
            'final_equity': equity_curve[-1],
            'total_return': total_return,
            'sharpe_ratio': sharpe,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'num_trades': total_trades,
            'equity_curve': equity_curve.tolist(),
            'trades': trades
        }

    def grid_search_optimize(self, param_grid: Dict[str, List],
                             use_confidence_filter: bool = True,
                             metric: str = 'sharpe_ratio') -> pd.DataFrame:
        """
        Perform grid search over hyperparameters.

        Parameters
        ----------
        param_grid : dict
            Keys can include 'score_threshold', 'min_confidence', and optionally 'weights'.
            Values are lists of values to try.
        use_confidence_filter : bool
            Whether to use confidence filter during each backtest.
        metric : str
            Optimization metric: 'sharpe_ratio', 'total_return', or 'win_rate'.

        Returns
        -------
        pd.DataFrame
            Sorted results by the chosen metric (descending).
        """
        keys = list(param_grid.keys())
        values = list(param_grid.values())
        results = []

        for combination in product(*values):
            params = dict(zip(keys, combination))

            # Update weights if provided in param_grid
            if 'weights' in params and isinstance(params['weights'], dict):
                self.engine.update_weights(params['weights'])

            bt_result = self.run_backtest(
                score_threshold=params.get('score_threshold', 0.25),
                use_confidence_filter=use_confidence_filter,
                min_confidence=params.get('min_confidence', 0.5)
            )

            results.append({
                **params,
                'total_return': bt_result['total_return'],
                'sharpe_ratio': bt_result['sharpe_ratio'],
                'max_drawdown': bt_result['max_drawdown'],
                'win_rate': bt_result['win_rate'],
                'num_trades': bt_result['num_trades']
            })

        df_results = pd.DataFrame(results)
        df_results = df_results.sort_values(by=metric, ascending=False)
        return df_results

    def walk_forward_analysis(self, train_size: int = 365, test_size: int = 30,
                              score_threshold: float = 0.25,
                              use_confidence_filter: bool = True,
                              min_confidence: float = 0.5) -> List[Dict]:
        """
        Walk-forward analysis to evaluate robustness.

        Parameters
        ----------
        train_size : int
            Number of bars for training (optimization).
        test_size : int
            Number of bars for out-of-sample testing.
        score_threshold, use_confidence_filter, min_confidence : 
            Parameters for backtest. In each window, the threshold is re-optimized 
            using grid search over [0.2,0.25,0.3,0.35].

        Returns
        -------
        list of dict
            Each dict contains train/test dates, optimal threshold, and OOS performance.
        """
        total_len = len(self.df)
        results = []

        for start in range(train_size, total_len - test_size, test_size):
            train_end = start
            test_start = start
            test_end = min(start + test_size, total_len)

            train_df = self.df.iloc[:train_end]
            test_df = self.df.iloc[test_start:test_end]

            # Optimize threshold on training data
            temp_engine = QuantumBacktestEngine(self.engine, train_df,
                                                self.initial_capital,
                                                self.commission, self.slippage)
            opt_res = temp_engine.grid_search_optimize(
                {'score_threshold': [0.2, 0.25, 0.3, 0.35]},
                use_confidence_filter=use_confidence_filter,
                metric='sharpe_ratio'
            )
            best_threshold = opt_res.iloc[0]['score_threshold']

            # Test on out-of-sample data
            test_engine = QuantumBacktestEngine(self.engine, test_df,
                                                self.initial_capital,
                                                self.commission, self.slippage)
            test_result = test_engine.run_backtest(
                score_threshold=best_threshold,
                use_confidence_filter=use_confidence_filter,
                min_confidence=min_confidence
            )

            results.append({
                'train_end': train_end,
                'test_start': test_start,
                'test_end': test_end,
                'optimal_threshold': best_threshold,
                'oos_return': test_result['total_return'],
                'oos_sharpe': test_result['sharpe_ratio']
            })

        return results


# ==================== Example usage (standalone) ====================
if __name__ == '__main__':
    # Create dummy data if quantum_forex_engine is not available
    try:
        from quantum_forex_engine import QuantumForexEngine
    except ImportError:
        print("QuantumForexEngine not found. Creating a mock engine for demonstration.")
        class QuantumForexEngine:
            def __init__(self): pass
            def compute_weighted_score(self, df):
                # mock: return random score and confidence
                score = np.random.uniform(-0.5, 0.5)
                conf = np.random.uniform(30, 90)
                return {"total_score": score, "confidence": conf, "decision": "HOLD"}

    # Generate random price data
    np.random.seed(42)
    dates = pd.date_range('2024-01-01', periods=300, freq='D')
    price = 100 + np.cumsum(np.random.randn(300) * 0.5)
    df = pd.DataFrame({
        'open': price + np.random.randn(300)*0.2,
        'high': price + np.abs(np.random.randn(300)*0.5),
        'low': price - np.abs(np.random.randn(300)*0.5),
        'close': price,
        'volume': np.random.randint(1000, 5000, 300)
    }, index=dates)

    engine = QuantumForexEngine()
    bt = QuantumBacktestEngine(engine, df, initial_capital=10000.0)
    result = bt.run_backtest(score_threshold=0.25, use_confidence_filter=True, min_confidence=0.5)

    print("=== Backtest Results ===")
    print(f"Total Return: {result['total_return']:.2%}")
    print(f"Sharpe Ratio: {result['sharpe_ratio']:.2f}")
    print(f"Max Drawdown: {result['max_drawdown']:.2%}")
    print(f"Win Rate: {result['win_rate']:.2%}")
    print(f"Number of Trades: {result['num_trades']}")