import threading
from macro_reader import snapshot
state={"status":"loading","data":{}}
def loop():
    import time
    global state
    model=None
    while True:
        try:
            if model is None:
                from transformers import pipeline
                model=pipeline("text-classification",model="ProsusAI/finbert",device=-1)
            items=[dict(source=k,**i) for k,v in snapshot().items() if k in ("FED","BCE","BOE","BOJ") and v.get("ok") for i in v["items"] if i.get("title")]
            if not items: raise RuntimeError("No news headlines available")
            results=model([i["title"] for i in items],truncation=True,max_length=512)
            state={"status":"ready","data":{"model":"ProsusAI/finbert","scope":"headline sentiment, not market direction","items":[dict(i,**r) for i,r in zip(items,results)],"updated":time.time()}}
        except Exception as e: state={"status":"unavailable","data":{"error":str(e)}}
        time.sleep(180)
threading.Thread(target=loop,daemon=True).start()
def sentiment(): return state
