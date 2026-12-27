"""Mathematiques financieres : valeur temps, obligations, parite des taux, Black-Scholes-Merton."""
import math
from scipy.optimize import brentq

N = lambda x: .5 * math.erfc(-x / math.sqrt(2))
phi = lambda x: math.exp(-x * x / 2) / math.sqrt(2 * math.pi)


def _finite(*v):
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in v):
        raise ValueError("Nombre fini requis")


def simple_interest(principal, rate, years):
    _finite(principal, rate, years); return principal * (1 + rate * years)


def future_value(pv, rate, years, payment=0., m=1):
    """rate annuel nominal, m capitalisations par an, payment verse en fin de periode."""
    _finite(pv, rate, years, payment, m)
    if m < 1 or rate / m <= -1: raise ValueError("Taux ou frequence invalide")
    i, n = rate / m, years * m; g = (1 + i) ** n
    return pv * g + payment * ((g - 1) / i if i else n)


def present_value(fv, rate, years, payment=0., m=1):
    _finite(fv, rate, years, payment, m)
    if m < 1 or rate / m <= -1: raise ValueError("Taux ou frequence invalide")
    i, n = rate / m, years * m; d = (1 + i) ** -n
    return fv * d + payment * ((1 - d) / i if i else n)


def npv(rate, flows):
    """flows[0] est verse immediatement."""
    _finite(rate, *flows)
    if rate <= -1: raise ValueError("Taux invalide")
    return sum(c / (1 + rate) ** t for t, c in enumerate(flows))


def irr(flows):
    signs = [c > 0 for c in flows if c]
    changes = sum(a != b for a, b in zip(signs, signs[1:]))
    if changes == 0: raise ValueError("Aucun changement de signe : TRI inexistant")
    if changes > 1: raise ValueError("Plusieurs changements de signe : TRI non unique")
    return brentq(lambda r: npv(r, flows), -.9999, 1e4, xtol=1e-12)


def forward_rate(spot, r_domestic, r_foreign, years):
    """Parite couverte, capitalisation continue. spot = domestique par unite etrangere."""
    _finite(spot, r_domestic, r_foreign, years)
    if spot <= 0: raise ValueError("Cours positif requis")
    return spot * math.exp((r_domestic - r_foreign) * years)


def _coupons(face, coupon, years, m):
    n = round(years * m)
    if n < 1 or abs(n - years * m) > 1e-9 or face <= 0 or coupon < 0: raise ValueError("Obligation invalide (nombre entier de coupons)")
    return [(k, face * coupon / m + (face if k == n else 0)) for k in range(1, n + 1)]


def bond_price(face, coupon, y, years, m=2):
    if y / m <= -1: raise ValueError("Rendement invalide")
    return sum(c / (1 + y / m) ** k for k, c in _coupons(face, coupon, years, m))


def bond_yield(price, face, coupon, years, m=2):
    if price <= 0: raise ValueError("Prix positif requis")
    return brentq(lambda y: bond_price(face, coupon, y, years, m) - price, -.99 * m, 10., xtol=1e-13)


def bond(face, coupon, y, years, m=2):
    p = bond_price(face, coupon, y, years, m); f = _coupons(face, coupon, years, m); i = y / m
    mac = sum(k / m * c / (1 + i) ** k for k, c in f) / p
    conv = sum(c * k * (k + 1) / (1 + i) ** (k + 2) for k, c in f) / (p * m * m)
    mod = mac / (1 + i)
    return dict(price=p, macaulay=mac, modified=mod, convexity=conv, dv01=mod * p / 1e4)


def black_scholes(s, k, t, r, vol, q=0., kind="call"):
    """Option europeenne, vol et taux constants. vega et rho pour 1.00 (100 points) ; theta par an."""
    _finite(s, k, t, r, vol, q)
    if min(s, k, t, vol) <= 0 or kind not in ("call", "put"): raise ValueError("Parametres d'option invalides")
    sq = vol * math.sqrt(t); d1 = (math.log(s / k) + (r - q + vol * vol / 2) * t) / sq; d2 = d1 - sq
    w = 1 if kind == "call" else -1; a, b = s * math.exp(-q * t), k * math.exp(-r * t)
    return dict(price=w * (a * N(w * d1) - b * N(w * d2)), delta=w * math.exp(-q * t) * N(w * d1),
                gamma=math.exp(-q * t) * phi(d1) / (s * sq), vega=a * phi(d1) * math.sqrt(t),
                theta=-a * phi(d1) * vol / (2 * math.sqrt(t)) - w * r * b * N(w * d2) + w * q * a * N(w * d1),
                rho=w * t * b * N(w * d2), d1=d1, d2=d2)


def implied_volatility(price, s, k, t, r, q=0., kind="call"):
    a, b = s * math.exp(-q * t), k * math.exp(-r * t)
    lo, hi = (max(a - b, 0), a) if kind == "call" else (max(b - a, 0), b)
    if not lo < price < hi: raise ValueError("Prix hors des bornes d'arbitrage")
    f = lambda v: black_scholes(s, k, t, r, v, q, kind)["price"] - price
    if f(1e-4) > 0 or f(10.) < 0: raise ValueError("Volatilite implicite hors de l'intervalle 0,01 % a 1000 %")
    return brentq(f, 1e-4, 10., xtol=1e-12)
