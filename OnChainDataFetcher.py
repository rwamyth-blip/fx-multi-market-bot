import os
import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

# On-chain libraries
try:
    from coinmetrics.api_client import CoinMetricsClient
    COINMETRICS_AVAILABLE = True
except ImportError:
    COINMETRICS_AVAILABLE = False
    print("⚠️ coinmetrics-api-client not installed. Run: pip install coinmetrics-api-client")

try:
    from cryptoquant import CryptoQuant
    CRYPTOQUANT_AVAILABLE = True
except ImportError:
    CRYPTOQUANT_AVAILABLE = False
    print("⚠️ cryptoquant not installed. Run: pip install cryptoquant")

try:
    import ccxt
    CCXT_AVAILABLE = True
except ImportError:
    CCXT_AVAILABLE = False
    print("⚠️ ccxt not installed. Run: pip install ccxt")

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False
    print("⚠️ yfinance not installed. Run: pip install yfinance")


class OnChainDataFetcher:
    """
    Unified data fetcher for on-chain metrics, price, and volume data.
    Supports: CoinMetrics (free tier), CryptoQuant (API key required),
              Glassnode (API key required), CCXT (Binance, Bybit, OKX),
              yfinance (Forex & Crypto).
    """
    
    def __init__(self, 
                 coinmetrics_api_key: str = None,
                 cryptoquant_api_key: str = None,
                 glassnode_api_key: str = None,
                 exchange: str = 'binance'):
        """
        Initialize data fetcher with optional API keys.
        All parameters are optional — missing providers will be skipped.
        """
        self.cm_client = None
        self.cq_client = None
        self.gn_client = None
        self.exchange = None
        
        # CoinMetrics (has free community tier without API key)
        if COINMETRICS_AVAILABLE:
            if coinmetrics_api_key:
                self.cm_client = CoinMetricsClient(api_key=coinmetrics_api_key)
            else:
                # Try community API (free tier)
                try:
                    self.cm_client = CoinMetricsClient()
                    print("✅ CoinMetrics: Using community API (free tier)")
                except Exception as e:
                    print(f"⚠️ CoinMetrics: {e}")
        
        # CryptoQuant (requires API key)
        if CRYPTOQUANT_AVAILABLE and cryptoquant_api_key:
            try:
                self.cq_client = CryptoQuant(api_key=cryptoquant_api_key)
                print("✅ CryptoQuant: API client initialized")
            except Exception as e:
                print(f"⚠️ CryptoQuant: {e}")
        
        # Glassnode (requires API key)
        if glassnode_api_key:
            try:
                # Try to import glassnode_api_client if available
                from glassnode_api_client import GlassnodeClient
                self.gn_client = GlassnodeClient(api_key=glassnode_api_key)
                print("✅ Glassnode: API client initialized")
            except ImportError:
                print("⚠️ Glassnode: glassnode_api_client not installed.")
            except Exception as e:
                print(f"⚠️ Glassnode: {e}")
        
        # CCXT Exchange
        if CCXT_AVAILABLE:
            exchange_class = getattr(ccxt, exchange, None)
            if exchange_class:
                self.exchange = exchange_class({
                    'enableRateLimit': True,
                    'options': {'defaultType': 'spot'}
                })
                print(f"✅ CCXT: Connected to {exchange}")
            else:
                print(f"⚠️ CCXT: Exchange '{exchange}' not found")
    
    # ---------- 1. Fetch OHLCV from CCXT ----------
    def fetch_ohlcv_ccxt(self, symbol: str, timeframe: str = '1d',
                         start_date: str = None, end_date: str = None,
                         limit: int = 500) -> pd.DataFrame:
        """
        Fetch OHLCV data from exchange via CCXT.
        Symbol format: 'BTC/USDT', 'ETH/USDT', etc.
        Timeframe: '1m', '5m', '15m', '1h', '4h', '1d', '1w'
        """
        if not self.exchange:
            raise ValueError("CCXT not available or exchange not initialized")
        
        since = None
        if start_date:
            since = self.exchange.parse8601(f"{start_date}T00:00:00Z")
        
        ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        df.set_index('timestamp', inplace=True)
        
        if end_date:
            df = df[df.index <= pd.to_datetime(end_date)]
        
        return df
    
    # ---------- 2. Fetch Forex data from Yahoo Finance ----------
    def fetch_forex_yfinance(self, pair: str, period: str = '1y',
                             interval: str = '1d') -> pd.DataFrame:
        """
        Fetch forex data from Yahoo Finance.
        Pair format: 'EURUSD=X', 'GBPUSD=X', 'USDJPY=X', etc.
        Period: '1d','5d','1mo','3mo','6mo','1y','2y','5y','10y','ytd','max'
        Interval: '1m','2m','5m','15m','30m','60m','90m','1h','1d','5d','1wk','1mo','3mo'
        """
        if not YFINANCE_AVAILABLE:
            raise ImportError("yfinance not available. Run: pip install yfinance")
        
        ticker = yf.Ticker(pair)
        df = ticker.history(period=period, interval=interval)
        df.rename(columns={'Open': 'open', 'High': 'high', 'Low': 'low',
                           'Close': 'close', 'Volume': 'volume'}, inplace=True)
        return df
    
    # ---------- 3. Fetch on-chain metrics from CoinMetrics ----------
    def fetch_coinmetrics(self, assets: list, metrics: list,
                          start_time: str, end_time: str = None) -> pd.DataFrame:
        """
        Fetch asset metrics from CoinMetrics.
        Metrics examples: 'PriceUSD', 'VolumeUSD', 'RealizedCapUSD', 'MVRVRatio'
        """
        if not self.cm_client:
            raise ValueError("CoinMetrics client not available")
        
        if end_time is None:
            end_time = start_time  # single day
        
        all_data = []
        for asset in assets:
            try:
                data = self.cm_client.get_asset_metrics(
                    assets=asset,
                    metrics=metrics,
                    start_time=start_time,
                    end_time=end_time,
                    frequency='1d'
                )
                df = data.to_dataframe()
                df['asset'] = asset
                all_data.append(df)
            except Exception as e:
                print(f"⚠️ CoinMetrics error for {asset}: {e}")
        
        if all_data:
            return pd.concat(all_data, ignore_index=True)
        return pd.DataFrame()
    
    # ---------- 4. Fetch on-chain metrics from CryptoQuant ----------
    def fetch_cryptoquant(self, asset: str, metric: str,
                          start_date: str, end_date: str = None) -> pd.DataFrame:
        """
        Fetch metric from CryptoQuant.
        Available metrics: exchange_reserves, miner_flow, stablecoin_supply, etc.
        Use get_endpoints() to list all available metrics.
        """
        if not self.cq_client:
            raise ValueError("CryptoQuant client not available")
        
        try:
            # Different endpoints may have different parameter names
            data = self.cq_client.get_metric(asset=asset, metric=metric,
                                              from_date=start_date, to_date=end_date)
            if isinstance(data, dict) and 'data' in data:
                df = pd.DataFrame(data['data'])
                if 'timestamp' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                    df.set_index('timestamp', inplace=True)
                return df
            return pd.DataFrame()
        except Exception as e:
            print(f"⚠️ CryptoQuant error: {e}")
            return pd.DataFrame()
    
    # ---------- 5. Master method: Combine price + on-chain data ----------
    def build_combined_dataframe(self, symbol: str, start_date: str, end_date: str = None,
                                  timeframe: str = '1d', exchange: str = 'binance',
                                  onchain_source: str = 'coinmetrics') -> pd.DataFrame:
        """
        Build a complete DataFrame combining:
        - Price & Volume (from CCXT)
        - On-chain metrics (from selected source)
        
        Returns a DataFrame with aligned timestamps ready for QuantumForexEngine.
        """
        # Step 1: Fetch OHLCV
        price_df = self.fetch_ohlcv_ccxt(symbol, timeframe, start_date, end_date)
        if price_df.empty:
            raise ValueError(f"No price data fetched for {symbol}")
        
        # Step 2: Determine asset symbol for on-chain (e.g., 'BTC', 'ETH')
        asset = symbol.split('/')[0]
        
        # Step 3: Fetch on-chain metrics
        if onchain_source == 'coinmetrics':
            metrics = ['PriceUSD', 'VolumeUSD', 'RealizedCapUSD', 'MVRVRatio']
            onchain_df = self.fetch_coinmetrics([asset], metrics, start_date, end_date)
            if not onchain_df.empty:
                # Merge on-chain data with price data
                price_df['realized_cap'] = np.nan
                price_df['mvrv_ratio'] = np.nan
                # (Align index — simplified; actual implementation needs proper date alignment)
                for idx, row in onchain_df.iterrows():
                    date_idx = pd.to_datetime(row.get('time', idx))
                    if date_idx in price_df.index:
                        price_df.loc[date_idx, 'realized_cap'] = row.get('RealizedCapUSD', np.nan)
                        price_df.loc[date_idx, 'mvrv_ratio'] = row.get('MVRVRatio', np.nan)
        
        # Step 4: Calculate MVRV Z-Score
        if 'realized_cap' in price_df.columns and 'close' in price_df.columns:
            supply = price_df['close'] / (price_df['realized_cap'] / price_df['close'])
            market_cap = price_df['close'] * supply
            realized_cap = price_df['realized_cap'].fillna(method='ffill')
            mvrv = market_cap / realized_cap
            price_df['mvrv_zscore'] = (mvrv - mvrv.mean()) / mvrv.std()
        
        # Step 5: Add hash_rate placeholder (requires external source)
        price_df['hash_rate'] = np.nan
        
        return price_df


# Example usage
if __name__ == '__main__':
    fetcher = OnChainDataFetcher(coinmetrics_api_key=None)  # Use community API
    df = fetcher.build_combined_dataframe('BTC/USDT', '2024-01-01', '2024-12-31')
    print(df.head())