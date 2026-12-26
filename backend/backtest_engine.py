"""Chronological, research-only bar simulation. No execution/trade APIs."""
import math
from strategy_engine import evaluate, closed_history

WARMUP=300
LOOKBACK=500
NAMES=("Trend Following","RSI Reversal","MACD Momentum","Bollinger Reversion","Donchian Breakout","Volatility Engine","SMC","ICT","Ichimoku Kinko Hyo")
def validate_cost(value):
    v=float(value)
    if not math.isfinite(v) or not 0<=v<=1000: raise ValueError("Coût invalide : 0 à 1000 points de base")
    return v

def summarize(samples):
    capital=100.; peak=100.; dd=0.; curve=[100.]
    wins=0; gains=0.; losses=0.; gross=100.; trades=0
    for r in samples:
        if r is not None:
            trades+=1
            g,n=r
            wins+=n>0
            gains+=max(n,0);losses+=max(-n,0)
            gross=max(0.,gross*(1+g))
            capital=max(0.,capital*(1+n))
            peak=max(peak,capital); dd=max(dd,1-capital/peak)
        curve.append(capital)
    # retain initial and final points when downsampling
    step=max(1,math.ceil((len(curve)-1)/125))
    reduced=curve[::step]
    if (len(curve)-1)%step: reduced.append(curve[-1])
    return dict(trades=trades,wins=wins,win_rate=100*wins/trades if trades else None,
                gross_return=gross-100 if trades else None,net_return=capital-100 if trades else None,
                max_drawdown=100*dd if trades else None,profit_factor=gains/losses if losses else None,
                curve=[round(x,6) for x in reduced],opportunities=len(samples))

def walk_forward(results, train=100, test=30):
    """Rolling selection of a fixed strategy on past net returns only."""
    keys=[k for k in results if k!="Q06"]
    n=len(results[keys[0]])
    folds=[]; out=[]
    for start in range(train,n-test+1,test):
        scores={}
        for k in keys:
            past=results[k][start-train:start]
            trades=[x[1] for x in past if x is not None]
            if len(trades)>=10:
                scores[k]=sum(math.log1p(max(-.999999,r)) for r in trades)
        best=max(scores,key=scores.get) if scores else None
        chosen=best if best and scores[best]>0 else None
        block=results[chosen][start:start+test] if chosen else [None]*test
        out.extend(block)
        folds.append(dict(train_start=start-train,train_end=start-1,test_start=start,test_end=start+test-1,selected=chosen,metrics=summarize(block)))
    return dict(method="rolling past-only selection; no future data; flat if no positive training score",train=train,test=test,folds=folds,aggregate=summarize(out),status="ready" if folds else "insufficient_history")

def simulate(b,spread_bps,commission_bps,slippage_bps,advanced=False):
    cost=sum(map(validate_cost,(spread_bps,commission_bps,slippage_bps)))/10000
    if len(b)<WARMUP+31: raise ValueError("Historique insuffisant : au moins 331 bougies clôturées")
    for x in b:
        if not all(math.isfinite(x[k]) and x[k]>0 for k in ("open","high","low","close")): raise ValueError("Prix historique invalide")
        if x["low"]>min(x["open"],x["close"]) or x["high"]<max(x["open"],x["close"]): raise ValueError("Bougie OHLC incohérente")
    if any(b[i]["time"]>=b[i+1]["time"] for i in range(len(b)-1)): raise ValueError("Historique désordonné")
    results={f"Q{i:02d}":[] for i in range(1,10)}
    execution_times=[]
    for i in range(WARMUP-1,len(b)-1):
        # signal at close i; only data through i used. Entry / exit both on i+1.
        rows=evaluate(b[max(0,i-LOOKBACK+1):i+1],detailed=False)
        future=b[i+1]
        price_return=future["close"]/future["open"]-1
        execution_times.append(future["time"])
        for row in rows:
            direction={"HAUSSIER":1,"BAISSIER":-1}.get(row["signal"],0)
            g=direction*price_return
            results[row["id"]].append((g,g-cost) if direction else None)
    split=max(1,int(len(execution_times)*.7))
    quantitative=__import__("quant_bridge").research(results) if advanced else None
    from collective_adaptation import learn
    learning=learn(results,execution_times,cost)
    return dict(learning=learning,walk_forward=walk_forward(results),quantitative=quantitative,bars=len(b),warmup=WARMUP,lookback=LOOKBACK,opportunities=len(execution_times),
        first=execution_times[0],last=execution_times[-1],validation_first=execution_times[split],
        validation_opportunities=len(execution_times)-split,
        strategies=[dict(id=k,name=NAMES[i],directional=k!="Q06",all=summarize(v),
                         first_block=summarize(v[:split]),validation=summarize(v[split:])) for i,(k,v) in enumerate(results.items())])

def snapshot(symbol,frame,count,spread_bps,commission_bps,slippage_bps):
    if count not in (500,1000,2000): raise ValueError("Historique autorisé : 500, 1000 ou 2000 bougies")
    costs=dict(spread_bps=validate_cost(spread_bps),commission_bps=validate_cost(commission_bps),slippage_bps=validate_cost(slippage_bps))
    b=closed_history(symbol,frame,count)
    r=simulate(b,advanced=True,**costs)
    return dict(ok=True,source="MT5",mode="research_only",symbol=symbol,frame=frame,requested=count,costs=costs,
                method="Signal clôture i, entrée ouverture i+1, sortie clôture i+1; capital indexé 100, une position sans levier par stratégie; frais forfaitaires aller-retour en points de base",
                time_basis="MT5 raw timestamp, server offset not verified",**r)
