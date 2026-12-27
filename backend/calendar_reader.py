"""Official economic releases, limited explicit coverage. No invented events."""
import re,threading,time,urllib.request
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from email.utils import parsedate_to_datetime
from macro_reader import snapshot as macro
PARIS=ZoneInfo("Europe/Paris")
NY=ZoneInfo("America/New_York")
SOURCES={"BLS":"https://www.bls.gov/schedule/news_release/bls.ics",
         "BEA":"https://www.bea.gov/news/schedule/full"}
state={}; lock=threading.Lock()
def download(url):
    req=urllib.request.Request(url,headers={"User-Agent":"QuantumNexus/2.6 calendar reader","Accept":"*/*"})
    with urllib.request.urlopen(req,timeout=12) as r: return r.read(3000000).decode("utf-8","replace")
def event(title,date,source,url,currency="USD",kind="scheduled"):
    return dict(title=title,time=date.astimezone(timezone.utc).isoformat(),source=source,currency=currency,url=url,kind=kind)
def parse_ics(raw):
    if "BEGIN:VCALENDAR" not in raw or "BEGIN:VEVENT" not in raw: raise ValueError("Calendrier ICS invalide")
    raw=re.sub(r"\r?\n[ \t]","",raw)
    rows=[]
    for block in raw.split("BEGIN:VEVENT")[1:]:
        data={}
        for line in block.split("END:VEVENT")[0].splitlines():
            if ":" in line:
                key,value=line.split(":",1); data[key.split(";")[0]]=(key,value)
        if "SUMMARY" not in data or "DTSTART" not in data: continue
        key,value=data["DTSTART"]
        if "T" not in value: continue # all-day holidays are not releases
        try:
            tz=timezone.utc if value.endswith("Z") else ((NY if key.split("TZID=")[1].split(";")[0] in ("US-Eastern","US/Eastern","Eastern Standard Time") else ZoneInfo(key.split("TZID=")[1].split(";")[0])) if "TZID=" in key else NY)
            date=datetime.strptime(value.rstrip("Z"),"%Y%m%dT%H%M%S").replace(tzinfo=tz)
            title=data["SUMMARY"][1].replace(r"\,",",").replace(r"\n"," ")
            rows.append(event(title,date,"BLS","https://www.bls.gov/schedule/"))
        except (ValueError,KeyError): continue
    if not rows: raise ValueError("Aucune publication BLS lisible")
    return rows

class Tables(HTMLParser):
    def __init__(self): super().__init__(); self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr": self.row=[]
        if tag in ("td","th") and self.row is not None: self.cell=[]
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split())); self.cell=None
        if tag=="tr" and self.row is not None: self.rows.append(self.row); self.row=None

def parse_bea(raw,year,url):
    tbl=Tables(); tbl.feed(raw)
    rows=[]
    for r in tbl.rows:
        if len(r)<3: continue
        m=re.search(r"([A-Z][a-z]+ \d{1,2})\s+(\d{1,2}:\d{2}\s*[AP]M)",r[0],re.I)
        if not m: continue
        try: d=datetime.strptime(f"{m[1]} {year} {m[2]}","%B %d %Y %I:%M %p").replace(tzinfo=NY)
        except ValueError: continue
        if r[2]: rows.append(event(r[2],d,"BEA",url))
    if not rows: raise ValueError("Format du calendrier BEA non reconnu")
    return rows

def refresh():
    now=datetime.now(PARIS)
    for name,url in SOURCES.items():
        try:
            raw=download(url)
            if name=="BLS":
                rows=parse_ics(raw)
                months=[datetime.fromisoformat(r["time"]).astimezone(NY).strftime("%Y-%m") for r in rows]
                if not min(months)<=now.strftime("%Y-%m")<=max(months): raise ValueError("Le calendrier BLS ne couvre pas ce mois")
            else:
                # The year header must agree with the requested year.
                if not re.search(r"Year\s*(?:<[^>]*>\s*)*"+str(now.year),raw,re.I):
                    raise ValueError("Année du calendrier BEA non confirmée")
                rows=parse_bea(raw,now.year,url)
            result=dict(ok=True,events=rows,checked=time.time(),currency="USD")
        except Exception as e: result=dict(ok=False,events=[],error=str(e),checked=time.time(),currency="USD")
        with lock: state[name]=result
def loop():
    while True:
        refresh(); time.sleep(900)
def snapshot():
    today=datetime.now(PARIS).date()
    def same_day(r):
        return datetime.fromisoformat(r["time"]).astimezone(PARIS).date()==today
    with lock: data=dict(state)
    rows=[r for s in data.values() for r in s["events"] if same_day(r)]
    checks={k:{x:y for x,y in data.get(k,{"ok":False,"error":"Chargement","currency":"USD"}).items() if x!="events"} for k in SOURCES}
    for name,currency in (("FED","USD"),("BCE","EUR"),("BOE","GBP"),("BOJ","JPY")):
        s=macro().get(name,{})
        checks[name]=dict(ok=s.get("ok",False),currency=currency,error=s.get("error"),kind="published")
        for r in s.get("items",[]):
            try:
                dt=parsedate_to_datetime(r["date"])
                if dt.tzinfo is None: continue
                e=event(r["title"],dt,name,r["url"],currency,"published")
                if same_day(e): rows.append(e)
            except (TypeError,ValueError,KeyError): continue
    return dict(ok=True,date=str(today),timezone="Europe/Paris",sources=checks,events=sorted(rows,key=lambda r:r["time"]))
threading.Thread(target=loop,daemon=True).start()
