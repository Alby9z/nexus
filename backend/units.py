"""Unite de cotation : pip conventionnel pour une vraie paire de devises, sinon increment minimal du courtier."""
FIAT={"EUR","USD","GBP","JPY","AUD","CAD","CHF","NZD","CZK","HUF","NOK","PLN","CNH","HKD","ILS","MXN","SEK","SGD","ZAR"}
def unit_for(i):
    # Un indice ou une action a une devise de base egale a sa devise de profit : ce n'est pas du Forex.
    base,profit=i.currency_base,i.currency_profit
    fx=base in FIAT and profit in FIAT and base!=profit and i.name.upper().startswith(base+profit)
    return (i.point*(10 if i.digits in (3,5) else 1),"pip") if fx else (i.trade_tick_size or i.point,"tick")
