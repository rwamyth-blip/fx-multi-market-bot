import sqlite3,json
class SQLiteStore:
    def __init__(self,path="data/candle_patterns.db"):
        self.conn=sqlite3.connect(path); self.conn.execute("CREATE TABLE IF NOT EXISTS signals(idx INT,pattern TEXT,direction INT,score REAL,payload TEXT)")
    def save(self,signals):
        self.conn.executemany("INSERT INTO signals VALUES(?,?,?,?,?)",[(s["index"],s["pattern"],s["direction"],s.get("confluence",0),json.dumps(s)) for s in signals]); self.conn.commit()
