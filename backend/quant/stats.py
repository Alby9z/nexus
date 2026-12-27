"""Statistiques, series temporelles et econometrie. Aucune donnee inventee : ValueError si l'echantillon ne suffit pas."""
import math
import numpy as np
from scipy import stats as st


def clean(x, minimum=2):
    a = np.asarray(x, dtype=float)
    if a.ndim != 1 or len(a) < minimum:
        raise ValueError(f"Au moins {minimum} observations necessaires")
    if not np.all(np.isfinite(a)):
        raise ValueError("Valeur non finie dans la serie")
    return a


def simple_returns(p):
    p = clean(p)
    if np.any(p <= 0):
        raise ValueError("Prix strictement positifs requis")
    return p[1:] / p[:-1] - 1


def log_returns(p):
    p = clean(p)
    if np.any(p <= 0):
        raise ValueError("Prix strictement positifs requis")
    return np.diff(np.log(p))


def describe(r, confidence=.95):
    """r : rendements simples. Moyenne geometrique = croissance composee par periode."""
    r = clean(r, 8)
    n = len(r); mean = r.mean(); sd = r.std(ddof=1)
    if np.ptp(r) == 0:
        raise ValueError("Variance nulle")
    half = st.t.ppf((1 + confidence) / 2, n - 1) * sd / math.sqrt(n)
    skew = float(st.skew(r, bias=False)); kurt = float(st.kurtosis(r, bias=False))
    # Jarque-Bera : estimateurs biaises, convention de reference.
    s0, k0 = st.skew(r), st.kurtosis(r)
    jb = n / 6 * (s0 ** 2 + k0 ** 2 / 4)
    return dict(n=n, mean=float(mean), geometric_mean=float(np.expm1(np.log1p(r).mean())) if np.all(r > -1) else None,
                median=float(np.median(r)), variance=float(sd ** 2), stdev=float(sd), skew=skew, excess_kurtosis=kurt,
                minimum=float(r.min()), maximum=float(r.max()), ci=[float(mean - half), float(mean + half)], confidence=confidence,
                z_last=float((r[-1] - mean) / sd), t_stat=float(mean / (sd / math.sqrt(n))),
                p_mean_zero=float(2 * st.t.sf(abs(mean / (sd / math.sqrt(n))), n - 1)),
                jarque_bera=float(jb), p_normal=float(st.chi2.sf(jb, 2)))


