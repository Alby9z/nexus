"""Scoped BGE-M3 memory, compatible with the existing SQLite memory table."""
import json, math, sqlite3, urllib.request
from pathlib import Path
from contextlib import closing
DB=Path(__file__).with_name("semantic_memory.sqlite")
def ollama(path,payload=None,timeout=10):
    data=None if payload is None else json.dumps(payload,allow_nan=False).encode()
    req=urllib.request.Request("http://127.0.0.1:11434"+path,data=data,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        return json.load(response)
def embeddings(texts):
    vectors=ollama("/api/embed",{"model":"bge-m3","input":texts,"keep_alive":0},timeout=150).get("embeddings",[])
    if len(vectors)!=len(texts): raise ValueError("Nombre de vecteurs incohérent")
    for v in vectors:
        if len(v)!=1024 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in v) or not any(v):
            raise ValueError("Vecteur BGE-M3 invalide")
    return vectors
def cosine(q,v):
    if len(q)!=len(v) or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in v): return None
    denom=math.sqrt(sum(x*x for x in q)*sum(x*x for x in v))
    return max(-1.,min(1.,sum(a*b for a,b in zip(q,v))/denom)) if denom else None
def process(records):
    # records contain only deterministic market features; do not index account IDs or external instructions.
    if not records: return {}
    with closing(sqlite3.connect(DB,timeout=10)) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS memory(k TEXT PRIMARY KEY, text TEXT, vector TEXT)")
        existing={r["key"] for r in records if c.execute("SELECT 1 FROM memory WHERE k=?",(r["key"],)).fetchone()}
    new=[r for r in records if r["key"] not in existing]
    queries=[r["query"] for r in records]
    texts=[r["text"] for r in new]
    vectors=embeddings(queries+texts)
    with closing(sqlite3.connect(DB,timeout=10)) as c, c:
        c.executemany("INSERT OR IGNORE INTO memory VALUES(?,?,?)",[(r["key"],r["text"],json.dumps(v)) for r,v in zip(new,vectors[len(queries):])])
        output={}
        for r,q in zip(records,vectors):
            prefix="nexus:"+r["symbol"]+":M15:"
            rows=c.execute("SELECT k,text,vector FROM memory WHERE k LIKE ? ORDER BY rowid DESC LIMIT 400",(prefix+"%",)).fetchall()
            matches=[]
            for key,doc,v in rows:
                try:
                    score=cosine(q,json.loads(v))
                    bar=int(key.rsplit(":",1)[1])
                    if score is not None and bar<=r["last_bar"]:
                        item={"key":key,"bar":bar,"score":round(score,6),"current":key==r["key"]}
                        # Use only whitelisted numeric values and signal enums from historical documents.
                        previous=json.loads(doc)
                        f=previous.get("features",{});signals=previous.get("signals",{})
                        item["evidence"]={"features":{k:f[k] for k in ("close","bar_volatility","change_pct_24") if isinstance(f.get(k),(float,int)) and math.isfinite(f[k])},
                            "signals":{k:v for k,v in signals.items() if k in ("Q01","Q02","Q03","Q04","Q05","Q06","Q07","Q08") and v in ("HAUSSIER","BAISSIER","NEUTRE")}}
                        matches.append(item)
                except (ValueError,TypeError,AttributeError): continue
            best=sorted(matches,key=lambda x:x["score"],reverse=True)
            historical=[x for x in best if x["bar"]<r["last_bar"]][:3]
            output[r["symbol"]]={"status":"ready","model":"bge-m3","dimensions":len(q),"indexed":len(rows),"current_indexed":any(x["current"] for x in matches),"nearest":best[:3],"historical":historical}
        return output
