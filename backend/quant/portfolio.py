"""Portefeuille : Markowitz, parite des risques, contributions, CAPM."""
import math
import numpy as np
from scipy.optimize import minimize
from .stats import ols


def shrink(x):
    """Covariance Ledoit-Wolf (cible identite mise a l'echelle), stable quand l'historique est court."""
    x = np.asarray(x, float); n, p = x.shape; x = x - x.mean(0); s = x.T @ x / n
    mu = np.trace(s) / p; d2 = np.sum((s - mu * np.eye(p)) ** 2) / p
    b2 = min(d2, (np.sum((x ** 2).T @ (x ** 2)) / n - np.sum(s ** 2)) / n / p)
    a = b2 / d2 if d2 > 0 else 0.
    return (1 - a) * s + a * mu * np.eye(p), float(a)


def contributions(w, cov):
    v = float(w @ cov @ w)
    return (w * (cov @ w) / v) if v > 0 else np.full(len(w), np.nan)


def _solve(f, jac, n, cap, cons=()):
    c = [{"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones(n)}, *cons]
    r = minimize(f, np.full(n, 1 / n), jac=jac, method="SLSQP", bounds=[(0, cap)] * n, constraints=c, options=dict(maxiter=600, ftol=1e-14))
    if not r.success: raise ValueError("Optimisation non convergente : " + r.message)
    w = np.clip(r.x, 0, cap); return w / w.sum()


def min_variance(cov, cap=1.):
    c = cov / np.trace(cov); return _solve(lambda w: w @ c @ w, lambda w: 2 * c @ w, len(c), cap)


def max_sharpe(mu, cov, rf=0., cap=1.):
    e = mu - rf
    if e.max() <= 0: raise ValueError("Aucun actif au rendement superieur au taux sans risque")
    # Le ratio de Sharpe est quasi concave : plusieurs departs puis meilleur resultat.
    n = len(mu); best = None
    f = lambda w: -(w @ e) / math.sqrt(w @ cov @ w)
    for w0 in [np.full(n, 1 / n)] + [np.eye(n)[i] * .7 + .3 / n for i in range(n)]:
        if cap * n < 1 - 1e-12: break
        w0 = np.minimum(w0, cap); w0 = w0 / w0.sum()
        r = minimize(f, w0, method="SLSQP", bounds=[(0, cap)] * n, constraints={"type": "eq", "fun": lambda w: w.sum() - 1}, options=dict(maxiter=600, ftol=1e-13))
        if r.success and (best is None or r.fun < best.fun): best = r
    if best is None: raise ValueError("Optimisation non convergente")
    w = np.clip(best.x, 0, cap); return w / w.sum()


def risk_parity(cov):
    """Contributions egales : minimum convexe de x'Cx/2 - somme(log x)/n (Spinu)."""
    n = len(cov); c = cov / np.mean(np.diag(cov)); x = 1 / np.sqrt(np.diag(c))
    for _ in range(5000):
        old = x.copy()
        for i in range(n):
            b = c[i] @ x - c[i, i] * x[i]; x[i] = (-b + math.sqrt(b * b + 4 * c[i, i] / n)) / (2 * c[i, i])
        if np.max(np.abs(x / old - 1)) < 1e-13: break
    return x / x.sum()


def analyse(returns, names, periods, rf=0., cap=1.):
    x = np.asarray(returns, float)
    if x.ndim != 2 or x.shape[1] != len(names) or len(names) < 2: raise ValueError("Deux actifs alignes au minimum")
    if len(x) < max(30, 3 * len(names)): raise ValueError("Historique commun insuffisant")
    if cap * len(names) < 1: raise ValueError("Plafond par actif incompatible avec un investissement complet")
    if np.any(x.std(0) == 0): raise ValueError("Actif a variance nulle")
    cov, alpha = shrink(x); cov = cov * periods; mu = x.mean(0) * periods; n = len(names); out = {}
    def pack(w):
        v = math.sqrt(w @ cov @ w)
        return dict(weights=w.tolist(), ret=float(w @ mu), vol=v, sharpe=float((w @ mu - rf) / v), contributions=contributions(w, cov).tolist(),
                    effective_assets=float(1 / np.sum(w ** 2)), diversification=float(w @ np.sqrt(np.diag(cov)) / v))
    out["equal"] = pack(np.full(n, 1 / n)); out["min_variance"] = pack(min_variance(cov, cap)); out["risk_parity"] = pack(risk_parity(cov))
    try: out["max_sharpe"] = pack(max_sharpe(mu, cov, rf, cap))
    except ValueError as e: out["max_sharpe"] = dict(error=str(e))
    lo = out["min_variance"]["ret"]; order = np.sort(mu)[::-1]; hi = 0.; left = 1.
    for m in order: a = min(cap, left); hi += a * m; left -= a
    frontier = []
    s = np.trace(cov)
    for t in np.linspace(lo, hi, 16):
        try: w = _solve(lambda w: w @ cov @ w / s, lambda w: 2 * cov @ w / s, n, cap, [{"type": "ineq", "fun": lambda w, t=t: (w @ mu - t), "jac": lambda w: mu}])
        except ValueError: continue
        frontier.append([math.sqrt(w @ cov @ w), float(w @ mu)])
    market = x.mean(1); capm = {}
    for i, k in enumerate(names):
        f = ols(x[:, i], market); capm[k] = dict(beta=f["coef"][1], alpha=f["coef"][0] * periods, r2=f["r2"])
    return dict(names=list(names), n=len(x), shrinkage=alpha, assets=[dict(name=k, ret=float(mu[i]), vol=float(math.sqrt(cov[i, i]))) for i, k in enumerate(names)],
                portfolios=out, frontier=frontier, capm=capm, benchmark="moyenne equiponderee des actifs choisis",
                correlation=np.corrcoef(x.T).tolist())
