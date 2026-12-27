"""Volatilite, risque et simulation. Les pertes (VaR, ES, drawdown) sont exprimees en valeurs positives."""
import math
import numpy as np
from scipy import stats as st
from scipy.optimize import minimize
from scipy.signal import lfilter
from .stats import clean


def ewma(r, lam=.94):
    r = clean(r, 10); v = np.empty(len(r) + 1); v[0] = np.mean(r[:min(20, len(r))] ** 2)
    for i, x in enumerate(r): v[i + 1] = lam * v[i] + (1 - lam) * x * x
    return np.sqrt(v)  # v[-1] = prevision pour la prochaine bougie


def parkinson(h, l):
    x = np.log(np.asarray(h, float) / np.asarray(l, float)); return float(math.sqrt(np.mean(x ** 2) / (4 * math.log(2))))


def garman_klass(o, h, l, c):
    o, h, l, c = (np.asarray(v, float) for v in (o, h, l, c))
    v = np.mean(.5 * np.log(h / l) ** 2 - (2 * math.log(2) - 1) * np.log(c / o) ** 2)
    return float(math.sqrt(max(v, 0)))


def garch(r, horizon=20):
    """GARCH(1,1) gaussien a moyenne constante, maximum de vraisemblance."""
    r = clean(r, 200); scale = 1 / r.std(); x = r * scale; n = len(x)
    w0 = .94 ** np.arange(min(75, n))
    def path(p):
        mu, w, a, b = p; e2 = (x - mu) ** 2
        back = np.sum(w0 / w0.sum() * e2[:len(w0)])
        # h_t = w + a e2_{t-1} + b h_{t-1}, avec e2_0 = h_0 = back
        u = w + a * np.r_[back, e2[:-1]]
        return e2, lfilter([1.], [1., -b], u, zi=[b * back])[0]
    def nll(p):
        e2, h = path(p)
        return 1e10 if np.any(h <= 0) or not np.all(np.isfinite(h)) else .5 * float(np.sum(math.log(2 * math.pi) + np.log(h) + e2 / h))
    best = None
    for a, b in ((.05, .9), (.1, .8), (.2, .6), (.03, .96)):
        f = minimize(nll, [x.mean(), 1 - a - b, a, b], method="SLSQP", bounds=[(-1, 1), (1e-8, 10), (0, .9999), (0, .9999)],
                     constraints={"type": "ineq", "fun": lambda p: .9999 - p[2] - p[3]}, options=dict(maxiter=400, ftol=1e-10))
        if np.isfinite(f.fun) and (best is None or f.fun < best.fun): best = f
    if best is None or best.fun >= 1e10: raise ValueError("GARCH non convergent")
    mu, w, a, b = best.x; e2, h = path(best.x)
    nxt = w + a * e2[-1] + b * h[-1]; pers = a + b; lr = w / (1 - pers) if pers < .9998 else None
    fc = [nxt]
    for _ in range(horizon - 1): fc.append(w + pers * fc[-1])
    return dict(mu=float(mu / scale), omega=float(w / scale ** 2), alpha=float(a), beta=float(b), persistence=float(pers),
                loglik=float(-best.fun + n * math.log(scale)), long_run_vol=None if lr is None else float(math.sqrt(lr) / scale),
                half_life=float(math.log(.5) / math.log(pers)) if 0 < pers < 1 else None,
                forecast=[float(math.sqrt(v) / scale) for v in fc], conditional=np.sqrt(h) / scale, converged=bool(best.success))


def var_es(r, level=.95):
    """r : rendements simples. Historique, parametrique normal et Cornish-Fisher."""
    r = clean(r, 30)
    if not .5 < level < 1: raise ValueError("Niveau de confiance invalide")
    q = 1 - level; mu, sd = r.mean(), r.std(ddof=1); z = st.norm.ppf(q); hq = np.quantile(r, q)
    s, k = st.skew(r), st.kurtosis(r)
    cf = z + (z * z - 1) * s / 6 + (z ** 3 - 3 * z) * k / 24 - (2 * z ** 3 - 5 * z) * s * s / 36
    return dict(level=level, n=len(r), tail_observations=int(np.sum(r <= hq)), historical=float(max(0, -hq)),
                expected_shortfall=float(max(0, -r[r <= hq].mean())), parametric=float(max(0, -(mu + z * sd))),
                parametric_es=float(max(0, -(mu - sd * st.norm.pdf(z) / q))), cornish_fisher=float(max(0, -(mu + cf * sd))))


