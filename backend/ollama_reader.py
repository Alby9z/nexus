import json,urllib.request,threading,sqlite3,time,statistics
from pathlib import Path
from datetime import datetime,timezone
from mt5_reader import candles
MODEL="qwen3:30b-a3b-instruct-2507-q4_K_M"  # le meme que JARVIS
DB=Path(__file__).with_name("analysis_memory.sqlite")
state={"status":"idle"}
lock=threading.Lock()
def request(path,payload=None,timeout=5):
    data=json.dumps(payload).encode() if payload is not None else None
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434"+path,data=data,headers={"Content-Type":"application/json"}),timeout=timeout) as r:
        return json.load(r)
def journal(result):
    with sqlite3.connect(DB) as c:
        c.execute("CREATE TABLE IF NOT EXISTS analyses (id INTEGER PRIMARY KEY, created TEXT, status TEXT, payload TEXT)")
        c.execute("INSERT INTO analyses(created,status,payload) VALUES(?,?,?)",(datetime.now(timezone.utc).isoformat(),result["status"],json.dumps(result,ensure_ascii=False)))
def history():
    with sqlite3.connect(DB) as c:
        c.execute("CREATE TABLE IF NOT EXISTS analyses (id INTEGER PRIMARY KEY, created TEXT, status TEXT, payload TEXT)")
        return [json.loads(r[0]) for r in c.execute("SELECT payload FROM analyses ORDER BY id DESC LIMIT 10")]
def run(bars):
    try:
        closes=[float(b["close"]) for b in bars]
        features={"symbol":"EURUSD","frame":"H1","count":len(bars),"last_utc":datetime.fromtimestamp(bars[-1]["time"],timezone.utc).isoformat(),"close":closes[-1],"change_pct":round(100*(closes[-1]/closes[0]-1),5),"sma20":statistics.mean(closes[-20:]),"sma50":statistics.mean(closes[-50:]),"high":max(b["high"] for b in bars),"low":min(b["low"] for b in bars),"mean_range":statistics.mean(b["high"]-b["low"] for b in bars)}
        prompt="Reponds uniquement en JSON final en francais, avec les champs tendance, volatilite, limites. Utilise exclusivement ces statistiques calculees. Aucun ordre ni prediction. "+json.dumps(features)
        d=request("/api/generate",{"model":MODEL,"prompt":prompt,"format":"json","stream":False,"think":False,"keep_alive":"30m","options":{"num_ctx":12288,"num_predict":1200,"temperature":0.1}},180)
        a=json.loads(d["response"])
        if not isinstance(a,dict) or not all(isinstance(a.get(k),str) and a[k].strip() for k in ("tendance","volatilite","limites")): raise ValueError("Invalid analysis schema")
        result={"status":"done","analysis":"\n".join(k.capitalize()+": "+a[k] for k in ("tendance","volatilite","limites")),"model":MODEL,"last_bar":bars[-1]["time"],"features":features}
    except Exception as e: result={"status":"error","error":str(e)}
    try: journal(result)
    except Exception as e: result["journal_error"]=str(e)
    with lock: state.clear();state.update(result)
def cycle(force=False):
    with lock:
        if state["status"]=="running": return
        previous=dict(state);state.update(status="running")
    try:
        d=candles("EURUSD","H1",61)
        if not d["ok"]: raise RuntimeError(d.get("error","MT5 unavailable"))
        bars=sorted([b for b in d["bars"] if b["time"]+3600<=time.time()],key=lambda b:b["time"])[-60:]
        if len(bars)<50: raise ValueError("Insufficient closed candles")
        if not force and previous.get("status")=="done" and previous.get("last_bar")==bars[-1]["time"]:
            with lock: state.clear();state.update(previous)
            return
        run(bars)
    except Exception as e:
        with lock: state.clear();state.update(status="error",error=str(e))
def loop():
    while True:
        cycle()
        time.sleep(180)
def snapshot(start=False):
    if start: threading.Thread(target=cycle,args=(True,),daemon=True).start()
    with lock: result=dict(state)
    try: result["connected"]=any(m["name"]==MODEL for m in request("/api/tags")["models"])
    except Exception: result["connected"]=False
    result["history"]=history()
    result["interval_seconds"]=180
    return result
threading.Thread(target=loop,daemon=True).start()
