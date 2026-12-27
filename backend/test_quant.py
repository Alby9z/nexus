"""Chaque calcul est compare a une valeur analytique ou a une bibliotheque independante (ignoree si absente)."""
import math, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try:
    import numpy as np, scipy
    from quant import stats as S, finance as F, risk as R, portfolio as P
except ImportError:
    raise unittest.SkipTest("numpy/scipy absents : lancer avec .research-venv")

def lib(name):
    try: return __import__(name, fromlist=["x"])
    except ImportError: raise unittest.SkipTest(name + " absent")

rng = np.random.default_rng(42)
def garch_series(n=3000, w=2e-6, a=.08, b=.9):
    h = w / (1 - a - b); out = []
    for z in rng.standard_normal(n):
        x = math.sqrt(h) * z; out.append(x); h = w + a * x * x + b * h
    return np.array(out)
G = garch_series()

class Stats(unittest.TestCase):
    def test_describe(self):
        d = S.describe([.1, -.1, .2, -.05, .03, .01, -.02, .04])
        self.assertAlmostEqual(d["mean"], .02625); self.assertAlmostEqual(d["median"], .02)
        self.assertAlmostEqual((1 + d["geometric_mean"]) ** 8, 1.1 * .9 * 1.2 * .95 * 1.03 * 1.01 * .98 * 1.04, 12)
        with self.assertRaises(ValueError): S.describe([.01] * 20)
        with self.assertRaises(ValueError): S.describe([float("nan")] * 20)
    def test_adf_vs_statsmodels(self):
        T = lib("statsmodels.tsa.stattools")
        for x in (np.cumsum(rng.standard_normal(500)), G[:600]):
            ref = T.adfuller(x, autolag="AIC"); me = S.adf(x)
            self.assertAlmostEqual(me["statistic"], ref[0], 6); self.assertEqual(me["lag"], ref[2])
            self.assertAlmostEqual(me["critical"]["5%"], ref[4]["5%"], 3)
    def test_cointegration_vs_statsmodels(self):
        T = lib("statsmodels.tsa.stattools"); x = np.cumsum(rng.standard_normal(400)); y = 2 * x + rng.standard_normal(400)
        me = S.cointegration(y, x); ref = T.coint(y, x, autolag="aic")
        self.assertAlmostEqual(me["statistic"], ref[0], 5); self.assertAlmostEqual(me["critical"]["5%"], ref[2][1], 2)
        self.assertTrue(me["cointegrated_5pct"]); self.assertAlmostEqual(me["hedge_ratio"], 2, 1)
    def test_ljung_ols_vs_statsmodels(self):
        D = lib("statsmodels.stats.diagnostic"); A = lib("statsmodels.api"); x = rng.standard_normal((200, 2)); y = 1 + x @ [2, -1] + rng.standard_normal(200)
        self.assertAlmostEqual(S.ljung_box(y, 10)["statistic"], float(D.acorr_ljungbox(y, [10])["lb_stat"].iloc[0]), 8)
        ref = A.OLS(y, A.add_constant(x)).fit(); me = S.ols(y, x)
        for a, b in ((me["coef"], ref.params), (me["stderr"], ref.bse), (me["p"], ref.pvalues)): np.testing.assert_allclose(a, b, rtol=1e-7, atol=1e-12)
        self.assertAlmostEqual(me["adj_r2"], ref.rsquared_adj, 10)
    def test_bootstrap_covers(self):
        b = S.block_bootstrap(rng.standard_normal(500) + 1, np.mean); self.assertTrue(b["low"] < 1.05 and b["high"] > .95); self.assertAlmostEqual(b["stderr"], 1 / math.sqrt(500), 1)

class Finance(unittest.TestCase):
    def test_time_value(self):
        self.assertAlmostEqual(F.future_value(1000, .05, 10), 1628.894626777442)
        self.assertAlmostEqual(F.present_value(F.future_value(1000, .06, 5, m=12), .06, 5, m=12), 1000)
        self.assertAlmostEqual(F.future_value(0, 0, 3, 100), 300); self.assertAlmostEqual(F.irr([-100, 60, 60]), .13066238629180749, 9)
        with self.assertRaises(ValueError): F.irr([100, 50])
        with self.assertRaises(ValueError): F.irr([-1, 5, -6])
    def test_hull_option(self):
        c = F.black_scholes(42, 40, .5, .1, .2); p = F.black_scholes(42, 40, .5, .1, .2, kind="put")
        self.assertAlmostEqual(c["price"], 4.759422, 5); self.assertAlmostEqual(p["price"], .808599, 5)
        self.assertAlmostEqual(c["price"] - p["price"], 42 - 40 * math.exp(-.05), 10)
    def test_greeks_by_finite_difference(self):
        a = dict(s=100., k=95., t=.7, r=.03, vol=.25, q=.01); f = lambda kind, **k: F.black_scholes(**{**a, **k}, kind=kind)["price"]; h = 1e-4
        for kind in ("call", "put"):
            g = F.black_scholes(**a, kind=kind)
            self.assertAlmostEqual(g["delta"], (f(kind, s=100 + h) - f(kind, s=100 - h)) / (2 * h), 6)
            self.assertAlmostEqual(g["gamma"], (f(kind, s=100.01) - 2 * f(kind) + f(kind, s=99.99)) / 1e-4, 5)
            self.assertAlmostEqual(g["vega"], (f(kind, vol=.25 + h) - f(kind, vol=.25 - h)) / (2 * h), 4)
            self.assertAlmostEqual(g["theta"], -(f(kind, t=.7 + h) - f(kind, t=.7 - h)) / (2 * h), 5)
            self.assertAlmostEqual(g["rho"], (f(kind, r=.03 + h) - f(kind, r=.03 - h)) / (2 * h), 4)
            self.assertAlmostEqual(F.implied_volatility(g["price"], 100., 95., .7, .03, .01, kind), .25, 8)
        with self.assertRaises(ValueError): F.implied_volatility(200, 100, 95, .7, .03)
    def test_quantlib(self):
        Q = lib("QuantLib"); v = Q.blackFormula(Q.Option.Call, 95., 100 * math.exp(.02 * .7), .25 * math.sqrt(.7), math.exp(-.03 * .7))
        self.assertAlmostEqual(v, F.black_scholes(100, 95, .7, .03, .25, .01)["price"], 9)
    def test_bond(self):
        self.assertAlmostEqual(F.bond_price(100, .05, .05, 10), 100); b = F.bond(1000, .06, .08, 5); h = 1e-5
        up, dn = (F.bond_price(1000, .06, .08 + s, 5) for s in (h, -h))
        self.assertAlmostEqual(b["modified"], (dn - up) / (2 * h * b["price"]), 6); self.assertAlmostEqual(b["convexity"], (up + dn - 2 * b["price"]) / (h * h * b["price"]), 2)
        self.assertAlmostEqual(F.bond_yield(b["price"], 1000, .06, 5), .08, 10)

