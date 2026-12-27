"""Single read-only research cycle. A = market analysis, B = risk/control, C = local AI/memory."""
import copy, hashlib, json, math, sqlite3, statistics, threading, time, uuid
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing
import server_clock
from mt5_reader import candles
from desk_reader import markets as mt5_markets, account as mt5_account
from strategy_engine import evaluate
from backtest_engine import simulate
from calendar_reader import snapshot as calendar_snapshot
from finbert_reader import sentiment
from nexus_memory import process as memory_process, ollama
from nexus_risk import check as risk_check, load_limits, save_limits
SYMBOLS=("EURUSD","GBPJPY","GER40.cash","XAUEUR")
MODEL="qwen3:30b-a3b-instruct-2507-q4_K_M"  # le meme que JARVIS : un seul modele charge pour les deux
INTERVAL=180
DB=Path(__file__).with_name("nexus_cycles.sqlite")
lock=threading.RLock()
wake=threading.Event()
state={"ok":True,"status":"starting","execution":"locked","interval_seconds":INTERVAL,"markets":{},"events":[],"cores":{}}
cache={}; memcache={}; ai_cache=None; archived=None
def stamp():
    return datetime.now(timezone.utc).isoformat()
def db_init():
    with closing(sqlite3.connect(DB,timeout=10)) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS nexus_cycles(id TEXT PRIMARY KEY, created REAL, payload TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS nexus_events(seq INTEGER PRIMARY KEY AUTOINCREMENT, cycle_id TEXT, at REAL, source TEXT, destination TEXT, label TEXT)")
        rows=c.execute("SELECT seq,cycle_id,at,source,destination,label FROM nexus_events ORDER BY seq DESC LIMIT 24").fetchall()
        state["events"]=[dict(zip(("seq","cycle_id","at","source","destination","label"),r)) for r in reversed(rows)]
        state["stored_cycles"]=c.execute("SELECT COUNT(*) FROM nexus_cycles").fetchone()[0]
def update(**fields):
    with lock: state.update(fields)
def emit(cid,src,dst,label):
    t=time.time()
    with closing(sqlite3.connect(DB,timeout=10)) as c, c:
        seq=c.execute("INSERT INTO nexus_events(cycle_id,at,source,destination,label) VALUES(?,?,?,?,?)",(cid,t,src,dst,label)).lastrowid
    e=dict(seq=seq,cycle_id=cid,at=t,source=src,destination=dst,label=label)
    with lock: state["events"]=(state.get("events",[])+[e])[-24:]
def snapshot():
    with lock: return copy.deepcopy(state)
def compact(v):
    return json.dumps(v,ensure_ascii=False,allow_nan=False,separators=(",",":"),sort_keys=True)
def market_analysis(symbol):
    d=candles(symbol,"M15",500,start_pos=1)
    if not d.get("ok"): raise RuntimeError(d.get("error","MT5 indisponible"))
    b=sorted(d["bars"],key=lambda x:x["time"])
    if len(b)<331 or len({x["time"] for x in b})!=len(b): raise ValueError("Historique insuffisant ou dupliqué")
    key=hashlib.sha256(compact([[x[k] for k in ("time","open","high","low","close")] for x in b]).encode()).hexdigest()
    if symbol in cache and cache[symbol][0]==key: return copy.deepcopy(cache[symbol][1])
    c=[float(x["close"]) for x in b]
    returns=[math.log(y/x) for x,y in zip(c,c[1:])]
    rows=evaluate(b)
    test=simulate(b,2,1,1,advanced=True)
    bt={}
    for x in test["strategies"]:
        bt[x["id"]]={period:{k:v for k,v in x[period].items() if k!="curve"} for period in ("all","validation")}
    peak=c[0];dd=0
    for v in c: peak=max(peak,v);dd=max(dd,1-v/peak)
    features={"symbol":symbol,"frame":"M15","count":len(b),"last_bar":b[-1]["time"],
        "last_utc":datetime.fromtimestamp(server_clock.utc(b[-1]["time"]),timezone.utc).isoformat(),"close":c[-1],
        "sma20":statistics.mean(c[-20:]),"sma50":statistics.mean(c[-50:]),"change_pct_24":100*(c[-1]/c[-25]-1),
        "high":max(x["high"] for x in b[-60:]),"low":min(x["low"] for x in b[-60:]),
        "mean_return":statistics.mean(returns),"bar_volatility":statistics.stdev(returns),"market_drawdown":dd}
    out=dict(ok=True,symbol=symbol,frame="M15",features=features,strategies=rows,backtest=bt,
             backtest_method="Chronologique; 4 pb de frais hypothétiques aller-retour; pas de SL/TP; recherche uniquement",
             historical_learning=test.get("learning"),history_fingerprint=key,
             quantitative=test.get("quantitative"),backtest_opportunities=test["opportunities"],time_basis="MT5 brut; décalage serveur non validé")
    cache[symbol]=(key,copy.deepcopy(out))
    return out
def currencies(s): return ("EUR",) if s=="GER40.cash" else ("EUR",) if s=="XAUEUR" else (s[:3],s[3:]) if len(s)==6 else ()
def field(v): return v if isinstance(v,(int,float)) and math.isfinite(v) else None
def macro_for(symbol,cal,fin,now):
    cc=currencies(symbol)
    data=fin.get("data",{})
    updated=data.get("updated",0) or 0
    valid=fin.get("status")=="ready" and 0<=now-updated<=600
    from email.utils import parsedate_to_datetime
    selected=[]
    for item in data.get("items",[]) if valid else []:
        currency={"FED":"USD","BCE":"EUR","BOE":"GBP","BOJ":"JPY"}.get(item.get("source"))
        try:
            t=parsedate_to_datetime(item.get("date","")).timestamp()
            if currency not in cc or not 0<=now-t<=72*3600: continue
            if item.get("label") not in ("positive","negative","neutral"): continue
            s=field(item.get("score"))
            if s is None or not 0<=s<=1: continue
            selected.append({k:item.get(k) for k in ("source","title","date","url","label","score")})
        except (ValueError,TypeError,OverflowError): continue
    counts={k:sum(i["label"]==k for i in selected) for k in ("positive","neutral","negative")}
    events=[e for e in cal.get("events",[]) if e.get("currency") in cc]
    coverage={k:v for k,v in cal.get("sources",{}).items() if v.get("currency") in cc}
    missing=[c for c in cc if not any(x.get("currency")==c and x.get("ok") for x in coverage.values())]
    return {"currencies":cc,"date":cal.get("date"),"events":events,"sources":coverage,"missing_currencies":missing,
        "finbert_status":"ready" if valid else fin.get("status","unavailable") if fin.get("status")!="ready" else "stale",
        "finbert_updated":updated,"sentiment":counts,"headlines":selected,"scope":"Titres des dernières 72 h; sentiment du texte, pas direction du prix; couverture partielle"}
def model_context(rows,risk):
    result={}
    for s,r in rows.items():
        if not r.get("ok"): continue
        m=r["macro"];q=r.get("quote",{});mem=r.get("memory",{})
        result[s]={"features":r["features"],"rules":[[x["id"],x["signal"]] for x in r["strategies"]],
          "historical_test":{k:{z:x["validation"][z] for z in ("trades","win_rate","net_return")} for k,x in r["backtest"].items()},
          "quote_state":r["quote_state"],"calendar":{"events_today":len(m["events"]),"missing_currencies":m["missing_currencies"]},
          "headline_sentiment":m["sentiment"],"finbert_status":m["finbert_status"],
          "memory":{"status":mem.get("status"),"past_matches":[{"bar":x["bar"],"similarity":x["score"],"evidence":x.get("evidence",{})} for x in mem.get("historical",[])]}}
        research=r.get("historical_learning") or {}
        result[s]["collective"]={"observations":r.get("collective_memory",{}).get("observations",{}), "historical_status":research.get("status"),"candidate_weights":research.get("candidate_weights",{})}
    return {"markets":result,"risk":{"status":risk["status"],"execution":"locked","position_count":risk["position_count"]}}
def infer(context):
    global ai_cache
    models=ollama("/api/tags").get("models",[])
    if not any(m.get("name")==MODEL for m in models): raise RuntimeError("Modèle Qwen3 absent")
    key=hashlib.sha256(compact(context).encode()).hexdigest()
    if ai_cache and ai_cache[0]==key: return copy.deepcopy(ai_cache[1]),True
    keys=list(context["markets"])
    if not keys: raise ValueError("Aucun marché analysable")
    schema={"type":"object","properties":{s:{"type":"object","properties":{k:{"type":"string"} for k in ("tendance","volatilite","limites")},"required":["tendance","volatilite","limites"],"additionalProperties":False} for s in keys},"required":keys,"additionalProperties":False}
    prompt="Tu es un analyste descriptif. Réponds en français, JSON par symbole. Trois phrases courtes : tendance historique, volatilité historique, limites de l'analyse. Un taux de réussite historique n'est PAS une probabilité. FinBERT ne donne pas la direction du prix. Horloge MT5 brute. Ne propose ni ordre, ni taille, ni objectif, ni prévision. Risque indépendant et exécution verrouillée. Données calculées : "+compact(context)
    d=ollama("/api/generate",{"model":MODEL,"prompt":prompt,"format":schema,"stream":False,"think":False,"keep_alive":"30m","options":{"num_ctx":12288,"num_predict":1200,"temperature":0.1}},timeout=180)
    a=json.loads(d["response"])
    if set(a)!=set(keys): raise ValueError("Symboles Qwen3 incomplets")
    for s,x in a.items():
        if not isinstance(x,dict) or set(x)!={"tendance","volatilite","limites"} or not all(isinstance(v,str) and 0<len(v.strip())<=1000 for v in x.values()): raise ValueError("Schéma Qwen3 invalide")
    out={"status":"done","connected":True,"model":MODEL,"results":a,"generated_at":time.time()}
    ai_cache=(key,copy.deepcopy(out))
    return out,False
def cycle():
    cid=uuid.uuid4().hex;started=time.time()
    update(ok=True,status="running",cycle_id=cid,started=started,next_check=None,stage="MT5",cores={"A":"running","B":"waiting","C":"waiting"},markets={},risk=None,ai=None)
    rows={}
    try: qdata=mt5_markets(list(SYMBOLS));quotes=qdata.get("quotes",{})
    except Exception: quotes={}
    quotes={s:quotes.get(s,{"ok":False,"error":"Cotation indisponible"}) for s in SYMBOLS}
    cal=calendar_snapshot();fin=sentiment()
    for symbol in SYMBOLS:
        try: r=market_analysis(symbol)
        except Exception as e: r={"ok":False,"symbol":symbol,"error":str(e)}
        q=quotes[symbol];age=time.time()-q.get("time",0)
        r.update(quote={k:q.get(k) for k in ("ok","bid","ask","time","digits","spread","unit_label","error")},quote_state="unavailable" if not q.get("ok") else "fresh" if -5<=age<=120 else "clock_offset" if age< -5 else "stale",
                 macro=macro_for(symbol,cal,fin,time.time()))
        rows[symbol]=r
    update(markets=copy.deepcopy(rows),stage="RISK",cores={"A":"ready" if all(r["ok"] for r in rows.values()) else "degraded","B":"running","C":"waiting"})
    try:
        account=mt5_account();limits=load_limits(account)
    except Exception as e: account={"ok":False,"error":str(e)};limits=None
    from universe_scanner import consensus
    packet={s:{"signals":r["strategies"],"features":r["features"],"macro":r["macro"],"quote_state":r["quote_state"]} for s,r in rows.items() if r.get("ok")}
    emit(cid,"A","B","Analyse recue : "+str(len(packet))+" marches, "+str(sum(len(v["signals"]) for v in packet.values()))+" regles")
    risk=risk_check(account,quotes,limits)
    feedback={s:{"consensus":consensus(v["signals"]),"risk_status":risk["status"],"execution":"locked","quote_state":v["quote_state"]} for s,v in packet.items()}
    for s,v in feedback.items(): rows[s]["decision_feedback"]=v
    emit(cid,"B","A","Retour risque : "+risk["status"]+" | "+str(len(feedback))+" consensus transmis | ordres verrouilles")
    update(risk=risk,stage="MEMORY",cores={"A":"ready" if all(r["ok"] for r in rows.values()) else "degraded","B":"locked","C":"running"})
    records=[]
    for s,r in rows.items():
        if not r["ok"]: continue
        bar=r["features"]["last_bar"];key="nexus:"+s+":M15:"+str(bar)
        if key in memcache:
            r["memory"]=copy.deepcopy(memcache[key]);continue
        doc=compact({"features":r["features"],"signals":{x["id"]:x["signal"] for x in r["strategies"]},"backtest_validation":{k:v["validation"]["win_rate"] for k,v in r["backtest"].items()}})
        query=f"{s} M15 analyse de tendance volatilité et stratégies. "+compact({"close":r["features"]["close"],"volatility":r["features"]["bar_volatility"],"signals":[x["signal"] for x in r["strategies"]]})
        records.append(dict(symbol=s,last_bar=bar,key=key,text=doc,query=query))
    if records:
        try:
            found=memory_process(records)
            for rec in records:
                m=found[rec["symbol"]];rows[rec["symbol"]]["memory"]=m
                if m.get("current_indexed"): memcache[rec["key"]]=m
            if len(memcache)>40: 
                for k in list(memcache)[:-20]: memcache.pop(k,None)
        except Exception as e:
            for rec in records: rows[rec["symbol"]]["memory"]={"status":"unavailable","error":str(e)}
    indexed=sum(r.get("memory",{}).get("current_indexed",False) for r in rows.values())
    historical_count=sum(len(r.get("memory",{}).get("historical",[])) for r in rows.values())
    if indexed: emit(cid,"C","A",f"BGE-M3 : {indexed} vecteurs disponibles, {historical_count} antérieurs retrouvés")
    from agent_learning import exchange
    collective=exchange(cid,rows,risk,emit)
    update(collective=collective)
    context=model_context(rows,risk)
    emit(cid,"A","C",f"{len(context['markets'])}/4 marchés, règles et contexte macro transmis à Qwen3")
    emit(cid,"B","C","Contrôle déterministe transmis : "+risk["status"]+" · ordres verrouillés")
    update(markets=copy.deepcopy(rows),stage="QWEN3")
    try:
        ai,reused=infer(context)
        for s,a in ai["results"].items(): rows[s]["ai"]=a
        emit(cid,"C","B",f"{len(ai['results'])} synthèses Qwen3 "+("réutilisées (données identiques)" if reused else "validées"))
    except Exception as e:
        ai={"status":"error","error":str(e),"connected":False,"model":MODEL}
        try: ai["connected"]=any(m.get("name")==MODEL for m in ollama("/api/tags").get("models",[]))
        except Exception: pass
    for r in rows.values():
        if r.get("ok"):
            votes={v:sum(x["signal"]==v for x in r["strategies"]) for v in ("HAUSSIER","BAISSIER","NEUTRE")}
            r["research"]={"votes":votes,"execution":"locked","status":"research_only","note":"Votes de règles, pas une probabilité"}
    emit(cid,"B","A","Contrôle final : recherche uniquement · aucun ordre")
    done=time.time()
    complete=all(r.get("ok") for r in rows.values()) and ai["status"]=="done" and indexed==4 and fin.get("status")=="ready"
    result=dict(ok=True,status="ready" if complete else "degraded",cycle_id=cid,started=started,updated=done,next_check=max(started+INTERVAL,done),
        interval_seconds=INTERVAL,execution="locked",stage="WAITING",markets=rows,risk=risk,ai=ai,collective=collective,
        cores={"A":"ready" if all(r["ok"] for r in rows.values()) else "degraded","B":"locked","C":"ready" if ai["status"]=="done" and indexed==4 else "degraded"})
    result["events"]=snapshot()["events"]
    global archived
    key=hashlib.sha256(compact([{s:[r.get("ok"),r.get("error"),r.get("history_fingerprint"),r.get("quote_state")] for s,r in rows.items()},risk["status"],risk["reasons"],risk.get("equity"),ai.get("status"),ai.get("generated_at"),result["cores"]]).encode()).hexdigest()
    with closing(sqlite3.connect(DB,timeout=10)) as c, c:
        if key!=archived: c.execute("INSERT INTO nexus_cycles VALUES(?,?,?)",(cid,done,compact(result)))
        archived=key
        count=c.execute("SELECT COUNT(*) FROM nexus_cycles").fetchone()[0]
    result["stored_cycles"]=count
    update(**result)
def loop():
    # Laisser a l'horloge du courtier le temps d'etre mesuree avant le premier controle de fraicheur.
    for _ in range(4):
        try: mt5_markets(list(SYMBOLS))
        except Exception: pass
        if server_clock.status()["confirmed"]: break
        time.sleep(2.5)
    while True:
        t=time.monotonic()
        try: cycle()
        except Exception as e: update(ok=False,status="error",error=str(e),updated=time.time(),next_check=time.time()+180,execution="locked",cores={"A":"degraded","B":"locked","C":"degraded"})
        wake.wait(max(0,INTERVAL-(time.monotonic()-t)))
        wake.clear()
def start():
    db_init()
    from agent_learning import summary as collective_summary
    update(collective=collective_summary())
    threading.Thread(target=loop,daemon=True,name="nexus-orchestrator").start()
def configure_risk(daily,total):
    a=mt5_account()
    saved=save_limits(a,daily,total)
    # Update immediately from a new MT5 reading; next cycle will reapply.
    try: quotes=mt5_markets(list(SYMBOLS))["quotes"]
    except Exception: quotes={s:{"ok":False} for s in SYMBOLS}
    update(risk=risk_check(a,quotes,saved))
    return saved
def ollama_snapshot(run=False):
    if run and snapshot().get("status")!="running": wake.set()
    d=snapshot();a=d.get("ai") or {};rows=d.get("markets",{})
    eur=rows.get("EURUSD",{});r=a.get("results",{}).get("EURUSD",{})
    return dict(status=a.get("status",d.get("status")),connected=a.get("connected",False),model=MODEL,
      analysis="\n".join(k.capitalize()+": "+v for k,v in r.items()),features=eur.get("features"),markets=a.get("results",{}),error=a.get("error"),interval_seconds=INTERVAL)
def financial_snapshot():
    d=snapshot();r=d.get("markets",{})
    agents=[{"name":"Quant Math","status":"ready" if r else "starting","data":{s:v.get("features") for s,v in r.items()}},
      {"name":"Senior Finance","status":(d.get("ai") or {}).get("status","waiting"),"data":d.get("ai")},
      {"name":"Deep Memory","status":"vector_memory","data":{"stored_cycles":d.get("stored_cycles",0),"markets":{s:v.get("memory") for s,v in r.items()}}},
      {"name":"Strategy Lab","status":"research_only","data":{s:{"strategies":v.get("strategies"),"backtest":v.get("backtest")} for s,v in r.items()}},
      {"name":"Risk Master","status":"locked","data":d.get("risk")},
      {"name":"FinBERT","status":sentiment().get("status"),"data":{s:v.get("macro") for s,v in r.items()}}]
    return {"ok":d.get("ok"),"status":d.get("status"),"updated":d.get("updated"),"agents":agents}
