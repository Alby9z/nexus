"""Read-only MT5 desk. No order placement or modification."""
import math, time, re, hashlib
from decimal import Decimal, ROUND_FLOOR
import MetaTrader5 as mt5
from quote_reader import lock

TERMINAL=r"C:\Program Files\MetaTrader 5\terminal64.exe"
def connect():
    if not mt5.initialize(path=TERMINAL,timeout=10000): raise RuntimeError("MT5 indisponible")
    terminal=mt5.terminal_info()
    a=mt5.account_info()
    if not terminal or not terminal.connected or not a: raise RuntimeError("Terminal déconnecté")
    return a

def symbol_info(symbol):
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}",symbol): raise ValueError("Symbole invalide")
    i=mt5.symbol_info(symbol)
    if i is None: raise ValueError("Symbole absent chez le courtier")
    if not i.visible and not mt5.symbol_select(symbol,True): raise ValueError("Symbole inaccessible")
    return i

def unit_for(i):
    # Conventional FX pip; for non-FX use the broker's minimum price increment.
    fx=not i.name.upper().startswith(("XAU","XAG","BTC","ETH","LTC","XRP")) and i.currency_base in {"EUR","USD","GBP","JPY","AUD","CAD","CHF","NZD","CZK","HUF","NOK","PLN","CNH","HKD","ILS","MXN","SEK","SGD","ZAR"} and i.currency_profit in {"EUR","USD","GBP","JPY","AUD","CAD","CHF","NZD","CZK","HUF","NOK","PLN","CNH","HKD","ILS","MXN","SEK","SGD","ZAR"}
    return (i.point*(10 if i.digits in (3,5) else 1),"pip") if fx else (i.trade_tick_size or i.point,"tick")

def one_quote(symbol,a):
    i=symbol_info(symbol)
    t=mt5.symbol_info_tick(symbol)
    if not t or t.bid<=0 or t.ask<t.bid or not t.time: raise RuntimeError("Aucune cotation exploitable")
    unit,label=unit_for(i)
    buy=mt5.order_calc_profit(mt5.ORDER_TYPE_BUY,symbol,1.0,t.ask,t.ask+unit)
    sell=mt5.order_calc_profit(mt5.ORDER_TYPE_SELL,symbol,1.0,t.bid,t.bid-unit)
    return dict(ok=True,symbol=symbol,bid=t.bid,ask=t.ask,digits=i.digits,pip=unit,unit_label=label,
        spread=(t.ask-t.bid)/unit,pip_value=buy,pip_value_sell=sell,currency=a.currency,time=t.time,
        age_seconds=round(time.time()-t.time),demo=a.trade_mode==mt5.ACCOUNT_TRADE_MODE_DEMO,
        volume_min=i.volume_min,volume_step=i.volume_step,volume_max=i.volume_max)

def markets(symbols):
    if not 1<=len(symbols)<=12: raise ValueError("1 à 12 symboles autorisés")
    with lock:
        try:
            a=connect()
            quotes={}
            for s in dict.fromkeys(symbols):
                try: quotes[s]=one_quote(s,a)
                except Exception as e: quotes[s]=dict(ok=False,error=str(e))
            return dict(ok=True,quotes=quotes,updated=time.time())
        finally: mt5.shutdown()

def account():
    with lock:
        try:
            a=connect()
            positions=mt5.positions_get()
            if positions is None: raise RuntimeError("Positions indisponibles")
            extra=0.;unknown=0;rows=[]
            for pos in positions:
                loss=None
                t=mt5.symbol_info_tick(pos.symbol)
                if pos.sl>0 and t and t.bid>0 and t.ask>0 and abs(time.time()-t.time)<=120:
                    buy=pos.type==mt5.POSITION_TYPE_BUY
                    price=t.bid if buy else t.ask
                    diff=mt5.order_calc_profit(mt5.ORDER_TYPE_BUY if buy else mt5.ORDER_TYPE_SELL,pos.symbol,pos.volume,price,pos.sl)
                    if diff is not None and math.isfinite(diff):
                        loss=max(0.,-diff); extra+=loss
                if loss is None: unknown+=1
                rows.append(dict(symbol=pos.symbol,side="LONG" if pos.type==mt5.POSITION_TYPE_BUY else "SHORT",volume=pos.volume,sl=pos.sl,profit=pos.profit,additional_loss=loss))
            return dict(ok=True,account_ref=hashlib.sha256((str(a.login)+"|"+str(a.server)).encode()).hexdigest(),currency=a.currency,demo=a.trade_mode==mt5.ACCOUNT_TRADE_MODE_DEMO,
                balance=a.balance,equity=a.equity,profit=a.profit,margin=a.margin,margin_free=a.margin_free,
                margin_level=a.margin_level,positions=rows,unquantified_positions=unknown,
                additional_stop_loss=extra if not unknown else None,updated=time.time(),execution="locked")
        finally: mt5.shutdown()

