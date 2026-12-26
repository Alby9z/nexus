"""Deterministic account monitor: never grants trading permissions."""
import math, time, sqlite3
from pathlib import Path
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo
DB=Path(__file__).with_name("nexus_cycles.sqlite")
def today():
    return datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()
def valid_floor(v):
    if isinstance(v,bool): raise ValueError("Montant invalide")
    v=float(v)
    if not math.isfinite(v) or not 0<v<=1e12: raise ValueError("Plancher positif requis")
    return v
def save_limits(account,daily,total):
    if not account.get("ok") or not account.get("account_ref"): raise ValueError("Compte MT5 indisponible")
    daily,total=valid_floor(daily),valid_floor(total)
    with closing(sqlite3.connect(DB,timeout=10)) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS risk_limits(account_ref TEXT PRIMARY KEY, day TEXT, currency TEXT, daily REAL, total REAL, saved REAL)")
        c.execute("INSERT OR REPLACE INTO risk_limits VALUES(?,?,?,?,?,?)",(account["account_ref"],today(),account["currency"],daily,total,time.time()))
    return {"ok":True,"currency":account["currency"],"day":today(),"daily":daily,"total":total}
def load_limits(account):
    with closing(sqlite3.connect(DB,timeout=10)) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS risk_limits(account_ref TEXT PRIMARY KEY, day TEXT, currency TEXT, daily REAL, total REAL, saved REAL)")
        row=c.execute("SELECT day,currency,daily,total,saved FROM risk_limits WHERE account_ref=?",(account.get("account_ref",""),)).fetchone()
    return dict(zip(("day","currency","daily","total","saved"),row)) if row else None
def check(account,quotes,limits,now=None,day=None):
    now=time.time() if now is None else now
    day=today() if day is None else day
    reasons=[]
    result={"execution":"locked","mode":"read_only","checked":now,"status":"not_validated","reasons":reasons,"limits":limits,
            "currency":account.get("currency"),"demo":account.get("demo"),"equity":account.get("equity"),"balance":account.get("balance"),
            "position_count":len(account.get("positions",[])), "margin_free":account.get("margin_free"),"additional_stop_loss":account.get("additional_stop_loss")}
    if not account.get("ok"): reasons.append("Compte indisponible");return result
    if not account.get("demo"): reasons.append("Compte non identifié comme démo")
    if abs(now-account.get("updated",0))>60: reasons.append("Données de compte anciennes")
    if account.get("unquantified_positions") or account.get("additional_stop_loss") is None: reasons.append("Risque de position non quantifiable")
    for symbol,q in quotes.items():
        age=now-q.get("time",0)
        if not q.get("ok") or not -5<=age<=120:
            reasons.append(symbol+": cotation indisponible, ancienne ou horloge décalée")
    if not limits or limits.get("day")!=day or limits.get("currency")!=account.get("currency"):
        reasons.append("Confirmer les deux planchers FTMO du jour dans la devise du compte")
        return result
    try:
        equity=float(account["equity"]);extra=float(account["additional_stop_loss"])
        daily,total=valid_floor(limits["daily"]),valid_floor(limits["total"])
        if not all(map(math.isfinite,(equity,extra))) or extra<0: raise ValueError()
        projected=equity-extra
        result.update(projected_equity=projected,daily_headroom=projected-daily,total_headroom=projected-total)
        if min(result["daily_headroom"],result["total_headroom"])<=0:
            reasons.append("Plancher atteint ou dépassé");result["status"]="breach"
        elif not reasons: result["status"]="above_confirmed_floors"
        else: result["status"]="incomplete"
    except (ValueError,TypeError,KeyError): reasons.append("Projection du risque indisponible")
    return result
