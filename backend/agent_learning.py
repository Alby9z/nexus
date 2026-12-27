"""Structured peer messages, real observations and separate historical research."""
import sqlite3,json,time,math,hashlib
from pathlib import Path
from contextlib import closing
DB=Path(__file__).with_name("agent_learning.sqlite")
def _init(c):
    c.execute("CREATE TABLE IF NOT EXISTS experiences(symbol TEXT, bar INTEGER, close REAL, signals TEXT, outcome REAL, PRIMARY KEY(symbol,bar))")
    c.execute("CREATE TABLE IF NOT EXISTS messages(cycle TEXT, at REAL, source TEXT, destination TEXT, payload TEXT)")
    c.execute("CREATE INDEX IF NOT EXISTS messages_cycle ON messages(cycle)")
    c.execute("CREATE TABLE IF NOT EXISTS learning_runs(symbol TEXT, bar INTEGER, fingerprint TEXT, at REAL, payload TEXT, PRIMARY KEY(symbol,bar,fingerprint))")
    c.execute("CREATE TABLE IF NOT EXISTS last_state(symbol TEXT PRIMARY KEY, digest TEXT)")

def _json(v):
    return json.dumps(v,ensure_ascii=False,allow_nan=False)

def _summary(c,cid=None):
    counts=c.execute("SELECT COUNT(*),COUNT(outcome) FROM experiences").fetchone()
    last=c.execute("SELECT MAX(bar) FROM experiences WHERE outcome IS NOT NULL").fetchone()[0]
    rows=c.execute("SELECT source,destination,COUNT(*),MAX(rowid),MAX(at) FROM messages WHERE cycle=? GROUP BY source,destination ORDER BY MAX(rowid)",(cid,)).fetchall() if cid else []
    recent=c.execute("SELECT rowid,at,source,destination,payload FROM messages ORDER BY rowid DESC LIMIT 20").fetchall()
    # Preserve the last committed per-instrument exchange, even when the global journal is truncated.
    latest=c.execute("SELECT cycle FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
    selected_cycle=latest if isinstance(latest,str) else latest[0] if latest else None
    by_symbol={}
    if selected_cycle:
        for i,t,a,b,p in c.execute("SELECT rowid,at,source,destination,payload FROM messages ORDER BY rowid DESC LIMIT 560").fetchall():
            d=json.loads(p)
            symbol=d.get("symbol")
            if symbol:
                group=by_symbol.setdefault(symbol,[])
                if len(group)<14:
                    group.append(dict(seq=i,at=t,source=a,destination=b,symbol=symbol,summary=d.get("summary","Échange archivé")))
    return dict(status="ready",observed=counts[0],evaluated=counts[1],pending=counts[0]-counts[1],
        historical_runs=c.execute("SELECT COUNT(*) FROM learning_runs").fetchone()[0],
        total_messages=c.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        last_evaluated_bar=last,last_seq=c.execute("SELECT COALESCE(MAX(rowid),0) FROM messages").fetchone()[0],
        routes=[dict(source=a,destination=b,count=n,seq=i,at=t) for a,b,n,i,t in rows],
        recent=[dict(seq=i,at=t,source=a,destination=b,symbol=d.get("symbol"),summary=d.get("summary","Échange archivé"))
                for i,t,a,b,p in recent for d in [json.loads(p)]],
        recent_by_symbol=by_symbol, journal_cycle=selected_cycle, execution="locked",automatic_weight_changes=False)

def summary(db=None):
    with closing(sqlite3.connect(db or DB,timeout=10)) as c,c:
        _init(c)
        return _summary(c)

def exchange(cid,rows,risk,emit,db=None):
    with closing(sqlite3.connect(db or DB,timeout=10)) as c,c:
        _init(c)
        # Idempotent if the same cycle is retried.
        if c.execute("SELECT 1 FROM messages WHERE cycle=? LIMIT 1",(cid,)).fetchone():
            raise ValueError("Cycle collectif déjà enregistré")
        for symbol,r in rows.items():
            if not r.get("ok"): continue
            f=r["features"]; bar=int(f["last_bar"]); price=float(f["close"])
            if not math.isfinite(price) or price<=0: raise ValueError("Prix collectif invalide")
            signals={x["id"]:x["signal"] for x in r["strategies"]}
            # Only observed consecutive M15 closes. Never fill gaps or invent outcomes.
            c.execute("UPDATE experiences SET outcome=?/close-1 WHERE symbol=? AND bar=? AND outcome IS NULL",(price,symbol,bar-900))
            c.execute("INSERT OR IGNORE INTO experiences VALUES(?,?,?,?,NULL)",(symbol,bar,price,_json(signals)))
            stats={}
            for raw,outcome in c.execute("SELECT signals,outcome FROM experiences WHERE symbol=? AND bar<? AND outcome IS NOT NULL",(symbol,bar)):
                for key,signal in json.loads(raw).items():
                    if signal not in ("HAUSSIER","BAISSIER"): continue
                    a=stats.setdefault(key,{"count":0,"wins":0,"losses":0,"net_sum":0.})
                    net=outcome*(1 if signal=="HAUSSIER" else -1)-0.0004
                    a["count"]+=1;a["wins"]+=int(net>0);a["losses"]+=int(net<=0);a["net_sum"]+=net
            r["collective_memory"]={"observations":stats,"method":"Consecutive observed M15 close-to-close, hypothetical 4bp cost","automatic_weight_changes":False}
            research=r.get("historical_learning") or {}
            if research.get("version") and r.get("history_fingerprint"):
                c.execute("INSERT OR IGNORE INTO learning_runs VALUES(?,?,?,?,?)",(symbol,bar,r["history_fingerprint"]+":"+research["version"],time.time(),_json(research)))
            macro=r.get("macro") or {}; sent=macro.get("sentiment") or {}
            votes={v:sum(s==v for s in signals.values()) for v in ("HAUSSIER","BAISSIER","NEUTRE")}
            missing=macro.get("missing_currencies",[])
            event_count=len(macro.get("events",[]))
            risk_status=risk.get("status","unavailable")
            quote=r.get("quote_state","unavailable")
            memory_count=sum(a["count"] for a in stats.values())
            losses=sum(a["losses"] for a in stats.values())
            bad=[k for k,a in stats.items() if a["count"]>=10 and a["net_sum"]<=0]
            cand=research.get("candidate_weights") or {}
            feedback={
                "sentiment":{"status":macro.get("finbert_status"),"counts":sent,"direction_inferred":False},
                "risk":{"status":risk_status,"events":event_count,"missing_currencies":missing,"execution":"locked"},
                "execution":{"quote_state":quote,"decision":"locked"},
                "guardian":{"data_ok":quote=="fresh","execution":"locked"},
                "quant":{"observed_signals":memory_count,"nonwinning_signals":losses,"review":bad,"research_status":research.get("status"),"candidate":cand},
                "audit":{"sample_count":memory_count,"candidate_status":research.get("status"),"weight_changes":False},
                "core":{"bar_volatility":f.get("bar_volatility"),"execution":"locked"}}
            r["peer_feedback"]=feedback
            packets=[
                ("SENTIMENT","STRATEGIE",{"summary":"Sentiment des titres transmis","counts":sent,"status":macro.get("finbert_status")},{"summary":"Contexte textuel reçu; aucune direction déduite","votes":votes}),
                ("MACRO","RISQUE",{"summary":f"{event_count} annonce(s); couverture partielle contrôlée","event_count":event_count,"missing_currencies":missing},{"summary":"Contrôle risque : "+risk_status,**feedback["risk"]}),
                ("TENDANCE","EXECUTION",{"summary":"Votes de tendance transmis","votes":votes},{"summary":"Aucun ordre; cotation "+quote,**feedback["execution"]}),
                ("TECHNIQUE","GUARDIAN",{"summary":"Règles et état des données transmis","signals":signals,"quote_state":quote},{"summary":"Données "+quote+"; exécution verrouillée",**feedback["guardian"]}),
                ("TECHNIQUE","QUANT",{"summary":"Indicateurs historiques transmis","features":f},{"summary":f"{memory_count} signaux évalués; {losses} non gagnants",**feedback["quant"]}),
                ("QUANT","AUDIT",{"summary":"Comparaison hors échantillon : "+str(research.get("status","indisponible")),"research":research.get("status"),"candidate":cand},{"summary":"Candidat de recherche uniquement; aucun changement opérationnel",**feedback["audit"]}),
                ("VOLATILITE","CORE",{"summary":"Volatilité M15 transmise","volatility":f.get("bar_volatility")},{"summary":"Volatilité reçue; recherche uniquement",**feedback["core"]})]
            # Marche ferme ou meme bougie : un etat strictement identique n'est pas un nouvel echange.
            digest=hashlib.sha256(_json([symbol,bar,packets]).encode()).hexdigest()
            if c.execute("SELECT digest FROM last_state WHERE symbol=?",(symbol,)).fetchone()==(digest,): continue
            c.execute("INSERT OR REPLACE INTO last_state VALUES(?,?)",(symbol,digest))
            for a,b,p,q in packets:
                for src,dst,body in ((a,b,p),(b,a,q)):
                    c.execute("INSERT INTO messages VALUES(?,?,?,?,?)",(cid,time.time(),src,dst,_json({"symbol":symbol,**body})))
        out=_summary(c,cid)
    if out["routes"]:
        emit(cid,"A","B","Echanges individuels : "+str(sum(x["count"] for x in out["routes"]))+" messages enregistrés")
        emit(cid,"B","A","Mémoire collective : "+str(out["evaluated"])+" bougies observées évaluées; "+str(out["historical_runs"])+" recherches historiques")
    return out