def drawdown(r):
    eq = np.r_[1., np.cumprod(1 + np.asarray(r, float))]; peak = np.maximum.accumulate(eq); dd = 1 - eq / peak
    t = int(dd.argmax()); s = int(eq[:t + 1].argmax())
    longest = run = 0
    for v in dd > 0:
        run = run + 1 if v else 0; longest = max(longest, run)
    return dict(maximum=float(dd[t]), absolute=float(peak[t] - eq[t]), start=s, trough=t, longest=longest, current=float(dd[-1]), equity=eq, series=dd)


def performance(r, periods, risk_free=0.):
    """periods : nombre de periodes par an. risk_free : taux annuel."""
    r = clean(r, 10); rf = (1 + risk_free) ** (1 / periods) - 1; x = r - rf; sd = x.std(ddof=1)
    down = math.sqrt(np.mean(np.minimum(x, 0) ** 2)); dd = drawdown(r); eq = dd["equity"][-1]
    log_annual = math.log(eq) * periods / len(r) if eq > 0 else -math.inf
    annual = math.expm1(log_annual) if log_annual < 700 else None
    gain, loss = r[r > 0].sum(), -r[r < 0].sum()
    og, ol = np.maximum(x, 0).sum(), np.maximum(-x, 0).sum()
    m = dd["maximum"]
    return dict(total=float(eq - 1), annual=annual, volatility=float(r.std(ddof=1) * math.sqrt(periods)),
                sharpe=float(x.mean() / sd * math.sqrt(periods)) if sd > 0 else None,
                sharpe_stderr=float(math.sqrt((1 + .5 * (x.mean() / sd) ** 2) / len(x)) * math.sqrt(periods)) if sd > 0 else None,
                sortino=float(x.mean() / down * math.sqrt(periods)) if down > 0 else None,
                calmar=annual / m if m > 0 and annual is not None else None, omega=float(og / ol) if ol > 0 else None,
                profit_factor=float(gain / loss) if loss > 0 else None, recovery=float((eq - 1) / m) if m > 0 else None,
                max_drawdown=m)


def trade_math(win_rate, avg_win, avg_loss, risk_fraction=.01, ruin=.1, trades=500, sims=4000, seed=11):
    """avg_win / avg_loss en multiples du risque R. Ruine : perte de `ruin` du capital initial."""
    if not 0 <= win_rate <= 1 or min(avg_win, avg_loss) <= 0 or not 0 < risk_fraction < 1 or not 0 < ruin < 1: raise ValueError("Parametres invalides")
    b = avg_win / avg_loss; kelly = win_rate - (1 - win_rate) / b
    rng = np.random.default_rng(seed)
    step = np.where(rng.random((sims, trades)) < win_rate, avg_win, -avg_loss) * risk_fraction
    path = np.cumsum(np.log1p(np.maximum(step, -.999999)), axis=1)
    p = float(np.mean(path.min(axis=1) <= math.log(1 - ruin)))
    return dict(expectancy_r=win_rate * avg_win - (1 - win_rate) * avg_loss, breakeven_rate=1 / (1 + b), payoff=b,
                kelly=kelly, half_kelly=max(0., kelly / 2), quarter_kelly=max(0., kelly / 4), risk_of_ruin=p, risk_of_ruin_stderr=math.sqrt(p * (1 - p) / sims),
                trades=trades, sims=sims)


def monte_carlo(r, horizon=96, sims=3000, block=None, seed=5):
    """Bootstrap par blocs des rendements observes : scenarios conditionnels au passe, pas une prevision."""
    r = clean(r, 60); n = len(r); block = max(2, round(n ** (1 / 3))) if block is None else block
    rng = np.random.default_rng(seed); k = math.ceil(horizon / block); ext = np.log1p(np.r_[r, r[:block]])
    s = rng.integers(0, n, (sims, k)); x = ext[s[:, :, None] + np.arange(block)].reshape(sims, -1)[:, :horizon]
    p = np.cumsum(x, axis=1); q = np.expm1(np.quantile(p, [.05, .25, .5, .75, .95], axis=0)); end = np.expm1(p[:, -1])
    lo = np.quantile(end, .05); peak = np.maximum.accumulate(np.maximum(p, 0), axis=1); dd = -np.expm1((p - peak).min(axis=1))
    return dict(horizon=horizon, sims=sims, block=block, bands={k: [0.] + v.tolist() for k, v in zip(("p5", "p25", "p50", "p75", "p95"), q)},
                terminal_var95=float(max(0, -lo)), terminal_es95=float(max(0, -end[end <= lo].mean())), probability_loss=float(np.mean(end < 0)),
                median_drawdown=float(np.median(dd)), drawdown95=float(np.quantile(dd, .95)), samples=[[0.] + v for v in np.expm1(p[:24]).tolist()])