def transactions():
    """Read-only positions and executed buy/sell deals, rolling 30 days, newest 20."""
    from datetime import datetime, timedelta, timezone
    end=datetime.now(timezone.utc); start=end-timedelta(days=30)
    def val(x):
        return float(x) if x is not None and math.isfinite(float(x)) else None
    with lock:
        try:
            a=connect()
            positions=mt5.positions_get()
            if positions is None: raise RuntimeError("Positions MT5 indisponibles")
            rows=[dict(symbol=x.symbol,side="LONG" if x.type==mt5.POSITION_TYPE_BUY else "SHORT",volume=val(x.volume),entry=val(x.price_open),sl=val(x.sl),tp=val(x.tp),profit=val(x.profit),time=int(x.time)) for x in positions]
            deals=mt5.history_deals_get(start,end)
            history=None; count=None
            if deals is not None:
                trade_deals=[x for x in deals if x.type in (mt5.DEAL_TYPE_BUY,mt5.DEAL_TYPE_SELL)]
                count=len(trade_deals)
                types={mt5.DEAL_ENTRY_IN:"ENTRÉE",mt5.DEAL_ENTRY_OUT:"SORTIE",mt5.DEAL_ENTRY_INOUT:"REVERSE",mt5.DEAL_ENTRY_OUT_BY:"SORTIE PAR"}
                history=[]
                for x in sorted(trade_deals,key=lambda x:(x.time_msc,x.ticket),reverse=True)[:20]:
                    parts=[val(x.profit),val(x.commission),val(x.swap),val(x.fee)]
                    history.append(dict(symbol=x.symbol,side="ACHAT" if x.type==mt5.DEAL_TYPE_BUY else "VENTE",entry=types.get(x.entry,"AUTRE"),volume=val(x.volume),price=val(x.price),time=int(x.time),net=sum(parts) if all(v is not None for v in parts) else None))
            return dict(ok=True,currency=a.currency,demo=a.trade_mode==mt5.ACCOUNT_TRADE_MODE_DEMO,positions=rows,history=history,history_count=count,days=30,limit=20,updated=time.time(),execution="locked")
        finally: mt5.shutdown()

def number(q,k,minimum=0,maximum=1e12,default=None):
    raw=q.get(k,[default])[0]
    try: v=float(raw)
    except (ValueError,TypeError): raise ValueError("Champ invalide : "+k)
    if not math.isfinite(v) or not minimum<=v<=maximum: raise ValueError("Champ hors limites : "+k)
    return v

def rounded_volume(raw,i):
    lo,step,hi=map(lambda x: Decimal(str(x)),(i.volume_min,i.volume_step,i.volume_max))
    if step<=0 or lo<=0 or hi<lo: raise ValueError("Règles de volume indisponibles")
    raw=min(Decimal(str(raw)),hi)
    if raw<lo: return 0.
    return float(lo+((raw-lo)/step).to_integral_value(rounding=ROUND_FLOOR)*step)

def calculate(q):
    symbol=q.get("symbol",["EURUSD"])[0]; mode=q.get("mode",["position"])[0]
    side=q.get("side",["buy"])[0]
    if mode not in ("position","pip","margin") or side not in ("buy","sell"): raise ValueError("Mode invalide")
    with lock:
        try:
            a=connect(); i=symbol_info(symbol); qt=one_quote(symbol,a)
            action=mt5.ORDER_TYPE_BUY if side=="buy" else mt5.ORDER_TYPE_SELL
            entry=number(q,"entry",1e-12,default=qt["ask"] if side=="buy" else qt["bid"])
            unit,label=unit_for(i)
            common=dict(ok=True,mode=mode,currency=a.currency,symbol=symbol,unit=unit,unit_label=label,
                quote_time=qt["time"],volume_min=i.volume_min,volume_max=i.volume_max,volume_step=i.volume_step)
            if mode=="position":
                stop=number(q,"stop",1e-12)
                if (side=="buy" and stop>=entry) or (side=="sell" and stop<=entry): raise ValueError("Stop loss du mauvais côté de l'entrée")
                budget=number(q,"budget",0.000001); fee=number(q,"fee",0,default=0)
                # Use a valid broker volume as the calculation reference.
                per=mt5.order_calc_profit(action,symbol,i.volume_min,entry,stop)
                if per is None or per>=0: raise ValueError("Perte au stop non calculable")
                per_lot=abs(per)/i.volume_min+fee
                lots=rounded_volume(budget/per_lot,i)
                if lots<=0: return dict(common,lots=0,loss=0,margin=0,stop_distance=abs(entry-stop)/unit,message="Budget inférieur au lot minimal")
                loss=mt5.order_calc_profit(action,symbol,lots,entry,stop)
                if loss is None: raise ValueError("Perte indisponible")
                # Verify actual rounded volume against budget rather than relying only on proportional estimate.
                if abs(loss)+fee*lots>budget+1e-8: raise ValueError("Budget dépassé après arrondi")
                margin=mt5.order_calc_margin(action,symbol,lots,entry)
                return dict(common,lots=lots,loss=abs(loss)+fee*lots,margin=margin,stop_distance=abs(entry-stop)/unit,margin_free=a.margin_free,fee=fee)
            lots=number(q,"lots",1e-12,maximum=1e6)
            if abs(rounded_volume(lots,i)-lots)>1e-9: raise ValueError("Volume non conforme au pas/min/max du courtier")
            if mode=="margin":
                margin=mt5.order_calc_margin(action,symbol,lots,entry)
                if margin is None: raise ValueError("Marge indisponible")
                return dict(common,lots=lots,margin=margin,margin_free=a.margin_free)
            dist=number(q,"distance",0,default=1)
            exit_price=entry+(1 if side=="buy" else -1)*unit
            if exit_price<=0: raise ValueError("Prix de sortie invalide")
            v=mt5.order_calc_profit(action,symbol,lots,entry,exit_price)
            if v is None: raise ValueError("Valeur indisponible")
            return dict(common,lots=lots,pip_value=abs(v),distance=dist,amount=abs(v)*dist)
        finally: mt5.shutdown()


