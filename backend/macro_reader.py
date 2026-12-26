import urllib.request,json,csv,io,threading,time
import xml.etree.ElementTree as ET
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
sources={"FED":"https://www.federalreserve.gov/feeds/press_monetary.xml","BCE":"https://www.ecb.europa.eu/rss/press.html","FRED":"https://fred.stlouisfed.org/graph/fredgraph.csv?id=FEDFUNDS","BLS":"https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0"}
state={}
lock=threading.Lock()
def read(name,url):
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"QuantumNexus/2.1 economic research","Accept":"*/*"})
        with urllib.request.urlopen(req,timeout=15) as r: raw=r.read(4000000)
        if name in ("FED","BCE"):
            items=[{"title":x.findtext("title"),"date":x.findtext("pubDate"),"url":x.findtext("link")} for x in ET.fromstring(raw).findall(".//item")[:5]]
        elif name=="FRED":
            rows=[r for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))) if r.get("FEDFUNDS") not in (None,"",".")]
            items=[{"title":"Federal funds rate: "+r["FEDFUNDS"]+" %","date":next(iter(r.values())),"url":url} for r in rows[-3:][::-1]]
        else:
            d=json.loads(raw)
            if d.get("status")!="REQUEST_SUCCEEDED": raise ValueError(str(d.get("message")))
            items=[{"title":"US CPI index: "+r["value"],"date":r["year"]+" "+r["period"],"url":"https://www.bls.gov/cpi/"} for r in d["Results"]["series"][0]["data"][:3]]
        if not items: raise ValueError("Empty feed")
        result={"ok":True,"items":items}
    except Exception as e:
        result={"ok":False,"error":str(e),"items":[]}
    result["checked"]=datetime.now(timezone.utc).isoformat()
    with lock: state[name]=result
def loop():
    while True:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda p:read(*p),sources.items()))
        time.sleep(180)
def snapshot():
    with lock:return {k:state.get(k,{"ok":False,"items":[],"error":"Verification en cours"}) for k in sources}
threading.Thread(target=loop,daemon=True).start()
