"""Pilote du noyau apprenant : collecte, predictions inscrites AVANT le resultat, verification, reentrainement quotidien. Aucun ordre."""
import json,os,sqlite3,subprocess,threading,time
from contextlib import closing
from pathlib import Path
import data_sources
from lab_bridge import interpreter
from mt5_reader import DB as MARKET,candles
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/"data"/"noyau-m15"; DB=ROOT/"data"/"learner-m15.sqlite3"
SYMBOLS=("EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","USDCHF","NZDUSD","EURGBP","EURJPY","GBPJPY","AUDJPY","EURAUD","EURCHF","XAUUSD","XAGUSD","XAUEUR","US500.cash","US100.cash","GER40.cash","USOIL.cash","BTCUSD")
H=16; DEPTH=50000; _lock=threading.Lock(); _state=dict(status="starting",error=None,stage="Démarrage"); _full={}
def set_state(**k):
    with _lock: _state.update(k)
def db():
    DB.parent.mkdir(exist_ok=True); c=sqlite3.connect(DB,timeout=20)
    c.execute("CREATE TABLE IF NOT EXISTS predictions(symbol TEXT,bar INTEGER,made REAL,model TEXT,close REAL,p REAL,base REAL,experts TEXT,outcome REAL,checked REAL,PRIMARY KEY(symbol,bar))")
    c.execute("CREATE TABLE IF NOT EXISTS trainings(at REAL PRIMARY KEY,model TEXT,seconds REAL,last INTEGER,proven INTEGER,gain REAL,examples INTEGER,error TEXT)"); return c
def worker(op,timeout,**q):
    flags=(getattr(subprocess,"CREATE_NO_WINDOW",0)|getattr(subprocess,"BELOW_NORMAL_PRIORITY_CLASS",0)); env=dict(os.environ,OMP_NUM_THREADS="2",PYTHONIOENCODING="utf-8")
    p=subprocess.run([interpreter(),str(ROOT/"backend"/"learner_core.py"),op],input=json.dumps(dict(db=str(MARKET),sources=str(data_sources.DB),out=str(OUT),**q)),capture_output=True,text=True,encoding="utf-8",timeout=timeout,creationflags=flags,env=env)
    if not p.stdout.strip(): raise RuntimeError("Le calcul s'est arrêté : "+p.stderr.strip()[-200:])
    d=json.loads(p.stdout.strip().splitlines()[-1])
    if not d.pop("ok"): raise RuntimeError(d["error"])
    return d
def collect():
    last={}
    for s in SYMBOLS:
        # MT5 telecharge l'historique long en arriere-plan : la premiere demande peut etre courte, on insiste trois fois.
        deep=_full.get(s,0)<3
        try: d=candles(s,"M15",DEPTH if deep else 400,start_pos=1)
        except Exception: continue
        if d.get("ok") and d["bars"]:
            if deep: _full[s]=3 if len(d["bars"])>=DEPTH*.9 else _full.get(s,0)+1
            last[s]=max(b["time"] for b in d["bars"])
    if len(last)<4: raise RuntimeError("MT5 : moins de 4 instruments disponibles")
    return last
def verify():
    """Resultat = cloture de la 16e bougie M15 suivante, reellement observee."""
    n=0
    with closing(db()) as c,closing(sqlite3.connect(MARKET,timeout=20)) as m,c:
        for s,b,p in c.execute("SELECT symbol,bar,close FROM predictions WHERE outcome IS NULL").fetchall():
            r=m.execute("SELECT close FROM candles WHERE symbol=? AND timeframe='M15' AND time>? AND time<=? ORDER BY time LIMIT ?",(s,b,_state.get("last",{}).get(s,0),H)).fetchall()
            if len(r)==H: c.execute("UPDATE predictions SET outcome=?,checked=? WHERE symbol=? AND bar=?",(r[-1][0]/p-1,time.time(),s,b)); n+=1
    return n
def record(d,last):
    n=0
    with closing(db()) as c,c:
        for p in d["predictions"]:
            # Une prediction n'est inscrite que pour la derniere bougie close, et n'est jamais modifiee.
            if p["bar"]==last.get(p["symbol"]) and not p["night"]: n+=c.execute("INSERT OR IGNORE INTO predictions VALUES(?,?,?,?,?,?,?,?,NULL,NULL)",(p["symbol"],p["bar"],time.time(),d["id"],p["close"],p["p"],p["base"],json.dumps(p["experts"]))).rowcount
    return n