def autocorrelation(x, lags=20):
    x = clean(x, 10); lags = min(lags, len(x) // 2 - 1)
    d = x - x.mean(); den = d @ d
    if den == 0:
        raise ValueError("Variance nulle")
    return [float(d[k:] @ d[:-k] / den) for k in range(1, lags + 1)]


def ljung_box(x, lags=10):
    x = clean(x, 20); a = np.array(autocorrelation(x, lags)); n = len(x)
    q = n * (n + 2) * np.sum(a ** 2 / (n - np.arange(1, len(a) + 1)))
    return dict(statistic=float(q), p_value=float(st.chi2.sf(q, len(a))), lags=len(a))


def correlation(a, b, method="pearson"):
    a, b = clean(a, 5), clean(b, 5)
    if len(a) != len(b):
        raise ValueError("Series non alignees")
    if a.std() == 0 or b.std() == 0:
        raise ValueError("Variance nulle")
    f = {"pearson": st.pearsonr, "spearman": st.spearmanr, "kendall": st.kendalltau}.get(method)
    if f is None:
        raise ValueError("Methode inconnue")
    v = f(a, b)
    return dict(r=float(v[0]), p_value=float(v[1]), n=len(a), method=method)


def rolling_correlation(a, b, window=50):
    a, b = clean(a, window), clean(b, window)
    if len(a) != len(b):
        raise ValueError("Series non alignees")
    out = []
    for i in range(window, len(a) + 1):
        u, v = a[i - window:i], b[i - window:i]
        out.append(float(np.corrcoef(u, v)[0, 1]) if u.std() > 0 and v.std() > 0 else None)
    return out


def ols(y, x, names=None):
    """Regression lineaire multiple avec constante, erreurs types classiques."""
    y = clean(y, 5); x = np.asarray(x, float)
    x = x.reshape(-1, 1) if x.ndim == 1 else x
    if len(x) != len(y) or not np.all(np.isfinite(x)):
        raise ValueError("Regresseurs non alignes")
    m = np.column_stack([np.ones(len(y)), x]); n, k = m.shape
    if n <= k or np.linalg.matrix_rank(m) < k:
        raise ValueError("Regresseurs colineaires ou echantillon insuffisant")
    beta, *_ = np.linalg.lstsq(m, y, rcond=None)
    e = y - m @ beta; s2 = e @ e / (n - k)
    se = np.sqrt(np.diag(s2 * np.linalg.inv(m.T @ m)))
    with np.errstate(divide="ignore"):
        t = beta / se
    tss = np.sum((y - y.mean()) ** 2)
    r2 = 1 - e @ e / tss if tss > 0 else float("nan")
    return dict(names=["const"] + list(names or [f"x{i + 1}" for i in range(k - 1)]), coef=beta.tolist(), stderr=se.tolist(),
                t=t.tolist(), p=(2 * st.t.sf(np.abs(t), n - k)).tolist(), r2=float(r2),
                adj_r2=float(1 - (1 - r2) * (n - 1) / (n - k)), n=n, residuals=e)


def _adf_fit(x, lag, start):
    d = np.diff(x); y = d[start:]
    cols = [x[start:-1]] + [d[start - j:len(d) - j] for j in range(1, lag + 1)]
    m = np.column_stack(cols + [np.ones(len(y))])
    beta, *_ = np.linalg.lstsq(m, y, rcond=None)
    e = y - m @ beta; n, k = m.shape
    se = math.sqrt((e @ e / (n - k)) * np.linalg.inv(m.T @ m)[0, 0])
    llf = -n / 2 * (math.log(2 * math.pi) + math.log(e @ e / n) + 1)
    return beta[0] / se, -2 * llf + 2 * k, n


# Surfaces de reponse MacKinnon (2010), regression avec constante, N=1 et N=2 variables.
_MACKINNON = {1: {"1%": (-3.43035, -6.5393, -16.786, -79.433), "5%": (-2.86154, -2.8903, -4.234, -40.040), "10%": (-2.56677, -1.5384, -2.809, 0.)},
              2: {"1%": (-3.89644, -10.9519, -22.527, 0.), "5%": (-3.33613, -6.1101, -6.823, 0.), "10%": (-3.04445, -4.2412, -2.720, 0.)}}


def critical_values(n, variables=1):
    return {k: float(b[0] + b[1] / n + b[2] / n ** 2 + b[3] / n ** 3) for k, b in _MACKINNON[variables].items()}


def adf(x, maxlag=None):
    """Dickey-Fuller augmente, constante, retard choisi par AIC."""
    x = clean(x, 30)
    if x.std() == 0:
        raise ValueError("Serie constante")
    n = len(x)
    top = min(int(math.ceil(12 * (n / 100) ** .25)), n // 2 - 3) if maxlag is None else maxlag
    best = min(range(top + 1), key=lambda k: _adf_fit(x, k, top)[1])
    stat, _, obs = _adf_fit(x, best, best)
    cv = critical_values(obs)
    return dict(statistic=float(stat), lag=best, n=obs, critical=cv, stationary_5pct=bool(stat < cv["5%"]))


def cointegration(y, x):
    """Engle-Granger en deux etapes sur niveaux (log-prix conseilles)."""
    y, x = clean(y, 50), clean(x, 50)
    fit = ols(y, x); e = fit["residuals"]
    n = len(e); top = min(int(math.ceil(12 * (n / 100) ** .25)), n // 2 - 3)

    def run(lag, start):
        d = np.diff(e); yy = d[start:]
        m = np.column_stack([e[start:-1]] + [d[start - j:len(d) - j] for j in range(1, lag + 1)])
        b, *_ = np.linalg.lstsq(m, yy, rcond=None); u = yy - m @ b; nn, k = m.shape
        s = math.sqrt((u @ u / (nn - k)) * np.linalg.inv(m.T @ m)[0, 0])
        return b[0] / s, nn * math.log(u @ u / nn) + 2 * k
    lag = min(range(top + 1), key=lambda k: run(k, top)[1])
    stat = run(lag, lag)[0]; cv = critical_values(n - 1, 2)
    z = (e[-1] - e.mean()) / e.std(ddof=1)
    return dict(statistic=float(stat), lag=lag, critical=cv, cointegrated_5pct=bool(stat < cv["5%"]),
                hedge_ratio=float(fit["coef"][1]), spread_z=float(z), n=n)


def block_bootstrap(x, func, block=None, draws=1000, confidence=.95, seed=7):
    """Bootstrap circulaire par blocs : preserve la dependance serielle courte."""
    x = clean(x, 20); n = len(x)
    block = max(1, round(n ** (1 / 3))) if block is None else int(block)
    rng = np.random.default_rng(seed); k = math.ceil(n / block); ext = np.r_[x, x[:block]]
    out = np.empty(draws)
    for i in range(draws):
        s = rng.integers(0, n, k)
        out[i] = func(ext[(s[:, None] + np.arange(block)).ravel()][:n])
    lo, hi = np.quantile(out, [(1 - confidence) / 2, (1 + confidence) / 2])
    return dict(estimate=float(func(x)), low=float(lo), high=float(hi), stderr=float(out.std(ddof=1)), block=block, draws=draws)
