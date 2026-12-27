"""Sources financieres officielles et gratuites, sans cle : FRED, BCE, CFTC, Fear & Greed.

Chaque serie garde sa provenance et sa date de DISPONIBILITE, plus tardive que sa date d'observation :
le noyau apprenant ne voit jamais une donnee avant le moment ou elle etait reellement publiee.
"""
import csv,io,json,sqlite3,threading,time,urllib.parse,urllib.request
from contextlib import closing
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
DB=Path(__file__).resolve().parents[1]/"data"/"sources.sqlite3"
START="2023-06-01"
FRED={"VIXCLS":"Volatilité S&P 500 (VIX)","DGS2":"Taux US 2 ans","DGS10":"Taux US 10 ans","T10YIE":"Inflation US anticipée 10 ans","DTWEXBGS":"Indice dollar large","DCOILWTICO":"Pétrole WTI"}
ECB={"EU2Y":("Taux zone euro AAA 2 ans","YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y"),"EU10Y":("Taux zone euro AAA 10 ans","YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y"),"ESTR":("Taux au jour le jour €STR","EST/B.EU000A2X2A25.WT")}
COT={"099741":"EUR","096742":"GBP","097741":"JPY","232741":"AUD","090741":"CAD","092741":"CHF","112741":"NZD","088691":"XAU","084691":"XAG","13874A":"US500","209742":"US100","067651":"USOIL","133741":"BTC"}
# Delai prudent entre l'observation et sa publication (jours civils).
LAG={"FRED":3,"BCE":2,"CFTC":6,"ALTERNATIVE":1}
EVERY={"FRED":6*3600,"BCE":6*3600,"CFTC":12*3600,"ALTERNATIVE":6*3600}
LINK={"FRED":"https://fred.stlouisfed.org/","BCE":"https://data.ecb.europa.eu/","CFTC":"https://publicreporting.cftc.gov/","ALTERNATIVE":"https://alternative.me/crypto/fear-and-greed-index/"}
_lock=threading.Lock(); _state={}
def _get(url,limit=8_000_000):
    req=urllib.request.Request(url,headers={"User-Agent":"QuantumNexus/4.1 personal research","Accept":"*/*"})
    with urllib.request.urlopen(req,timeout=30) as r: return r.read(limit).decode("utf-8-sig")
def _num(v):
    try: x=float(v)
    except (TypeError,ValueError): return None
    return x if x==x and abs(x)<1e12 else None
def _day(v): return date.fromisoformat(v[:10]).isoformat()
def parse_fred(raw,name):
    rows=list(csv.reader(io.StringIO(raw)))
    if len(rows)<2 or rows[0][-1]!=name: raise ValueError("Format FRED inattendu")
    return [(name,_day(r[0]),_num(r[1])) for r in rows[1:] if len(r)==2 and _num(r[1]) is not None]
def parse_ecb(raw,name):
    rows=list(csv.DictReader(io.StringIO(raw)))
    if not rows or "OBS_VALUE" not in rows[0]: raise ValueError("Format BCE inattendu")
    return [(name,_day(r["TIME_PERIOD"]),_num(r["OBS_VALUE"])) for r in rows if _num(r["OBS_VALUE"]) is not None]
def parse_cot(raw):
    out=[]
    for r in json.loads(raw):
        k=COT.get(r.get("cftc_contract_market_code")); oi,l,s=(_num(r.get(x)) for x in ("open_interest_all","noncomm_positions_long_all","noncomm_positions_short_all"))
        if k and oi and l is not None and s is not None: out.append(("COT_"+k,_day(r["report_date_as_yyyy_mm_dd"]),(l-s)/oi))
    return out
