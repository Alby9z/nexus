import statistics as s,time
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from mt5_reader import candles
from structure_engine import detect
import server_clock
def ema(x,n):
    v=x[0]
    for a in x[1:]: v+=(a-v)*2/(n+1)
    return v
def evaluate(b, detailed=True):
    if len(b)<200: raise ValueError("200 closed candles required")
    c=[x["close"] for x in b]; h=[x["high"] for x in b]; l=[x["low"] for x in b]
    p=c[-1]; e20,e50,e200=[ema(c,n) for n in (20,50,200)]
    delta=[y-x for x,y in zip(c[-15:-1],c[-14:])]
    gain=sum(max(x,0) for x in delta);loss=sum(max(-x,0) for x in delta)
    rsi=100*gain/(gain+loss) if gain+loss else 50
    macd=ema(c,12)-ema(c,26)
    series=[ema(c[:i],12)-ema(c[:i],26) for i in range(len(c)-35,len(c)+1)]
    hist=macd-ema(series,9)
    mid=s.mean(c[-20:]);sd=s.pstdev(c[-20:])
    tr=[max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])) for i in range(1,len(c))]
    atr=s.mean(tr[-14:]);base=s.mean(tr[-50:])
    hi=max(h[-21:-1]);lo=min(l[-21:-1])
    swingsH=[h[i] for i in range(len(b)-50,len(b)-3) if h[i]>max(h[i-2:i]+h[i+1:i+3])]
    swingsL=[l[i] for i in range(len(b)-50,len(b)-3) if l[i]<min(l[i-2:i]+l[i+1:i+3])]
    bos=1 if swingsH and c[-2]<=swingsH[-1]<p else -1 if swingsL and c[-2]>=swingsL[-1]>p else 0
    sweep=1 if l[-1]<lo<p else -1 if h[-1]>hi>p else 0
    fvg=1 if l[-1]>h[-3] else -1 if h[-1]<l[-3] else 0
    rows=[]
    def add(name,d,rule,metrics):
        rows.append(dict(id="Q%02d"%(len(rows)+1),name=name,signal={1:"HAUSSIER",-1:"BAISSIER",0:"NEUTRE"}[d],rule=rule,metrics=metrics))
    add("Trend Following",1 if e20>e50>e200 else -1 if e20<e50<e200 else 0,"EMA alignment",dict(ema20=e20,ema50=e50,ema200=e200))
    add("RSI Reversal",1 if rsi<30 else -1 if rsi>70 else 0,"Simple RSI 14 extremes",dict(rsi=rsi))
    add("MACD Momentum",1 if hist>0 and macd>0 else -1 if hist<0 and macd<0 else 0,"MACD and histogram alignment",dict(macd=macd,histogram=hist))
    add("Bollinger Reversion",1 if p<mid-2*sd else -1 if p>mid+2*sd else 0,"20 periods, 2 deviations",dict(lower=mid-2*sd,upper=mid+2*sd))
    add("Donchian Breakout",1 if p>hi else -1 if p<lo else 0,"Break of previous 20 bars",dict(high=hi,low=lo))
    add("Volatility Engine",0,"ATR regime only; no directional signal",dict(atr14=atr,ratio=atr/base if base else 0))
    add("SMC",bos,"Confirmed swing break (BOS prototype)",dict(swing_high=swingsH[-1] if swingsH else None,swing_low=swingsL[-1] if swingsL else None,bos=bos))
    add("ICT",sweep,"Liquidity sweep of previous 20 bars; FVG separately detected",dict(sweep=sweep,fvg=fvg,previous_high=hi,previous_low=lo))
    def midpoint(n,shift=0):
        end=len(c)-shift
        return (max(h[end-n:end])+min(l[end-n:end]))/2
    tenkan,kijun=midpoint(9),midpoint(26)
    span_a=(midpoint(9,26)+midpoint(26,26))/2
    span_b=midpoint(52,26)
    direction=1 if p>max(span_a,span_b) and tenkan>kijun and p>h[-27] else -1 if p<min(span_a,span_b) and tenkan<kijun and p<l[-27] else 0
    add("Ichimoku Kinko Hyo",direction,"Cloud 9/26/52 shifted 26; Tenkan/Kijun and Chikou confirmation",dict(tenkan=tenkan,kijun=kijun,span_a=span_a,span_b=span_b,chikou=p,forward_a=(tenkan+kijun)/2,forward_b=midpoint(52)))
    if not detailed: return rows
    advanced=detect(b)
    for key in ('structure','order_blocks','breaker_blocks','premium_discount','range_low','range_high'): rows[6]['metrics'][key]=advanced[key]
    for key in ('ifvg','equal_highs','equal_lows','kill_zone','ny_time','ote','displacement','amd','tolerance'): rows[7]['metrics'][key]=advanced[key]
    return rows
def closed_history(symbol,frame,count):
    d=candles(symbol,frame,count,start_pos=1)
    if not d["ok"]: raise RuntimeError(d["error"])
    b=sorted(d["bars"],key=lambda x:x["time"])
    if len(b)<200: raise ValueError("Historique MT5 insuffisant : 200 bougies clôturées nécessaires")
    if len({x["time"] for x in b})!=len(b): raise ValueError("Horodatages dupliqués")
    return b

def snapshot(symbol="EURUSD",frame="H1"):
    b=closed_history(symbol,frame,500)
    rows=evaluate(b)
    # Recalculate only past prefixes for display. Identical directional rules; skip costly structural decorations.
    recent=range(max(199,len(b)-60),len(b))
    visual=[dict(time=b[i]["time"],open=b[i]["open"],high=b[i]["high"],low=b[i]["low"],close=b[i]["close"],metrics={r["id"]:r["metrics"] for r in evaluate(b[:i+1],detailed=False)}) for i in recent]
    return dict(ok=True,mode="research_only",symbol=symbol,frame=frame,last_utc=datetime.fromtimestamp(server_clock.utc(b[-1]["time"]),timezone.utc).isoformat(),last_bar=b[-1]["time"],time_basis=server_clock.status(),closed_bars=len(b),strategies=rows,visual=visual)
