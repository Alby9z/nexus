import threading
import MetaTrader5 as mt5
lock=threading.RLock()
def quote(symbol):
    with lock:
        try:
            if not mt5.initialize(path=r"C:\Program Files\MetaTrader 5\terminal64.exe",timeout=10000): raise RuntimeError("MT5 unavailable")
            a=mt5.account_info()
            i=mt5.symbol_info(symbol)
            t=mt5.symbol_info_tick(symbol)
            if not a or not i or not t or t.bid<=0 or t.ask<=0: raise RuntimeError("Quote unavailable")
            pip=.01 if symbol.startswith("XAU") or symbol[3:6]=="JPY" else .0001
            value=mt5.order_calc_profit(mt5.ORDER_TYPE_BUY,symbol,1.0,t.ask,t.ask+pip)
            return dict(ok=True,bid=t.bid,ask=t.ask,digits=i.digits,pip=pip,spread=(t.ask-t.bid)/pip,pip_value=value,currency=a.currency,time=t.time,demo=a.trade_mode==mt5.ACCOUNT_TRADE_MODE_DEMO)
        finally: mt5.shutdown()