def parse_fng(raw): return [("FNG",datetime.fromtimestamp(int(r["timestamp"]),timezone.utc).date().isoformat(),_num(r["value"])) for r in json.loads(raw)["data"]]
def fetch(source):
    if source=="FRED": return [x for k in FRED for x in parse_fred(_get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={k}&cosd={START}"),k)]
    if source=="BCE": return [x for k,(_,path) in ECB.items() for x in parse_ecb(_get(f"https://data-api.ecb.europa.eu/service/data/{path}?format=csvdata&detail=dataonly&startPeriod={START}"),k)]
    if source=="CFTC":
        q={"$select":"report_date_as_yyyy_mm_dd,cftc_contract_market_code,open_interest_all,noncomm_positions_long_all,noncomm_positions_short_all",
           "$where":"cftc_contract_market_code in("+",".join("'"+k+"'" for k in COT)+") and report_date_as_yyyy_mm_dd>='2022-01-01'","$order":"report_date_as_yyyy_mm_dd","$limit":"10000"}
        return parse_cot(_get("https://publicreporting.cftc.gov/resource/6dca-aqww.json?"+urllib.parse.urlencode(q)))
    return parse_fng(_get("https://api.alternative.me/fng/?limit=1500"))
def _db():
    DB.parent.mkdir(exist_ok=True); c=sqlite3.connect(DB,timeout=20)
    c.execute("CREATE TABLE IF NOT EXISTS series(name TEXT, day TEXT, available TEXT, value REAL, source TEXT, PRIMARY KEY(name,day))")
    c.execute("CREATE TABLE IF NOT EXISTS fetches(source TEXT PRIMARY KEY, at REAL, ok INTEGER, error TEXT)")
    return c
def store(source,rows):
    if not rows: raise ValueError("Aucune observation")
    lag=timedelta(days=LAG[source])
    with closing(_db()) as c,c:
        # La premiere valeur connue est conservee : une revision ulterieure ne reecrit pas le passe vu par le modele.
        c.executemany("INSERT OR IGNORE INTO series VALUES(?,?,?,?,?)",[(n,d,(date.fromisoformat(d)+lag).isoformat(),v,source) for n,d,v in rows if v is not None])
def refresh(force=False):
    for s in EVERY:
        with closing(_db()) as c: r=c.execute("SELECT at,ok FROM fetches WHERE source=?",(s,)).fetchone()
        if r and not force and time.time()-r[0]<(EVERY[s] if r[1] else 1800): continue
        try: store(s,fetch(s)); ok,err=1,None
        except Exception as e: ok,err=0,f"{type(e).__name__}: {e}"[:200]
        with closing(_db()) as c,c: c.execute("INSERT OR REPLACE INTO fetches VALUES(?,?,?,?)",(s,time.time(),ok,err))
def snapshot():
    label={**FRED,**{k:v[0] for k,v in ECB.items()},**{"COT_"+v:"Position nette des spéculateurs "+v for v in COT.values()},"FNG":"Peur et avidité crypto"}
    with closing(_db()) as c:
        f={r[0]:dict(checked=r[1],ok=bool(r[2]),error=r[3]) for r in c.execute("SELECT * FROM fetches")}
        rows=c.execute("SELECT s.name,s.day,s.value,s.source,n.c,(SELECT value FROM series p WHERE p.name=s.name AND p.day<s.day ORDER BY p.day DESC LIMIT 1) FROM series s JOIN(SELECT name,MAX(day) d,COUNT(*) c FROM series GROUP BY name) n ON n.name=s.name AND n.d=s.day ORDER BY s.source,s.name").fetchall()
    return dict(ok=True,sources=[dict(id=s,url=LINK[s],**f.get(s,dict(checked=None,ok=False,error="Première lecture en cours")),
        series=[dict(name=n,label=label.get(n,n),day=d,value=v,previous=p,count=k) for n,d,v,x,k,p in rows if x==s]) for s in EVERY])
def loop():
    while True:
        try: refresh()
        except Exception as e: print("sources:",e)
        time.sleep(600)
def start(): threading.Thread(target=loop,daemon=True,name="nexus-sources").start()