def symbol_catalog():
    with lock:
        try:
            a=connect()
            items=mt5.symbols_get()
            if items is None: raise RuntimeError("Liste MT5 indisponible")
            rows=[]
            for i in items:
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}",i.name): continue
                if i.trade_mode==mt5.SYMBOL_TRADE_MODE_DISABLED or i.volume_min<=0 or i.volume_step<=0: continue
                rows.append(dict(symbol=i.name,group=(i.path.split("\\")[0] or "Autres")))
            if not rows: raise RuntimeError("Aucun instrument accessible")
            return dict(ok=True,currency=a.currency,symbols=sorted(rows,key=lambda x:(x["group"],x["symbol"])))
        finally: mt5.shutdown()

def eur_conversion(currency):
    """Account-currency units obtainable for one EUR at the last bid (or inverse ask)."""
    currency=currency.upper()
    if currency=="EUR": return 1.,None,None
    items=mt5.symbols_get()
    if items is None: raise RuntimeError("Conversion EUR indisponible")
    for base,profit,inverse in (("EUR",currency,False),(currency,"EUR",True)):
        candidates=[i for i in items if i.currency_base==base and i.currency_profit==profit and i.name.upper().startswith(base+profit)]
        candidates.sort(key=lambda i:(i.name.upper()!=base+profit,len(i.name)))
        for i in candidates:
            if not i.visible and not mt5.symbol_select(i.name,True): continue
            t=mt5.symbol_info_tick(i.name)
            if t and t.time>0 and math.isfinite(t.bid) and math.isfinite(t.ask) and 0<t.bid<=t.ask:
                return (1/t.ask if inverse else t.bid),i.name,t.time
    raise RuntimeError("Aucun taux de conversion "+currency+"/EUR disponible chez MT5")

def calculate_eur(q):
    symbol=q.get("symbol",["EURUSD"])[0]
    entry=number(q,"entry",1e-12);stop=number(q,"stop",1e-12);budget=number(q,"budget",0.000001)
    if entry==stop: raise ValueError("Le prix du stop loss doit être différent du prix d’entrée.")
    side="buy" if stop<entry else "sell"
    with lock:
        try:
            a=connect();i=symbol_info(symbol)
            rate,fx_symbol,fx_time=eur_conversion(a.currency)
            action=mt5.ORDER_TYPE_BUY if side=="buy" else mt5.ORDER_TYPE_SELL
            lo,step,hi=map(lambda x: Decimal(str(x)),(i.volume_min,i.volume_step,i.volume_max))
            if lo<=0 or step<=0 or hi<lo: raise ValueError("Règles de volume indisponibles")
            def loss_at(volume):
                value=mt5.order_calc_profit(action,symbol,float(volume),entry,stop)
                if value is None or not math.isfinite(value) or value>0: raise ValueError("Perte au stop non calculable pour cet instrument.")
                return abs(value)/rate
            # Find largest permitted volume within the euro budget. No order is sent.
            left,right=0,int(((hi-lo)/step).to_integral_value(rounding=ROUND_FLOOR))
            lots,loss=0.,0.
            while left<=right:
                mid=(left+right)//2;volume=lo+step*mid
                risk=loss_at(volume)
                if risk<=budget+1e-9:
                    lots,loss=float(volume),risk;left=mid+1
                else: right=mid-1
            if lots and loss<=0: raise ValueError("Perte trop petite pour être évaluée fiablement par MT5.")
            return dict(ok=True,symbol=symbol,currency="EUR",account_currency=a.currency,lots=lots,loss=loss,
                budget=budget,side=side,conversion_rate=rate,conversion_symbol=fx_symbol,conversion_time=fx_time,
                conversion_stale=bool(fx_time and abs(time.time()-fx_time)>120),volume_min=i.volume_min,
                message="Perte maximale inférieure au lot minimal." if not lots else None)
        finally: mt5.shutdown()
