import json
import sqlite3
from pathlib import Path
import MetaTrader5 as mt5

DB = Path(__file__).resolve().parents[1] / "data" / "market.sqlite3"
FRAMES = {k: getattr(mt5, "TIMEFRAME_"+k) for k in ("M1","M5","M15","M30","H1","H4","D1")}

from quote_reader import lock

def _candles(symbol="EURUSD", timeframe="H1", count=500, start_pos=0):
    if timeframe not in FRAMES or not 1 <= count <= 10000 or start_pos not in (0,1):
        raise ValueError("Invalid timeframe or count")
    try:
        if not mt5.initialize(path=r"C:\Program Files\MetaTrader 5\terminal64.exe", timeout=10000):
            return {"ok":False,"error":str(mt5.last_error()),"bars":[]}
        if not getattr(mt5.terminal_info(),"connected",False):
            return {"ok":False,"error":"Terminal disconnected","bars":[]}
        if not mt5.symbol_select(symbol,True): return {"ok":False,"error":"Symbol unavailable","bars":[]}
        rates=mt5.copy_rates_from_pos(symbol,FRAMES[timeframe],start_pos,count)
        if rates is None or len(rates)==0:
            return {"ok":False,"error":str(mt5.last_error()),"bars":[]}
        bars=[{k:r[k].item() for k in rates.dtype.names} for r in rates]
        DB.parent.mkdir(exist_ok=True)
        with sqlite3.connect(DB) as db:
            db.execute("CREATE TABLE IF NOT EXISTS candles(symbol TEXT, timeframe TEXT, time INTEGER, open REAL, high REAL, low REAL, close REAL, tick_volume INTEGER, PRIMARY KEY(symbol,timeframe,time))")
            db.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?)",[(symbol,timeframe,b["time"],b["open"],b["high"],b["low"],b["close"],b["tick_volume"]) for b in bars])
        return {"ok":True,"source":"MT5","symbol":symbol,"timeframe":timeframe,"bars":bars}
    finally:
        mt5.shutdown()

def candles(symbol="EURUSD", timeframe="H1", count=500, start_pos=0):
    with lock: return _candles(symbol,timeframe,count,start_pos)

if __name__=="__main__":
    result=candles()
    print(json.dumps({k:v for k,v in result.items() if k!="bars"} | {"count":len(result["bars"])}))
