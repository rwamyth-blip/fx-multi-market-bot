# FXCON5.py – Multi-Market Configuration (Forex, Stocks, Indices, Commodities)
# รองรับ SET, NIKKEI, HK, USA, EU และควบคุมทิศทางการซื้อขาย (Long/Short) แยกตามสัญลักษณ์

# ========== 0. นำเข้ารายการหุ้นจาก YfinanceImport.py ==========
# YfinanceImport.py = watchlist หุ้นไทย (SET50 + เพิ่มเติม) และหุ้นสหรัฐฯ
# (โมเมนตัมสูง + เพิ่มเติม) แบ่งเป็นหมวดอยู่แล้ว
# นำเข้าแบบ optional: ถ้าไฟล์ไม่มี FXCON5 ยังใช้งานได้ตามเดิม
try:
    from YfinanceImport import (
        WATCHLIST_TH,
        WATCHLIST_US,
        WATCHLIST_TH_MORE,
        WATCHLIST_US_MORE,
    )
    YFINANCE_IMPORT_AVAILABLE = True
except Exception as _yf_import_error:
    WATCHLIST_TH = {}
    WATCHLIST_US = {}
    WATCHLIST_TH_MORE = {}
    WATCHLIST_US_MORE = {}
    YFINANCE_IMPORT_AVAILABLE = False
    print(f"[WARN] โหลด YfinanceImport.py ไม่ได้: {_yf_import_error}")

