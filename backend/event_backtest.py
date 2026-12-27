"""Backtest evenementiel de recherche. Aucune fonction d'ordre.

Signal a la cloture i, entree a l'ouverture i+1. Barres MT5 = Bid : un achat paie l'Ask a l'entree, une vente a la sortie.
Stop et objectif en multiples d'ATR 14. Si les deux sont touches dans la meme bougie, le stop est retenu.
Un gap au-dela du stop est execute a l'ouverture. Les frais ne sont payes qu'aux transactions, pas a chaque bougie.
"""
import math
from strategy_engine import evaluate
WARMUP=300; LOOKBACK=500
IDS=("Q01","Q02","Q03","Q04","Q05","Q07","Q08","Q09")
def signals(bars):
    out=[]
    for i in range(WARMUP-1,len(bars)-1):
        rows=evaluate(bars[max(0,i-LOOKBACK+1):i+1],detailed=False)
        m={r["id"]:{"HAUSSIER":1,"BAISSIER":-1}.get(r["signal"],0) for r in rows}
        v=next(r["metrics"] for r in rows if r["id"]=="Q06")
        out.append((i,m,v["atr14"],v["ratio"]))
    return out
def _spread(bar,point,bps):
    raw=bar.get("spread") or 0
    return raw*point if point and raw>0 else bar["open"]*bps/1e4
def run(bars,sig,key,point=0.,sl=1.5,tp=3.,max_hold=48,risk=.005,spread_bps=2.,commission_bps=.5,slippage_bps=.5):
    fee=(commission_bps+slippage_bps)/1e4 # par cote
    trades=[]; pos=None
    def close(i,price,why):
        nonlocal pos
        d=pos["side"]; gross=d*(price-pos["entry"]); cost=fee*(price+pos["entry"])
        r=(gross-cost)/pos["dist"]
        trades.append(dict(side=d,entry_time=bars[pos["i"]]["time"],exit_time=bars[i]["time"],entry=pos["entry"],exit=price,reason=why,r=r,
            pnl=risk*r,spread_r=pos["spread"]/pos["dist"],fee_r=cost/pos["dist"],bars=i-pos["i"]+1,regime=pos["regime"],i=pos["i"]))
        pos=None
    for i,m,atr,ratio in sig:
        want=m[key]; j=i+1; b=bars[j]; sp=_spread(b,point,spread_bps)
        if pos and want==-pos["side"]: close(j,b["open"]+(sp if pos["side"]<0 else 0),"signal inverse")
        elif pos and j-pos["i"]>=max_hold: close(j,b["open"]+(sp if pos["side"]<0 else 0),"duree max")
        if pos is None and want and atr>0:
            entry=b["open"]+(sp if want>0 else 0); dist=sl*atr
            pos=dict(side=want,entry=entry,dist=dist,stop=entry-want*dist,target=entry+want*tp*atr,i=j,spread=sp,regime="calme" if ratio<.8 else "agite" if ratio>1.2 else "normal")
        if pos:
            d=pos["side"]; add=sp if d<0 else 0; o,h,l=b["open"]+add,b["high"]+add,b["low"]+add
            if j>pos["i"] and d*(o-pos["stop"])<=0: close(j,o,"stop (gap)")
            elif (l<=pos["stop"] if d>0 else h>=pos["stop"]): close(j,pos["stop"],"stop")
            elif j>pos["i"] and d*(o-pos["target"])>=0: close(j,o,"objectif (gap)")
            elif (h>=pos["target"] if d>0 else l<=pos["target"]): close(j,pos["target"],"objectif")
    if pos:
        b=bars[-1]; close(len(bars)-1,b["close"]+(_spread(b,point,spread_bps) if pos["side"]<0 else 0),"fin des donnees")
    return trades
def summary(trades):
    n=len(trades)
    if not n: return dict(trades=0)
    eq=peak=1.; dd=0.
    for t in trades:
        eq*=1+t["pnl"]; peak=max(peak,eq); dd=max(dd,1-eq/peak)
    rs=[t["r"] for t in trades]; gain=sum(x for x in rs if x>0); loss=-sum(x for x in rs if x<0); mean=sum(rs)/n
    sd=math.sqrt(sum((x-mean)**2 for x in rs)/(n-1)) if n>1 else 0
    return dict(trades=n,win_rate=100*sum(x>0 for x in rs)/n,expectancy_r=mean,total_pct=100*(eq-1),max_drawdown_pct=100*dd,
        profit_factor=gain/loss if loss else None,t_stat=mean/(sd/math.sqrt(n)) if sd else None,avg_bars=sum(t["bars"] for t in trades)/n,
        cost_r=sum(t["spread_r"]+t["fee_r"] for t in trades)/n)
def backtest(bars,point=0.,split=.7,**k):
    if len(bars)<WARMUP+60: raise ValueError(f"Au moins {WARMUP+60} bougies cloturees necessaires")
    sig=signals(bars); cut=WARMUP+int((len(bars)-WARMUP)*split); out=[]
    for key in IDS:
        t=run(bars,sig,key,point,**k); eq=1.; curve=[[bars[WARMUP]["time"],0.]]
        for x in t:
            eq*=1+x["pnl"]; curve.append([x["exit_time"],100*(eq-1)])
        # Une position ouverte avant la coupure et fermee apres est exclue des deux blocs (purge).
        ins=[x for x in t if x["exit_time"]<bars[cut]["time"]]; oos=[x for x in t if x["entry_time"]>=bars[cut]["time"]]
        out.append(dict(id=key,all=summary(t),in_sample=summary(ins),out_sample=summary(oos),
            regimes={g:summary([x for x in t if x["regime"]==g]) for g in ("calme","normal","agite")},curve=curve,
            exits={w:sum(x["reason"]==w for x in t) for w in {x["reason"] for x in t}},trades=[{a:b for a,b in x.items() if a!="i"} for x in t[-30:]],r=[x["r"] for x in t]))
    return dict(bars=len(bars),first=bars[WARMUP]["time"],split=bars[cut]["time"],last=bars[-1]["time"],strategies=out)