class Risk(unittest.TestCase):
    def test_garch_vs_arch(self):
        A = lib("arch"); m = A.arch_model(G * 100, mean="Constant", vol="GARCH", p=1, q=1).fit(disp="off"); me = R.garch(G)
        self.assertAlmostEqual(me["alpha"], m.params["alpha[1]"], 2); self.assertAlmostEqual(me["beta"], m.params["beta[1]"], 2)
        self.assertLess(abs(me["loglik"] - (m.loglikelihood + len(G) * math.log(100))), .5)
        f = math.sqrt(m.forecast(horizon=1).variance.iloc[-1, 0]) / 100; self.assertLess(abs(me["forecast"][0] / f - 1), .01)
    def test_var(self):
        x = rng.standard_normal(200000) * .01; v = R.var_es(x, .95)
        for k, t in (("historical", .016449), ("parametric", .016449), ("cornish_fisher", .016449), ("expected_shortfall", .020627), ("parametric_es", .020627)): self.assertAlmostEqual(v[k], t, 3)
    def test_drawdown_and_ratios(self):
        d = R.drawdown([.1, -.5, .2, .1]); self.assertAlmostEqual(d["maximum"], .5); self.assertEqual((d["start"], d["trough"]), (1, 2))
        p = R.performance([.02, -.01] * 10, 252); self.assertAlmostEqual(p["profit_factor"], 2); self.assertAlmostEqual(p["omega"], 2)
        self.assertAlmostEqual(p["total"], (1.02 * .99) ** 10 - 1)
    def test_kelly_ruin(self):
        t = R.trade_math(.5, 2, 1); self.assertAlmostEqual(t["kelly"], .25); self.assertAlmostEqual(t["breakeven_rate"], 1 / 3); self.assertAlmostEqual(t["expectancy_r"], .5)
        self.assertGreater(R.trade_math(.4, 1, 1, .02)["risk_of_ruin"], .99); self.assertLess(R.trade_math(.6, 2, 1, .005)["risk_of_ruin"], .01)
    def test_monte_carlo(self):
        m = R.monte_carlo(G, 50); self.assertEqual(len(m["bands"]["p50"]), 51)
        self.assertTrue(all(a <= b for a, b in zip(m["bands"]["p5"], m["bands"]["p95"]))); self.assertEqual(m, R.monte_carlo(G, 50))
        self.assertAlmostEqual(np.ptp(m["bands"]["p95"][-1:] + m["bands"]["p5"][-1:]) / (2 * 1.645 * G.std() * math.sqrt(50)), 1, 0)

class Portfolio(unittest.TestCase):
    c = np.array([[.04, .006, .0], [.006, .01, .002], [.0, .002, .0225]]); mu = np.array([.1, .05, .07])
    def test_min_variance_closed_form(self):
        i = np.linalg.inv(self.c) @ np.ones(3); np.testing.assert_allclose(P.min_variance(self.c), i / i.sum(), atol=1e-5)
    def test_max_sharpe_closed_form(self):
        t = np.linalg.inv(self.c) @ (self.mu - .02); np.testing.assert_allclose(P.max_sharpe(self.mu, self.c, .02), t / t.sum(), atol=1e-4)
    def test_parity(self): np.testing.assert_allclose(P.contributions(P.risk_parity(self.c), self.c), np.full(3, 1 / 3), atol=1e-9)
    def test_shrink_vs_sklearn(self):
        L = lib("sklearn.covariance"); x = rng.multivariate_normal([0] * 3, self.c, 80); c, a = P.shrink(x); r, b = L.ledoit_wolf(x)
        np.testing.assert_allclose(c, r, rtol=1e-9); self.assertAlmostEqual(a, b, 9)
    def test_analyse(self):
        a = P.analyse(rng.multivariate_normal(self.mu / 252, self.c / 252, 500), ["A", "B", "C"], 252, cap=.6); self.assertGreater(len(a["frontier"]), 8)
        for k in ("equal", "min_variance", "risk_parity"): self.assertAlmostEqual(sum(a["portfolios"][k]["weights"]), 1); self.assertAlmostEqual(sum(a["portfolios"][k]["contributions"]), 1)
        self.assertLessEqual(a["portfolios"]["min_variance"]["vol"], a["portfolios"]["equal"]["vol"])

if __name__ == "__main__": unittest.main()