# ========== 1. กำหนดสัญลักษณ์และชนิดสินทรัพย์ ==========
SYMBOLS_CONFIG = {
    # Forex (MT5)
    "EURUSD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "GBPUSD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "AUDUSD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "USDJPY": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "EURGBP": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "EURAUD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "GBPAUD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "USDCAD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "NZDUSD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "AUDCAD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "CADJPY": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "CHFJPY": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "EURCAD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "GBPJPY": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "USDCHF": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "USDCNH": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "USDSEK": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "USDSGD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "EURJPY": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "AUDJPY": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "NZDJPY": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "AUDNZD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "GBPCAD": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    "USDTHB": {"type": "forex", "direction": "BOTH", "data_source": "mt5"},
    
    # Commodity (XAU = Gold)
    "XAUUSD": {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},
    "XAUJPY": {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},
    "XAUEUR": {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},
    #"GAUUSD": {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},
    "XAUCNH": {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},
    
   # ============================================================
    # Cryptocurrencies (if supported by broker)
    # ============================================================
    "BTCUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    # [v1.1] เปิดใช้ crypto ที่เหลือ — ตรงกับ CONFIG["symbols"] ด้านล่าง
    # ถ้าโบรกเกอร์ไม่มีคู่ไหน mt5.symbol_select จะ fail → ข้ามอัตโนมัติ
    "ETHUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "SOLUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "XRPUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "ADAUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "DOTUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "UNIUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "LTCUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "BCHUSD":   {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "LINKUSD":  {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "MATICUSD": {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    "AVAXUSD":  {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},
    
    # หุ้นไทย (SET) – Long Only (ไม่มี Short Sell)
    # ตัวเลือกจาก Most Active Value + Most Active Volume ประจำวัน (สมาชิก SET100)
    "SET50.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "SET100.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "ADVANC.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "PTT.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    # --- Most Active VALUE ---
    "KBANK.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "CPALL.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "AOT.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "PTTGC.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "SCB.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "TOP.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "IVL.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "BBL.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "BDMS.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "CRC.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    # --- Most Active VOLUME ---
    "BANPU.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "GULF.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "TRUE.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "KTB.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "BA.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "IRPC.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "STA.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "RBF.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    "EA.BK": {"type": "stock", "direction": "BUY_ONLY", "data_source": "yfinance"},
    
    # ญี่ปุ่น (Nikkei)
    "^N225": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    "7203.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Toyota
    # --- Most Active VALUE + VOLUME (TSE / Prime) ---
    "6758.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Sony
    "9984.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # SoftBank
    "8306.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # MUFG
    "9432.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # NTT
    "6501.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Hitachi
    "6861.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Keyence
    "8316.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Sumitomo Mitsui (SMFG)
    "9433.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # KDDI
    "6752.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Panasonic
    "7267.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Honda
    "8411.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Mizuho
    "8035.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Tokyo Electron
    "4063.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Shin-Etsu
    "6702.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Sumitomo Electric
    "7974.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Nintendo
    "6954.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Fanuc
    "4502.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Takeda
    "6902.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Denso
    "6503.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Mitsubishi Electric
    "4568.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Daiichi Sankyo
    "8001.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Itochu
    "6178.T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Nihon M&A
    
    # ฮ่องกง (Hang Seng)
    "^HSI": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    "0700.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Tencent
    # --- Most Active VALUE + VOLUME (HKEX) ---
    "0941.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # China Mobile
    "1299.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # AIA
    "0388.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # HKEX
    "2318.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Ping An
    "1810.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Xiaomi
    "9988.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Alibaba
    "3690.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Meituan
    "9618.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # JD.com
    "9999.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # NetEase
    "0175.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Geely
    "2628.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # iShares A50 China ETF
    "0083.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Sino Land
    "0016.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Sun Hung Kai
    "0005.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # HSBC
    "0883.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # CNOOC
    "0857.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # PetroChina
    "0386.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Sinopec
    "1398.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # ICBC
    "0939.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # CCB
    "3988.HK": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Bank of China
    
    # สหรัฐอเมริกา (S&P500, หุ้นเดี่ยว)
    "^GSPC": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    "AAPL": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "MSFT": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    # --- Most Active VALUE + VOLUME (NASDAQ/NYSE) ---
    "NVDA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "TSLA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "AMZN": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "GOOGL": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "META": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "NFLX": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "AMD": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "AVGO": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "PLTR": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "INTC": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "BAC": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "JPM": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "V": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "WFC": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "SOFI": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "F": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "PFE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "T": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "CCL": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    "NU": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},
    
    # EU (DAX, STOXX50)
    "DAX": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    "^STOXX50E": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    # --- Most Active VALUE + VOLUME (DAX / Euronext / Swiss / LSE) ---
    "SAP.DE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # SAP
    "SIE.DE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Siemens
    "ALV.DE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Allianz
    "BMW.DE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # BMW
    "MBG.DE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Mercedes-Benz
    "VOW3.DE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Volkswagen
    "AIR.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Airbus
    "MC.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # LVMH
    "OR.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # L'Oréal
    "BNP.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # BNP Paribas
    "TTE.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # TotalEnergies
    "ASML.AS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # ASML
    "INGA.AS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # ING
    "ADYEN.AS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"}, # Adyen
    "NESN.SW": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Nestlé
    "NOVN.SW": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Novartis
    "ROG.SW": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Roche
    "UBSG.SW": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # UBS
    "AZN.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # AstraZeneca
    "SHEL.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},   # Shell

    # ============================================================
    # [v1.1] ตลาดเพิ่มเติมจาก VihokAI Symbol Database (symbols_master.json)
    # FX5.py จะ merge master DB ให้อัตโนมัติ แต่ใส่ไว้ที่นี่ด้วยเพื่อให้
    # FXCON5 เป็น superset ที่สมบูรณ์ (EA อ่าน CONFIG["symbols"] ตรง ๆ)
    # ============================================================

    # --- เกาหลีใต้ (KRX) — KOSPI / KOSDAQ ---
    "^KS11": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    "^KQ11": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},
    "005930.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Samsung Electronics
    "000660.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # SK Hynix
    "005380.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Hyundai Motor
    "000270.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Kia
    "051910.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # LG Chem
    "006400.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Samsung SDI
    "035420.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # NAVER
    "035720.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Kakao
    "005490.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # POSCO Holdings
    "105560.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # KB Financial
    "055550.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Shinhan Financial
    "068270.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Celltrion
    "207940.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Samsung Biologics
    "012450.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Hanwha Aerospace
    "373220.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # LG Energy Solution
    "259960.KS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Krafton

    # --- จีน (SSE / SZSE) ---
    "000001.SS": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},  # SSE Composite
    "000300.SS": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},  # CSI 300
    "399001.SZ": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},  # SZSE Component
    "601398.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # ICBC (A)
    "601939.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # China Construction Bank
    "601288.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Agricultural Bank of China
    "600519.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Kweichow Moutai
    "600036.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # China Merchants Bank
    "601857.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # PetroChina (A)
    "600028.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Sinopec (A)
    "601988.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Bank of China (A)
    "300750.SZ": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # CATL
    "002594.SZ": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # BYD
    "000858.SZ": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Wuliangye Yibin
    "601318.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Ping An Insurance (A)
    "600276.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Jiangsu Hengrui Medicine
    "688981.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # SMIC
    "601012.SS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # LONGi Green Energy

    # --- อังกฤษ (LSE) ---
    "^FTSE": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},      # FTSE 100
    "^FTMC": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},      # FTSE 250
    "HSBA.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # HSBC Holdings
    "ULVR.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Unilever
    "BP.L":   {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # BP plc
    "RIO.L":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Rio Tinto
    "BATS.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # British American Tobacco
    "GSK.L":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # GSK plc
    "DGE.L":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Diageo
    "REL.L":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # RELX plc
    "LSEG.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # London Stock Exchange Group
    "VOD.L":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Vodafone Group
    "BA.L":   {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # BAE Systems
    "LLOY.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Lloyds Banking
    "TSCO.L": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Tesco

    # --- เยอรมนี (XETRA) ---
    "^GDAXI":  {"type": "index", "direction": "BOTH", "data_source": "yfinance"},    # DAX
    "^MDAXI":  {"type": "index", "direction": "BOTH", "data_source": "yfinance"},    # MDAX
    "^TECDAX": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},    # TecDAX
    "BAS.DE":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # BASF SE
    "BAYN.DE": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # Bayer AG
    "DTE.DE":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # Deutsche Telekom
    "DBK.DE":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # Deutsche Bank
    "DB1.DE":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # Deutsche Börse
    "ADS.DE":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # Adidas AG
    "MRK.DE":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # Merck KGaA
    "IFX.DE":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},    # Infineon Technologies

    # --- ฝรั่งเศส (Euronext Paris) ---
    "^FCHI": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},      # CAC 40
    "^N100": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},      # Euronext 100
    "SAN.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Sanofi
    "CS.PA":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # AXA SA
    "SU.PA":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Schneider Electric
    "DG.PA":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Vinci SA
    "EL.PA":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # EssilorLuxottica
    "KER.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Kering SA
    "RMS.PA": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Hermès International
    "AI.PA":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},     # Air Liquide

    # --- อินเดีย (NSE / BSE) ---
    "^NSEI":    {"type": "index", "direction": "BOTH", "data_source": "yfinance"},   # NIFTY 50
    "^BSESN":   {"type": "index", "direction": "BOTH", "data_source": "yfinance"},   # BSE SENSEX
    "^NSEBANK": {"type": "index", "direction": "BOTH", "data_source": "yfinance"},   # BANK NIFTY
    "RELIANCE.NS":   {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Reliance Industries
    "TCS.NS":        {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Tata Consultancy
    "INFY.NS":       {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Infosys
    "HDFCBANK.NS":   {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # HDFC Bank
    "ICICIBANK.NS":  {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # ICICI Bank
    "SBIN.NS":       {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # State Bank of India
    "BHARTIARTL.NS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Bharti Airtel
    "ITC.NS":        {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # ITC Limited
    "HINDUNILVR.NS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Hindustan Unilever
    "LT.NS":         {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Larsen & Toubro
    "AXISBANK.NS":   {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Axis Bank
    "MARUTI.NS":     {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Maruti Suzuki
    "TATAMOTORS.NS": {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Tata Motors
    "WIPRO.NS":      {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Wipro
    "ADANIENT.NS":   {"type": "stock", "direction": "BOTH", "data_source": "yfinance"},  # Adani Enterprises

    # --- Commodity เพิ่มเติม (MT5) ---
    "XAGUSD":  {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Silver
    "XPTUSD":  {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Platinum
    "XPDUSD":  {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Palladium
    "USOUSD":  {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # WTI Crude Oil
    "UKOUSD":  {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Brent Crude Oil
    "NGAS":    {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Natural Gas
    "COPPER":  {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Copper
    "WHEAT":   {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Wheat
    "CORN":    {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Corn
    "SOYBEAN": {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Soybean
    "COFFEE":  {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Coffee
    "SUGAR":   {"type": "commodity", "direction": "BOTH", "data_source": "mt5"},     # Sugar

    # --- Crypto เพิ่มเติม (MT5) ---
    "BNBUSD": {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},         # BNB
    "DOGEUSD": {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},        # Dogecoin
    "TONUSD": {"type": "crypto", "direction": "BOTH", "data_source": "mt5"},         # Toncoin
}

# ========== 1b. รวม watchlist หุ้นจาก YfinanceImport.py เข้า SYMBOLS_CONFIG ==========
# แต่ละ symbol จะได้ metadata เพิ่ม:
#   market        = รหัสตลาด (TH, US, JP, HK, ... , FX, COMMODITY, CRYPTO)
#   category      = รหัสหมวดของหุ้น (ตั้งชื่อไม่ให้ชนกับ market group)
#   category_name = ชื่อหมวดที่ Dashboard ใช้แสดงเป็น optgroup
# ไม่ทับค่าที่มีอยู่เดิมใน FXCON5 (type/direction/data_source คงไว้)
STOCK_MARKET_INFO = {
    "TH": {"name": "หุ้นไทย (SET)", "short": "ไทย", "tag": "TH", "currency": "฿"},
    "US": {"name": "หุ้นสหรัฐอเมริกา (US)", "short": "สหรัฐฯ", "tag": "US", "currency": "$"},
}

# YfinanceImport.py ทำ WATCHLIST_TH.update(WATCHLIST_TH_MORE) และ
# WATCHLIST_US.update(WATCHLIST_US_MORE) ไปแล้วตอน import → แยกคืนเป็นหมวด
# "หลัก" กับ "เพิ่มเติม" เพื่อให้ Dashboard แสดงถูกหมวด
WATCHLIST_TH_EXTRA = dict(WATCHLIST_TH_MORE or {})
WATCHLIST_TH_CORE = {k: v for k, v in (WATCHLIST_TH or {}).items()
                     if k not in WATCHLIST_TH_EXTRA}
WATCHLIST_US_EXTRA = dict(WATCHLIST_US_MORE or {})
WATCHLIST_US_CORE = {k: v for k, v in (WATCHLIST_US or {}).items()
                     if k not in WATCHLIST_US_EXTRA}

# หมวดหุ้นที่นำเข้ามาจาก YfinanceImport.py (เรียงตามที่ Dashboard จะแสดง)
YFINANCE_STOCK_CATEGORIES = (
    ("th_set50", "TH", "หุ้นไทย SET50", WATCHLIST_TH_CORE),
    ("th_more", "TH", "หุ้นไทยเพิ่มเติม", WATCHLIST_TH_EXTRA),
    ("us_momentum", "US", "หุ้นสหรัฐฯ โมเมนตัมสูง", WATCHLIST_US_CORE),
    ("us_more", "US", "หุ้นสหรัฐฯ เพิ่มเติม", WATCHLIST_US_EXTRA),
)

_YFINANCE_IMPORTED_COUNTS = {}
for _cat_id, _market, _cat_name, _watchlist in YFINANCE_STOCK_CATEGORIES:
    _added = 0
    _tagged = 0
    for _sym, _display_name in (_watchlist or {}).items():
        _entry = SYMBOLS_CONFIG.get(_sym)
        if _entry is None:
            _entry = {
                "type": "stock",
                # หุ้นไทยเทรด Long Only (ไม่มี Short Sell) / หุ้น US เทรดได้สองทาง
                "direction": "BUY_ONLY" if _market == "TH" else "BOTH",
                "data_source": "yfinance",
            }
            SYMBOLS_CONFIG[_sym] = _entry
            _added += 1
        else:
            _entry.setdefault("type", "stock")
            _entry.setdefault("direction", "BUY_ONLY" if _market == "TH" else "BOTH")
            _entry.setdefault("data_source", "yfinance")
        # เติม metadata หมวดหมู่ (ถ้ามีอยู่แล้วไม่ทับ)
        if not _entry.get("market"):
            _entry["market"] = _market
            _tagged += 1
        _entry.setdefault("name", _display_name or _sym)
        if not _entry.get("category"):
            _entry["category"] = _cat_id
            _entry["category_name"] = _cat_name
    _YFINANCE_IMPORTED_COUNTS[_cat_id] = {"added": _added, "tagged": _tagged,
                                            "total": len(_watchlist or {})}

# ---- ป้ายชื่อตลาด/หมวดสำหรับ symbol เดิมใน FXCON5 ที่ยังไม่มี metadata ----
MARKET_LABELS = {
    "TH": "หุ้นไทย (SET)",
    "US": "หุ้นสหรัฐอเมริกา (US)",
    "JP": "ญี่ปุ่น (TSE)",
    "HK": "ฮ่องกง (HKEX)",
    "KR": "เกาหลีใต้ (KRX)",
    "CN": "จีน (SSE/SZSE)",
    "UK": "อังกฤษ (LSE)",
    "DE": "เยอรมนี (XETRA)",
    "FR": "ฝรั่งเศส (Euronext Paris)",
    "NL": "เนเธอร์แลนด์ (Euronext Amsterdam)",
    "CH": "สวิตเซอร์แลนด์ (SIX)",
    "IN": "อินเดีย (NSE/BSE)",
    "FX": "Forex",
    "COMMODITY": "Commodities",
    "CRYPTO": "Cryptocurrency",
    "OTHER": "อื่น ๆ",
}
MARKET_ORDER = ["TH", "US", "JP", "HK", "KR", "CN", "UK", "DE", "FR",
                "NL", "CH", "IN", "FX", "COMMODITY", "CRYPTO", "OTHER"]

_INDEX_MARKET = {
    "^N225": "JP", "^HSI": "HK", "^GSPC": "US", "^KS11": "KR", "^KQ11": "KR",
    "^SSE": "CN", "000001.SS": "CN", "000300.SS": "CN", "399001.SZ": "CN",
    "^FTSE": "UK", "^FTMC": "UK", "^GDAXI": "DE", "^MDAXI": "DE", "^TECDAX": "DE",
    "^FCHI": "FR", "^N100": "FR", "^NSEI": "IN", "^BSESN": "IN", "^NSEBANK": "IN",
    "^STOXX50E": "OTHER", "DAX": "DE",
}
_SUFFIX_MARKET = (
    (".BK", "TH"), (".T", "JP"), (".HK", "HK"), (".KS", "KR"), (".KQ", "KR"),
    (".SS", "CN"), (".SZ", "CN"), (".L", "UK"), (".DE", "DE"), (".PA", "FR"),
    (".AS", "NL"), (".SW", "CH"), (".NS", "IN"),
)

def _infer_symbol_market(symbol, cfg):
    """เดาตลาดจาก metadata/ชนิดสินทรัพย์/ชื่อ ticker (ใช้เมื่อยังไม่ติดป้าย)"""
    known = cfg.get("market")
    if known:
        return known
    asset_type = cfg.get("type", "forex")
    if asset_type == "forex":
        return "FX"
    if asset_type == "commodity":
        return "COMMODITY"
    if asset_type == "crypto":
        return "CRYPTO"
    if symbol in _INDEX_MARKET:
        return _INDEX_MARKET[symbol]
    if symbol.startswith("^"):
        return "OTHER"
    for suffix, market in _SUFFIX_MARKET:
        if symbol.endswith(suffix):
            return market
    return "US" if asset_type == "stock" else "OTHER"

def _category_for_symbol(symbol, cfg, market):
    """คืน (category_id, category_name) ของ symbol"""
    if cfg.get("category"):
        return cfg["category"], cfg.get("category_name") or cfg["category"]
    asset_type = cfg.get("type", "forex")
    if asset_type == "index":
        return f"{market.lower()}_index", "ดัชนี"
    if asset_type == "stock":
        if market == "TH":
            return "th_other", "หุ้นไทยอื่น ๆ"
        if market == "US":
            return "us_other", "หุ้นสหรัฐฯ อื่น ๆ"
        return f"{market.lower()}_stock", "หุ้น"
    if asset_type == "forex":
        return "fx", "Forex"
    if asset_type == "commodity":
        return "commodity", "Commodity"
    if asset_type == "crypto":
        return "crypto", "Crypto"
    return "other", "อื่น ๆ"

def get_symbol_groups(symbols_config=None, allowed_symbols=None):
    """
    จัดกลุ่ม symbol ตามตลาด -> หมวดย่อย -> รายการ symbol
    โครงสร้างที่คืน: [
        {"market": "TH", "label": "หุ้นไทย (SET)", "categories": [
            {"id": "th_set50", "label": "หุ้นไทย SET50", "symbols": ["ADVANC.BK", ...]},
        ]},
    ]
    Dashboard ใช้ฟังก์ชันนี้สร้าง <optgroup> แยกตลาด/หมวดหุ้น
    """
    source = symbols_config if symbols_config is not None else SYMBOLS_CONFIG
    allowed = set(allowed_symbols) if allowed_symbols is not None else None
    grouped = {}
    for sym, cfg in source.items():
        if allowed is not None and sym not in allowed:
            continue
        if not isinstance(cfg, dict):
            continue
        market = _infer_symbol_market(sym, cfg)
        cat_id, cat_name = _category_for_symbol(sym, cfg, market)
        market_bucket = grouped.setdefault(
            market, {"market": market,
                     "label": MARKET_LABELS.get(market, market),
                     "categories": {}})
        cat_bucket = market_bucket["categories"].setdefault(
            cat_id, {"id": cat_id, "label": cat_name, "symbols": []})
        cat_bucket["symbols"].append(sym)

    order = {m: i for i, m in enumerate(MARKET_ORDER)}
    result = []
    for market in sorted(grouped, key=lambda m: (order.get(m, len(order)), m)):
        bucket = grouped[market]
        result.append({
            "market": market,
            "label": bucket["label"],
            "categories": list(bucket["categories"].values()),
        })
    return result

def get_symbol_group_summary(symbols_config=None):
    """สรุปจำนวน symbol ต่อตลาด/หมวด (สำหรับ log หรือ API)"""
    summary = []
    total = 0
    for market in get_symbol_groups(symbols_config):
        cats = []
        market_total = 0
        for cat in market["categories"]:
            count = len(cat["symbols"])
            market_total += count
            cats.append({"id": cat["id"], "label": cat["label"], "count": count})
        total += market_total
        summary.append({"market": market["market"], "label": market["label"],
                        "count": market_total, "categories": cats})
    return {"total": total, "markets": summary}

print("[YfinanceImport] new=%d tagged=%d total=%d symbols" % (
    sum(c["added"] for c in _YFINANCE_IMPORTED_COUNTS.values()),
    sum(c["tagged"] for c in _YFINANCE_IMPORTED_COUNTS.values()),
    len(SYMBOLS_CONFIG)))

# ========== 2. พารามิเตอร์เฉพาะประเภทสินทรัพย์ ==========
ASSET_PARAMS = {
    "forex": {
        "min_sl_pips": 15,
        "point_multiplier": 10,
        "lot_step": 0.01,
        "min_lot": 0.01,
    },
    "stock": {
        "min_sl_points": 0.50,       # หน่วยราคาขั้นต่ำสำหรับ SL (บาท, USD, เยน)
        "lot_step": 100,             # จำนวนหุ้นต่อการเพิ่มครั้งละ 100 หุ้น
        "min_shares": 100,
    },
    "index": {
        "min_sl_points": 5.0,        # จุดดัชนี
        "lot_step": 1,
        "min_contracts": 1,
    },
    "commodity": {
        "min_sl_pips": 250,          # ทองคำ
        "point_multiplier": 10,
        "lot_step": 0.01,
        "min_lot": 0.01,
    },
    "crypto": {
        "min_sl_points": 50.0,
        "lot_step": 0.001,
        "min_lot": 0.001,
    }
}

# ========== 3. ทิศทางรวม (Global Override) ==========
GLOBAL_DIRECTION = "PER_SYMBOL"   # ตัวเลือก: "PER_SYMBOL", "BUY_ONLY", "SELL_ONLY", "BOTH"

# ========== 4. การตั้งค่าหลักของบอท ==========
CONFIG = {
    "magic": 654321,
    "lot_size": 0.01,            # [v3.9] base volume fallback (เดิม 1 — เสี่ยงถ้า FX5.py main ใช้)
    # [v3.7 RISK REDUCTION] ลด overtrade — พอร์ต ~100k เดิม lot 4-7 ต่อไม้ เสี่ยงสูงมาก
    "max_lot": 0.5,            # [v3.9] เพดาน lot ต่อออเดอร์ Forex/Commodity (เดิม 2)
    
    "use_min_sl": True,
    "use_risk_based_sizing": True,
    "risk_per_trade": 0.005,     # [v3.7] เสี่ยง 0.5% ต่อไม้ (เดิม 1.5% = 3x เกิน)

    "max_positions": 5,          # [v3.9] เปิดพร้อมกันสูงสุด 5 ไม้ (เดิม 0 = ไม่จำกัด)
    "max_positions_total": 5,    # [v3.9] เพดานรวมทั้งพอร์ต
    "max_positions_per_symbol": 1,   # [v3.7] 1 symbol ต่อ 1 ไม้
    "max_positions_same_direction": 2,   # [v3.9] ไม้ทิศทางเดียวกันสูงสุด 2 (กัน correlated basket)
    
    "max_spread": 20000,
    "max_spread_atr_ratio": 20,
    # [v3.9] M1 signal กับ TP 2.5R ไกลเกินไป (ประวัติจริง 19/20 โดน SL)
    "risk_reward": 1.5,
    "max_rr": 2.5,
    "min_score": 4,
    "trade_cooldown_sec": 60,
    "signal_fresh_minutes": 2.0,
    
    "session_filter": False,
    "london_start": "07:00",
    "london_end": "16:00",
    "ny_start": "12:00",
    "ny_end": "21:00",
    
    "use_partial_profit": True,     # [v3.9] ปิดครึ่งไม้ที่ 1R + ย้าย SL ไป breakeven
    "trailing_activation_rr": 1.5,
    "trailing_atr_mult": 2.0,
    "close_on_reversal": False,
    "use_smc_trailing": False,
    "trailing_lookback": 15,
    
    # Legacy (Candlestick + SMC)
    "use_legacy": True,
    "legacy_weight": 0.25,
    "legacy_min_score": 4,

    # fx-candlestick-system v1 (candlestick_scanner5) — EA integration
    "use_candlestick_ea": True,              # FX5_EA อ่านสัญญาณ candlestick v1
    "candlestick_ea_weight": 0.25,           # agree=boost / opposite=penalty
    "candlestick_min_reliability": "Low",    # Low | Low/Moderate | Moderate | High
    "candlestick_use_filters": False,        # เปิด trend/volatility/volume filter ของ v1
    "use_candlestick_signal_file": False,    # True = อ่านไฟล์จาก publish_ea_signal() ก่อน
    "use_favorite": True,
    "use_bullish": True,
    "use_bearish": True,
    "use_confirmation": True,
    "use_institutional": True,
    "use_volume_confirm": False,
    "use_atr_filter": True,
    "use_trend_filter": True,
    "fast_ma": 21,
    "slow_ma": 55,
    "ma_method": "EMA",
    "atr_period": 14,
    "atr_threshold_points": 80,
    "weight_bos": 3,
    "weight_choch": 3,
    "weight_sweep": 2,
    "weight_ob": 3,
    "weight_fvg": 2,
    "weight_trend": 3,
    "weight_candle": 4,
    "require_htf_bias": True,
    "require_liquidity_sweep": False,
    "require_bos_or_choch": False,       # [v3.9 MEDIUM] เดิม True
    "require_ob_or_fvg": False,          # [v3.9 MEDIUM] เดิม True
    "pinbar_strength_min": 1.2,
    "candle_patterns": ["BullEng","BearEng","Hammer","Pierce","DarkC","MStar","EStar"],
    
    # Differential Equations
    "use_diffeq": True,
    "weight_diffeq": 0.40,
    "diffeq_confidence_min": 25,
    "use_diffeq_indicators": True,       # difgeq_all_indicators -> external signal
    
    # Quantum Engine
    "use_quantum": True,
    "weight_quantum": 0.40,
    "quantum_confidence_min": 25,
    
    # Technical Analyzer
    "use_technical": True,
    "weight_technical": 0.30,
    "technical_confidence_min": 25,
    "technical_min_score": 0.25,
    
    # Quantum All Indicators (optional)
    "use_quantum_all": False,
    "weight_quantum_all": 0.10,
    "quantum_all_confidence_min": 40,
    
    # OnChain (crypto)
    "use_onchain": True,
    "weight_onchain": 0.05,
    "onchain_confidence_min": 40,
    
    # AI Bridge (vihokai-siri) — ปิด AI ชั่วคราวได้โดยไม่ต้องแก้โค้ด
    # - fx5_ai_enabled=False หรือ env FX5_AI_ENABLED=0 → ข้าม AI ทั้งหมด (ใช้ rule ล้วน)
    # - ai_min_score_to_call → ไม่เสียเงินเรียก AI เมื่อ conf ต่ำกว่านี้ (AI มักตอบ weak อยู่ดี)
    # ⏸️ 2026-09-22: False = พัก AI ชั่วคราว (บัญชี Fireworks suspended 412 — เหลือ GLM+Luna)
    #    เปิดใหม่: เปลี่ยนเป็น True เมื่อแก้บิล fireworks.ai แล้ว
    "fx5_ai_enabled": False,
    "ai_min_score_to_call": 60,
    
    # การรวมสัญญาณ
    "combine_threshold": 0.30,
    "combine_mode": "WEIGHTED_AVERAGE",
    
    # Advanced Scanner
    "use_advanced_scanner": True,
    "scanner_mode": "CONFLICT_RESOLVE",
    "scanner_weight": 1.2,
    "legacy_weight_scanner": 0.4,
    "weight_high": 4.0,
    "weight_moderate": 2.5,
    "weight_low_moderate": 1.5,
    "weight_low": 0.7,
    "reversal_multiplier": 1.8,
    "continuation_multiplier": 1.2,
    "require_reversal_only": False,
    "min_reliability": "Moderate",
    "scanner_debug": True,
    
    # Math Enhancements
    "use_math_enhance": True,
    "weight_accel": 2,
    "weight_curvature": 2,
    "use_kalman_trend": True,
    "use_cycle_adaptive": True,
    "kalman_process_variance": 1e-4,
    "kalman_measurement_variance": 0.03,
    
    # TP Mode
    "tp_mode": "FIXED",
    "tp_atr_mult": 2.0,
    "auto_switch_tp": True,
    "max_tp_pct_forex": 0.012,
    "max_tp_pct_gold": 0.04,
    
    # การเปิดออเดอร์
    "enable_new_orders": True,
    "delete_pending_on_start": False,
    "use_market_orders": True,
    "order_mode": "MARKET_ONLY",
    "pending_atr_buffer": 0.3,
    "pending_expire_minutes": 60,
    "bos_choch_lookback": 5,             # [v3.9 MEDIUM] ตรวจ BOS/CHOCH/OB/FVG ย้อนหลัง 5 แท่ง

    # =========================================================
    # REALTIME MOST ACTIVE SCANNER — AI ตรวจจับหุ้น Most Active
    # VALUE (มูลค่าซื้อขาย) + VOLUME (ปริมาณ) รายวัน เอง
    # โหมด "-- Most Active VALUE + VOLUME" (FXCON5 line ~122)
    # scanner เติมหุ้นใหม่เข้า SYMBOLS_CONFIG แบบ merge ไม่ลบของเดิม
    # ไฟล์ state: bot_states/most_active_state.json (AI_EA อ่านต่อได้)
    # =========================================================
    "use_most_active_scanner": True,      # เปิดระบบ realtime
    "most_active_rescan_hours": 24,       # สแกนใหม่ทุก 24 ชม.
    "most_active_count": 10,              # Top N ตาม VALUE + Top N ตาม VOLUME ต่อตลาด
    "most_active_markets": ["thai", "japan", "hk", "usa", "eu"],

    # =========================================================
    # MPN.py (SmartMoneyEA) INTEGRATION — ใช้ใน FX5.py
    # ---------------------------------------------------------
    # MPN.py = SMC engine (BOS/CHOCH/MSS/FVG/OB/Liquidity/Fib/VWAP/POC)
    #          + WeightedStrategy30Candle + Candlestick Scanner
    # =========================================================
    "use_mpn": True,                     # เปิดใช้ MPN.py SmartMoneyEA ใน FX5
    "weight_mpn": 0.30,                  # น้ำหนักสัญญาณ MPN ใน combine
    "mpn_confidence_min": 50,            # [v3.9 MEDIUM] confidence ขั้นต่ำของ MPN signal

    # --- FX5.py compatibility aliases (FXCON5 ไม่มี key เหล่านี้) ---
    "weight_legacy": 0.25,               # = legacy_weight (FX5 อ่านชื่อนี้)
    "use_cost_model": False,
    "cost_n_events": 1000,
    "cost_sl_mult": 1.5,
    "use_de_core": False,
    "weight_de_core": 0.15,
    "de_confidence_min": 40,
    "use_global_scan": False,
    "weight_global_scan": 0.10,
    "gscan_confidence_min": 40,
    "stock_default_shares": 100,
    "index_default_contracts": 1,

    # =========================================================
    # FX5_EA.PY COMPATIBILITY — keys ที่ EA อ่านแต่ FXCON5 ไม่มี
    # (เดิม EA ได้ค่า default จาก .get() — ใส่ให้ครบเพื่อให้
    #  FXCON5 เป็น superset ที่ใช้ได้ทั้ง FX5.py และ FX5_EA.PY)
    # =========================================================
    # --- symbol list (EA ใช้ CONFIG["symbols"] โดยตรง) ---
    "symbols": [
        # Forex (MT5)
        "EURUSD", "GBPUSD", "AUDUSD", "USDJPY", "EURGBP", "EURAUD",
        "GBPAUD", "USDCAD", "NZDUSD", "AUDCAD", "CADJPY", "CHFJPY",
        "EURCAD", "GBPJPY", "USDCHF", "USDCNH", "USDSEK", "USDSGD",
        "EURJPY", "AUDJPY", "NZDJPY", "AUDNZD", "GBPCAD", "USDTHB",
        # Commodity
        "XAUUSD",
        # ============================================================
        # Cryptocurrencies (MT5 broker CFDs) — ต้องมีใน SYMBOLS_CONFIG
        # ด้านบน (type=crypto, data_source=mt5) เพื่อให้ EA รู้จัก type
        # ถ้าโบรกเกอร์ไม่มีคู่นี้ mt5.symbol_select จะ fail → ข้ามอัตโนมัติ
        # ============================================================
        "BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "ADAUSD", "DOTUSD",
        "UNIUSD", "LTCUSD", "BCHUSD", "LINKUSD", "MATICUSD", "AVAXUSD",
        # หุ้นไทย (SET) — Long Only · Most Active Value + Volume (SET100)
        "SET50.BK", "ADVANC.BK", "PTT.BK",
        "KBANK.BK", "CPALL.BK", "AOT.BK", "PTTGC.BK", "SCB.BK", "TOP.BK",
        "IVL.BK", "BBL.BK", "BDMS.BK", "CRC.BK",
        "BANPU.BK", "GULF.BK", "TRUE.BK", "KTB.BK", "BA.BK", "IRPC.BK",
        "STA.BK", "RBF.BK", "EA.BK",
        # ญี่ปุ่น — Most Active (TSE / Prime)
        "^N225",
        "7203.T", "6758.T", "9984.T", "8306.T", "9432.T", "6501.T",
        "6861.T", "8316.T", "9433.T", "6752.T", "7267.T", "8411.T",
        "8035.T", "4063.T", "6702.T", "7974.T", "6954.T", "4502.T",
        "6902.T", "6503.T", "4568.T", "8001.T", "6178.T",
        # ฮ่องกง — Most Active (HKEX)
        "^HSI",
        "0700.HK", "0941.HK", "1299.HK", "0388.HK", "2318.HK", "1810.HK",
        "9988.HK", "3690.HK", "9618.HK", "9999.HK", "0175.HK", "2628.HK",
        "0083.HK", "0016.HK", "0005.HK", "0883.HK", "0857.HK", "0386.HK",
        "1398.HK", "0939.HK", "3988.HK",
        # สหรัฐอเมริกา — Most Active (NASDAQ/NYSE)
        "^GSPC",
        "AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "NFLX",
        "AMD", "AVGO", "PLTR", "INTC", "BAC", "JPM", "V", "WFC", "SOFI",
        "F", "PFE", "T", "CCL", "NU",
        # EU — Most Active (DAX / Euronext / Swiss / LSE)
        "DAX", "^STOXX50E",
        "SAP.DE", "SIE.DE", "ALV.DE", "BMW.DE", "MBG.DE", "VOW3.DE",
        "AIR.PA", "MC.PA", "OR.PA", "BNP.PA", "TTE.PA",
        "ASML.AS", "INGA.AS", "ADYEN.AS",
        "NESN.SW", "NOVN.SW", "ROG.SW", "UBSG.SW",
        "AZN.L", "SHEL.L",

        # ============================================================
        # [v1.1] ตลาดเพิ่มเติมจาก VihokAI Symbol Database (symbols_master.json)
        # ============================================================
        # เกาหลีใต้ (KRX)
        "^KS11", "^KQ11",
        "005930.KS", "000660.KS", "005380.KS", "000270.KS", "051910.KS",
        "006400.KS", "035420.KS", "035720.KS", "005490.KS", "105560.KS",
        "055550.KS", "068270.KS", "207940.KS", "012450.KS", "373220.KS",
        "259960.KS",
        # จีน (SSE / SZSE)
        "000001.SS", "000300.SS", "399001.SZ",
        "601398.SS", "601939.SS", "601288.SS", "600519.SS", "600036.SS",
        "601857.SS", "600028.SS", "601988.SS", "300750.SZ", "002594.SZ",
        "000858.SZ", "601318.SS", "600276.SS", "688981.SS", "601012.SS",
        # อังกฤษ (LSE)
        "^FTSE", "^FTMC",
        "HSBA.L", "ULVR.L", "BP.L", "RIO.L", "BATS.L", "GSK.L", "DGE.L",
        "REL.L", "LSEG.L", "VOD.L", "BA.L", "LLOY.L", "TSCO.L",
        # เยอรมนี (XETRA)
        "^GDAXI", "^MDAXI", "^TECDAX",
        "BAS.DE", "BAYN.DE", "DTE.DE", "DBK.DE", "DB1.DE", "ADS.DE",
        "MRK.DE", "IFX.DE",
        # ฝรั่งเศส (Euronext Paris)
        "^FCHI", "^N100",
        "SAN.PA", "CS.PA", "SU.PA", "DG.PA", "EL.PA", "KER.PA", "RMS.PA",
        "AI.PA",
        # อินเดีย (NSE / BSE)
        "^NSEI", "^BSESN", "^NSEBANK",
        "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
        "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "HINDUNILVR.NS", "LT.NS",
        "AXISBANK.NS", "MARUTI.NS", "TATAMOTORS.NS", "WIPRO.NS", "ADANIENT.NS",
        # Commodity เพิ่มเติม (MT5)
        "XAGUSD", "XPTUSD", "XPDUSD", "USOUSD", "UKOUSD", "NGAS",
        "COPPER", "WHEAT", "CORN", "SOYBEAN", "COFFEE", "SUGAR",
        # Crypto เพิ่มเติม (MT5)
        "BNBUSD", "DOGEUSD", "TONUSD",
    ],

    # --- Risk / SL (EA ใช้ค่าเหล่านี้) ---
    "risk_base": "equity",               # 'equity' | 'balance' | 'free_margin'
    "risk_per_trade_xau": 0.005,         # [v3.7] ทองคำเสี่ยง 0.5% ต่อไม้ (เดิม 1.5%)
    "risk_per_trade_crypto": 0.003,      # [v3.7] crypto เสี่ยง 0.3% ต่อไม้ (เดิม 1.0%)
    "sl_atr_mult": 1.5,                  # SL = ATR × 1.5 (กลาง ๆ ระหว่าง 1.2–2.0)
    "sl_atr_mult_crypto": 2.0,           # crypto ผันผวนสูง → SL กว้างขึ้น
    "min_confidence": 50,                # [v3.9 MEDIUM] confidence ขั้นต่ำ (%) (โหมดกลาง)
    "crypto_max_lot": 0.05,              # [v3.7] เพดาน lot ต่อออเดอร์ crypto (เดิม 0.10)

    # [v3.8] Higher-timeframe trend filter — กรองสัญญาณ M1 ที่สวน trend TF ใหญ่
    "entry_htf_filter": True,           # True = ต้องเทรดตาม trend M15 เท่านั้น
    "entry_htf_timeframe": "M15",
    "entry_htf_ema_fast": 20,
    "entry_htf_ema_slow": 50,

    # --- Position management (EA) ---
    "pyramid": False,                    # [v3.7] ห้ามเปิดเพิ่ม symbol เดิม (เดิม True)
    "manage_manual_orders": False,       # จัดการออเดอร์ manual (magic=0) ด้วยหรือไม่
    "use_external_signals": True,        # เปิดใช้ Technical/Quantum/DiffEq/Harmonic

    # =========================================================
    # VIHOKAI SYMBOL DATABASE (symbols_master.json) — v1.1
    # ---------------------------------------------------------
    # FX5.py จะ merge master DB (285 symbols / 13 ตลาด) เข้า
    # SYMBOLS_CONFIG อัตโนมัติตอน import (ไม่ทับของเดิมในไฟล์นี้)
    # ตั้ง use_symbol_db=False เพื่อปิด และใช้เฉพาะลิสต์ใน FXCON5
    # =========================================================
    "use_symbol_db": True,               # merge symbols_master.json เข้า SYMBOLS_CONFIG
    "symbol_db_verbose": True,           # พิมพ์สรุปตอน sync
    "symbol_db_path": "",                # "" = ค้นหาอัตโนมัติ (ดู _find_symbol_db ใน FX5.py)

    "debug": True,
}

# ========== 5. ติดป้าย market/category ให้ทุก symbol + sync เข้า CONFIG["symbols"] ==========
# symbol เดิมใน FXCON5 ไม่มี market/category → เติมให้ครบเพื่อให้ Dashboard
# จัดกลุ่มได้ทุกตัว (ไม่ใช่แค่หุ้นที่นำเข้าจาก YfinanceImport)
for _sym, _cfg in SYMBOLS_CONFIG.items():
    if not isinstance(_cfg, dict):
        continue
    if not _cfg.get("market"):
        _cfg["market"] = _infer_symbol_market(_sym, _cfg)
    if not _cfg.get("category"):
        _category_id, _category_name = _category_for_symbol(
            _sym, _cfg, _cfg["market"])
        _cfg["category"] = _category_id
        _cfg["category_name"] = _category_name

# ให้รายการ symbol ที่ trading engine (FX5.py / FX5_EA.PY) วนอ่านครบทุกตัว
# รวมหุ้นที่นำเข้าจาก YfinanceImport.py ด้วย
if isinstance(CONFIG.get("symbols"), list):
    _known_symbols = set(CONFIG["symbols"])
    for _sym in SYMBOLS_CONFIG:
        if _sym not in _known_symbols:
            CONFIG["symbols"].append(_sym)
            _known_symbols.add(_sym)