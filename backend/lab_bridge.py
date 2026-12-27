"""Pont entre le serveur (Python de MT5) et le moteur quantitatif isole. Lecture seule."""
import json,os,queue,subprocess,sys,threading,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from mt5_reader import candles,FRAMES
from quote_reader import lock as mt5_lock
import MetaTrader5 as mt5
ROOT=Path(__file__).resolve().parents[1]
_lock=threading.Lock(); _proc=None; _lines=None; _cache={}
def interpreter():
    for p in (os.environ.get("NEXUS_RESEARCH_PYTHON"),ROOT/".research-venv"/"Scripts"/"python.exe",ROOT.parent/"quantum-nexus-v2"/".research-venv"/"Scripts"/"python.exe"):
        if p and Path(p).is_file(): return str(p)
    return sys.executable
def _start():
    global _proc,_lines
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    _proc=subprocess.Popen([interpreter(),str(ROOT/"backend"/"lab_worker.py")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding="utf-8",creationflags=flags)
    _lines=queue.Queue(); p,q=_proc,_lines
    def pump():
        for line in p.stdout: q.put(line)
        q.put(None)
    threading.Thread(target=pump,daemon=True).start()
def call(op,timeout=60,**k):
    global _proc
    text=json.dumps(dict(op=op,**k),allow_nan=False)+"\n"
    with _lock:
        if _proc is None or _proc.poll() is not None: _start()
        try:
            _proc.stdin.write(text); _proc.stdin.flush(); line=_lines.get(timeout=timeout)
        except (OSError,queue.Empty) as e:
            _proc.kill(); _proc=None; raise RuntimeError("Moteur quantitatif : delai depasse ou processus interrompu") from e
        if line is None: _proc=None; raise RuntimeError("Moteur quantitatif indisponible : verifier numpy et scipy dans .research-venv")
    d=json.loads(line)
    if not d["ok"]: raise ValueError(d["error"])
    return d["result"]
def cached(key,build):
    if key in _cache: return _cache[key]
    v=build()
    if len(_cache)>60: _cache.pop(next(iter(_cache)))
    _cache[key]=v; return v
def history(symbol,frame,count):
    d=candles(symbol,frame,count,start_pos=1)
    if not d.get("ok"): raise RuntimeError(d.get("error","MT5 indisponible"))
    b=sorted(d["bars"],key=lambda x:x["time"])
    if len(b)<100: raise ValueError(symbol+" : historique insuffisant")
    return b
def point(symbol):
    with mt5_lock:
        try:
            if not mt5.initialize(path=r"C:\Program Files\MetaTrader 5\terminal64.exe",timeout=10000): raise RuntimeError("MT5 indisponible")
            i=mt5.symbol_info(symbol); return i.point if i else 0.
        finally: mt5.shutdown()
def analytics(symbol,frame,count):
    b=history(symbol,frame,count)
    r=cached(("a",symbol,frame,count,b[-1]["time"],b[-1]["close"]),lambda:call("analytics",t=[x["time"] for x in b],o=[x["open"] for x in b],h=[x["high"] for x in b],l=[x["low"] for x in b],c=[x["close"] for x in b]))
    return dict(ok=True,symbol=symbol,frame=frame,bars=len(b),last=b[-1]["time"],source="MT5",execution="locked",**r)
def aligned(symbols,frame,count):
    series={s:{x["time"]:x["close"] for x in history(s,frame,count)} for s in symbols}
    times=sorted(set.intersection(*(set(v) for v in series.values())))
    if len(times)<60: raise ValueError(f"Seulement {len(times)} dates communes")
    return times,series
def pair(a,b,frame,count):
    if a==b: raise ValueError("Deux instruments differents requis")
    t,s=aligned([a,b],frame,count)
    return dict(ok=True,a=a,b=b,frame=frame,common=len(t),last=t[-1],**cached(("p",a,b,frame,count,t[-1],len(t)),lambda:call("pair",a=[s[a][x] for x in t],b=[s[b][x] for x in t])))
def portfolio(symbols,frame,count,cap):
    symbols=list(dict.fromkeys(symbols))
    if not 2<=len(symbols)<=12: raise ValueError("2 a 12 instruments differents")
    t,s=aligned(symbols,frame,count)
    return dict(ok=True,frame=frame,first=t[0],last=t[-1],**cached(("f",tuple(symbols),frame,count,cap,t[-1],len(t)),lambda:call("portfolio",t=t,names=symbols,cap=cap,prices=[[s[k][x] for k in symbols] for x in t])))
_bt=threading.Lock()
def backtest(symbol,frame,count,sl,tp,hold,spread):
    from event_backtest import backtest as simulate
    b=history(symbol,frame,count); p=point(symbol); key=("b",symbol,frame,count,sl,tp,hold,spread,b[-1]["time"])
    def build():
        r=simulate(b,p,sl=sl,tp=tp,max_hold=hold,spread_bps=spread); s=call("significance",samples=[x.pop("r") for x in r["strategies"]])
        for x,a,h in zip(r["strategies"],s["p"],s["holm"]): x.update(p_value=a,p_holm=h)
        return r
    with _bt: r=cached(key,build)
    return dict(ok=True,symbol=symbol,frame=frame,spread_source="spread MT5 de chaque bougie" if p and any(x.get("spread") for x in b) else "forfait",execution="locked",
        params=dict(sl_atr=sl,tp_atr=tp,max_hold=hold,risk_pct=.5,commission_bps_side=.5,slippage_bps_side=.5),**r)
def health(): return dict(ok=True,interpreter=interpreter(),**call("ping",timeout=40))
