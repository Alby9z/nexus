"""FAUX module MetaTrader5 pour tests hors Windows : rejoue data/market.sqlite3. Jamais importe par l'application normale
(il faut mettre tests/replay dans PYTHONPATH). Les prix sont de vraies bougies archivees ; compte et ticks sont simules."""
import os,sqlite3,time
from types import SimpleNamespace as N
import numpy as np
DB=os.environ.get("NEXUS_REPLAY_DB",""); LEAD=7200
_f=("M1","M5","M15","M30","H1","H4","D1")
for _i,_k in enumerate(_f): globals()["TIMEFRAME_"+_k]=_i
SEC=(60,300,900,1800,3600,14400,86400)
ORDER_TYPE_BUY,ORDER_TYPE_SELL,POSITION_TYPE_BUY,POSITION_TYPE_SELL=0,1,0,1
DEAL_TYPE_BUY,DEAL_TYPE_SELL,DEAL_TYPE_BALANCE=0,1,2
DEAL_ENTRY_IN,DEAL_ENTRY_OUT,DEAL_ENTRY_INOUT,DEAL_ENTRY_OUT_BY=0,1,2,3
ACCOUNT_TRADE_MODE_DEMO,SYMBOL_TRADE_MODE_DISABLED=0,0
def initialize(**k): return True
def shutdown(): pass
def last_error(): return (0,"replay")
def terminal_info(): return N(connected=True)
def account_info(): return N(login=1,server="REPLAY",currency="USD",trade_mode=0,balance=10000.,equity=10000.,profit=0.,margin=0.,margin_free=10000.,margin_level=0.)
def positions_get(): return ()
def history_deals_get(a,b): return ()
def symbol_select(s,v): return True
def _q(sql,a=()):
    c=sqlite3.connect(f"file:{DB}?mode=ro",uri=True)
    try: return c.execute(sql,a).fetchall()
    finally: c.close()
_names=None; _last={}
def _last_close(s):
    if s not in _last:
        r=_q("SELECT close,time FROM candles WHERE symbol=? AND timeframe='M15' ORDER BY time DESC LIMIT 1",(s,)); _last[s]=r[0] if r else None
    return _last[s]
FIAT="EUR USD GBP JPY AUD CAD CHF NZD CZK HUF NOK PLN CNH HKD ILS MXN SEK SGD ZAR".split()
def symbol_info(s):
    if not _last_close(s): return None
    fx=s[:3] in FIAT and s[3:] in FIAT; d=(3 if s[3:] in("JPY","HUF") else 5) if fx else 2
    crypto=s.endswith("USD") and not fx and s[:3] not in("XAU","XAG","XPT","XPD","XCU")
    g="Forex" if fx else "Crypto" if crypto else "Metals CFD" if s.startswith("X") and len(s)==6 else "Cash CFD" if ".cash" in s else "Agriculture" if s.endswith(".c") else "Equities I CFD"
    return N(name=s,visible=True,point=10.**-d,digits=d,trade_tick_size=10.**-d,currency_base=s[:3] if fx else "EUR",currency_profit=s[3:6] if fx else "EUR",volume_min=.01,volume_step=.01,volume_max=50.,trade_mode=4,path=g+"\\"+s)
def symbols_get():
    global _names
    if _names is None: _names=[r[0] for r in _q("SELECT DISTINCT symbol FROM candles WHERE timeframe='M15'")]
    return [symbol_info(s) for s in _names]
def symbol_info_tick(s):
    r=_last_close(s)
    if not r: return None
    live=s in("BTCUSD","ETHUSD") or os.environ.get("NEXUS_REPLAY_LIVE")=="1"; p=symbol_info(s).point
    return N(bid=r[0],ask=r[0]+11*p,time=int(time.time())+LEAD if live else r[1]+890)
def order_calc_profit(t,s,v,a,b):
    c=100000 if s[:3] in FIAT and s[3:] in FIAT else 1; return (b-a)*(1 if t==0 else -1)*v*c*(1/150 if s.endswith("JPY") else 1)
def order_calc_margin(t,s,v,p): return v*p*1000
_dt=[("time","i8"),("open","f8"),("high","f8"),("low","f8"),("close","f8"),("tick_volume","u8"),("spread","i4"),("real_volume","u8")]
def copy_rates_from_pos(s,f,start,n):
    r=_q("SELECT time,open,high,low,close,tick_volume FROM candles WHERE symbol=? AND timeframe=? ORDER BY time DESC LIMIT ? OFFSET ?",(s,_f[f],n,start))
    if len(r)<n and f!=2: # agrege le M15 archive si la temporalite manque
        k=SEC[f]
        if k<900: return None
        g={}
        for t,o,h,l,c,v in _q("SELECT time,open,high,low,close,tick_volume FROM candles WHERE symbol=? AND timeframe='M15' ORDER BY time",(s,)):
            x=g.setdefault(t//k*k,[o,h,l,c,0]); x[1]=max(x[1],h);x[2]=min(x[2],l);x[3]=c;x[4]+=v
        if len(g)>len(r): r=[(t,*x) for t,x in sorted(g.items(),reverse=True)][start:start+n]
    return np.array([(*x,11,0) for x in reversed(r)],dtype=_dt) if r else None
