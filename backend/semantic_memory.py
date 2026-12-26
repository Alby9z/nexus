import urllib.request,json,sqlite3,math
from pathlib import Path
DB=Path(__file__).with_name("semantic_memory.sqlite")
def embed(text):
    req=urllib.request.Request("http://127.0.0.1:11434/api/embed",data=json.dumps({"model":"bge-m3","input":text}).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=90) as r: v=json.load(r)["embeddings"][0]
    if not v or not all(math.isfinite(x) for x in v): raise ValueError("Invalid embedding")
    return v
def remember(key,text):
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS memory(k TEXT PRIMARY KEY, text TEXT, vector TEXT)")
        if not db.execute("SELECT 1 FROM memory WHERE k=?",(key,)).fetchone():
            v=embed(text)
            db.execute("INSERT INTO memory VALUES(?,?,?)",(key,text,json.dumps(v)))
        return db.execute("SELECT COUNT(*) FROM memory").fetchone()[0]
def search(query,limit=5):
    q=embed(query)
    def similarity(v):
        return sum(a*b for a,b in zip(q,v))/(math.sqrt(sum(a*a for a in q)*sum(b*b for b in v)) or 1)
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS memory(k TEXT PRIMARY KEY, text TEXT, vector TEXT)")
        rows=[dict(key=k,text=t,score=similarity(json.loads(v))) for k,t,v in db.execute("SELECT * FROM memory")]
    return sorted(rows,key=lambda x:x["score"],reverse=True)[:limit]
