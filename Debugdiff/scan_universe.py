import yfinance as yf, pandas as pd
from global_scan import scan_universe

universe = ['AAPL','MSFT','NVDA','7203.T','0700.HK','SAP.DE','PTT.BK','RELIANCE.NS']
data = {s: yf.download(s, period='3y', interval='1d', auto_adjust=False,
                       progress=False) for s in universe}
data = {k: v.rename(columns=str.lower).rename(columns={'adj close':'adj_close'})
        for k, v in data.items() if len(v)}

selected, full = scan_universe(data, min_adv_usd=2e6)