def meta():
    try: m=json.loads((OUT/(OUT/"actuel.txt").read_text(encoding="utf-8").strip()/"meta.json").read_text(encoding="utf-8"))
    except (OSError,ValueError): return None
    return m if m.get("rules")==2 else None # les anciens modeles apprenaient sur le changement de jour
def costs():
    from desk_reader import markets
    try: q=markets(list(SYMBOLS))["quotes"]
    except Exception: return {}
    return {s:max(0.,(v["ask"]-v["bid"])/v["ask"]) for s,v in q.items() if v.get("ok") and v.get("ask")}
def emit(a,b,text):
    try:
        from nexus_cycle import emit as send
        send("noyau-apprenant",a,b,text)
    except Exception: pass
def due(m,last,with_macro):
    if m is None or m.get("rules")!=2: return True
    if with_macro and not any(i.startswith("m_") for i in m["experts"]["lineaire_complet"]["columns"]): return True
    new=max(last.values())-m["last"]; return new>=22*3600 and time.time()-m["trained"]>=20*3600
def step():
    set_state(status="running",stage="Lecture des bougies M15"); last=collect(); set_state(last=last); n=verify()
    if n: emit("C","B",f"Noyau apprenant : {n} prédictions vérifiées")
    m=meta(); s=data_sources.snapshot(); macro=sum(bool(x["series"]) for x in s["sources"])>=3
    if due(m,last,macro):
        set_state(status="training",stage="Entraînement et validation dans le temps"); t=time.time()
        try: r=worker("train",1800,symbols=last,costs=costs())
        except Exception as e:
            with closing(db()) as c,c: c.execute("INSERT INTO trainings VALUES(?,NULL,?,NULL,NULL,NULL,NULL,?)",(time.time(),time.time()-t,str(e)[:300]))
            if m is None: raise
            set_state(error="Dernier entraînement échoué : "+str(e)[:200])
        else:
            m=meta()
            with closing(db()) as c,c: c.execute("INSERT INTO trainings VALUES(?,?,?,?,?,?,?,NULL)",(time.time(),r["id"],r["seconds"],m["last"],int(m["proven"]),m["validation"]["gain"],m["examples"]))
            set_state(error=None); emit("C","A",f"Noyau apprenant : modèle {r['id']} entraîné sur {m['examples']} exemples"); emit("C","B","Noyau apprenant : avantage "+("prouvé" if m["proven"] else "non prouvé")+", aucun ordre")
    set_state(stage="Prédictions"); d=worker("predict",300,symbols=last); k=record(d,last)
    if k: emit("C","B",f"Noyau apprenant : {k} prédictions inscrites avant résultat")
    with _lock: _state.update(status="ready",stage="En veille",current=d["predictions"],updated=time.time())
def loop():
    try: data_sources.refresh()
    except Exception as e: print("sources:",e)
    data_sources.start(); time.sleep(20)
    while True:
        try: step(); wait=120
        except Exception as e: set_state(status="error",error=str(e)[:300],stage="Nouvel essai dans 10 min"); wait=600
        time.sleep(wait)
def start(): threading.Thread(target=loop,daemon=True,name="nexus-learner").start()
def live(c):
    import math
    rows=c.execute("SELECT bar/86400,p,base,outcome FROM predictions WHERE outcome IS NOT NULL AND outcome<>0").fetchall()
    if not rows: return dict(checked=0)
    f=lambda p,o:-math.log(p if o>0 else 1-p); day={}
    for d,p,b,o in rows: day.setdefault(d,[]).append(f(b,o)-f(p,o))
    return dict(checked=len(rows),days=len(day),hit=sum((p>.5)==(o>0) for _,p,_,o in rows)/len(rows),hit_base=sum((b>.5)==(o>0) for _,_,b,o in rows)/len(rows),gain=sum(sum(v)/len(v) for v in day.values())/len(day))
def snapshot():
    with _lock: s={k:v for k,v in _state.items() if k!="last"}
    m=meta()
    with closing(db()) as c:
        s["journal"]=dict(total=c.execute("SELECT COUNT(*) FROM predictions").fetchone()[0],**live(c)); s["trainings"]=c.execute("SELECT COUNT(*) FROM trainings WHERE error IS NULL").fetchone()[0]
        s["recent"]=[dict(zip(("symbol","bar","p","outcome"),r)) for r in c.execute("SELECT symbol,bar,p,outcome FROM predictions WHERE outcome IS NOT NULL ORDER BY checked DESC,bar DESC LIMIT 12")]
    if m: s["model"]={k:m[k] for k in ("id","trained","examples","bars","symbols","weights","proven","importance","validation","last")}
    return dict(ok=True,horizon="16 bougies M15",execution="locked",**s)
