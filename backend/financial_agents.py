import time,math,statistics as st,sqlite3,json,threading
from pathlib import Path
from mt5_reader import candles
from strategy_engine import evaluate
from backtest_engine import simulate
from ollama_reader import snapshot as ai
from finbert_reader import sentiment
from semantic_memory import remember
DB=Path(__file__).with_name("financial_agents.sqlite")
state={"ok":True,"status":"starting","agents":[]}
def cycle():
    global state
    d=candles("EURUSD","H1",500,start_pos=1)
    if not d["ok"]: raise RuntimeError(d["error"])
    b=sorted(d["bars"],key=lambda x:x["time"])
    c=[x["close"] for x in b];r=[math.log(y/x) for x,y in zip(c,c[1:])]
    rows=evaluate(b)
    quant=dict(mean_return=st.mean(r),hourly_volatility=st.stdev(r),observations=len(r))
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS cycles(t INTEGER PRIMARY KEY,payload TEXT)")
        db.execute("INSERT OR REPLACE INTO cycles VALUES(?,?)",(b[-1]["time"],json.dumps(dict(quant=quant,strategies=rows))))
        count=db.execute("SELECT COUNT(*) FROM cycles").fetchone()[0]
    try:
        indexed=remember("EURUSD-H1-"+str(b[-1]["time"]),json.dumps(dict(symbol="EURUSD",frame="H1",quant=quant,strategies=rows),ensure_ascii=False))
        semantic={"status":"ready","model":"bge-m3","indexed":indexed}
    except Exception as e: semantic={"status":"unavailable","error":str(e)}
    # Same chronological simulation as the Backtest page, with illustrative costs.
    test=simulate(b,2,1,1)
    lab={"method":"next open to next close; hypothetical round-trip cost 4 bps; research only","bars":test["bars"],"opportunities":test["opportunities"],"strategies":{row["id"]:{k:v for k,v in row["all"].items() if k!="curve"} for row in test["strategies"]}}
    peak=c[0];dd=0
    for p in c:
        peak=max(peak,p);dd=max(dd,1-p/peak)
    state=dict(ok=True,status="ready",updated=time.time(),agents=[
        dict(name="Quant Math",status="ready",data=quant),
        dict(name="Senior Finance",status="local_analysis",data=ai(False)),
        dict(name="Deep Memory",status="sqlite_ready",data={"stored_cycles":count,"semantic_search":semantic}),
        dict(name="Strategy Lab",status="research_only",data=lab),
        dict(name="Risk Master",status="research_only",data={"market_drawdown":dd,"execution":"locked","account_risk":"not_validated"}),
        dict(name="FinBERT",**sentiment())])
def loop():
    global state
    while True:
        try: cycle()
        except Exception as e: state=dict(ok=False,status="error",error=str(e),agents=[])
        time.sleep(180)
threading.Thread(target=loop,daemon=True).start()
def snapshot(): return state
