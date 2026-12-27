import math, statistics, threading, time
from mt5_reader import candles
from strategy_engine import evaluate
from desk_reader import symbol_catalog
from itertools import combinations
lock=threading.Lock()
state={"status":"starting","results":{},"correlations":{}}
def consensus(rows):
    weights={"Q01":1,"Q02":1,"Q03":1,"Q04":1,"Q05":1,"Q07":1.5,"Q08":1.5,"Q09":1}
    total=0.; score=0.
    for r in rows:
        w=weights.get(r.get("id"),0)
        total+=w
        score+=w*{"HAUSSIER":1,"BAISSIER":-1}.get(r.get("signal"),0)
    v=score/total if total else 0
    return {"score":v,"direction":"BUY" if v>=.5 else "SELL" if v<=-.5 else "NEUTRE","method":"heuristic weights; not probability"}
def returns(b):
    return {y["time"]:math.log(y["close"]/x["close"]) for x,y in zip(b,b[1:]) if y["time"]-x["time"]==900 and min(x["close"],y["close"])>0}
def correlation(a,b):
    keys=sorted(a.keys() & b.keys())
    if len(keys)<30:return {"n":len(keys),"r":None}
    try:r=statistics.correlation([a[k] for k in keys],[b[k] for k in keys])
    except statistics.StatisticsError:r=None
    return {"n":len(keys),"r":r}
def snapshot():
    import copy
    with lock:return copy.deepcopy(state)
def loop():
    while True:
        try:
            catalog=symbol_catalog()
            symbols=[x["symbol"] for x in catalog["symbols"]]
            with lock:state.update(status="running",total=len(symbols),processed=0)
            series={}
            for i,x in enumerate(catalog["symbols"]):
                s=x["symbol"]
                try:
                    d=candles(s,"M15",500,start_pos=1)
                    if not d.get("ok"):raise ValueError(d.get("error","MT5"))
                    b=sorted(d["bars"],key=lambda x:x["time"])
                    if len(b)<300:raise ValueError("insufficient history")
                    rows=evaluate(b)
                    result={"ok":True,"last_bar":b[-1]["time"],"strategies":rows,"consensus":consensus(rows),"group":x["group"],"close":b[-1]["close"],"spark":[z["close"] for z in b[-48:]],"change":100*(b[-1]["close"]/b[-97]["close"]-1),"atr_ratio":next(r["metrics"]["ratio"] for r in rows if r["id"]=="Q06"),"updated":time.time()}
                    if s in ("EURUSD","GBPJPY","GER40.cash","XAUEUR"):series[s]=returns(b)
                except Exception as e:result={"ok":False,"error":str(e),"updated":time.time()}
                with lock:
                    state["results"][s]=result
                    state["processed"]=i+1
                if (i+1)%10==0:time.sleep(2)
            with lock:state.update(status="ready",correlations={a+"|"+b:correlation(series[a],series[b]) for a,b in combinations(series,2)},updated=time.time())
        except Exception as e:
            with lock:state.update(status="error",error=str(e))
        time.sleep(180)
def start():
    threading.Thread(target=loop,daemon=True,name="universe-scanner").start()
