"""Le noyau ne doit rien « prouver » sur du bruit, doit trouver un vrai signal, et ne jamais voir le futur."""
import json,sqlite3,sys,tempfile,unittest
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import data_sources as D
try:
    import numpy as np,pandas as pd,learner_core as L
except ImportError: L=None
def market(path,signal,n=16000,seed=1,k=6):
    rng=np.random.default_rng(seed); t=1720000000//900*900+np.arange(n)*900
    with closing(sqlite3.connect(path)) as c,c:
        c.execute("CREATE TABLE candles(symbol TEXT,timeframe TEXT,time INTEGER,open REAL,high REAL,low REAL,close REAL,tick_volume INTEGER,PRIMARY KEY(symbol,timeframe,time))"); out={}
        for s in ("EURUSD","GBPUSD","USDJPY","XAUUSD","BTCUSD","GER40.cash")[:k]:
            e=rng.standard_normal(n)*.001; r=np.zeros(n); m=0.
            for i in range(n): r[i]=e[i]+signal*m; m=.98*m+.02*r[i]/.001*.001
            p=100*np.exp(np.cumsum(r)); o=np.r_[p[0],p[:-1]]; h=np.maximum(o,p)*1.0003; l=np.minimum(o,p)*.9997
            c.executemany("INSERT INTO candles VALUES(?,'M15',?,?,?,?,?,?)",[(s,int(a),float(b),float(x),float(y),float(z),100) for a,b,x,y,z in zip(t,o,h,l,p)]); out[s]=int(t[-1])
    return out
@unittest.skipIf(L is None,"numpy/xgboost absents : lancer avec .research-venv")
class Core(unittest.TestCase):
    def run_train(self,signal,seed=1):
        d=Path(self.enterContext(tempfile.TemporaryDirectory())); s=market(d/"m.db",signal,seed=seed); q=dict(db=str(d/"m.db"),sources=str(d/"none"),out=str(d/"o"),symbols=s); L.train(q); return q,json.loads((d/"o"/(d/"o"/"actuel.txt").read_text()/"meta.json").read_text())
    def test_noise_is_not_proven(self):
        for seed in (1,2,3):
            _,m=self.run_train(0.,seed); self.assertFalse(m["proven"]); self.assertLess(abs(m["validation"]["gain"]),.01)
    def test_real_signal_is_learned_and_predicts(self):
        q,m=self.run_train(.9); v=m["validation"]; self.assertTrue(m["proven"]); self.assertGreater(v["hit_mix"],v["hit_base"]+.03); self.assertLess(m["weights"]["temoin"],.2)
        p=L.predict(q); self.assertEqual(len(p["predictions"]),6); self.assertTrue(all(0<x["p"]<1 for x in p["predictions"])); self.assertEqual(p["id"],m["id"])
    def test_features_causal(self):
        with tempfile.TemporaryDirectory() as d:
            s=market(Path(d)/"m.db",0,n=2000,k=1); a=L.dataset(Path(d)/"m.db",s,None,thin=1); cut={"EURUSD":s["EURUSD"]-200*900}; b=L.dataset(Path(d)/"m.db",cut,None,thin=1); c=[x for x in a if x.startswith("p_")]; pd.testing.assert_frame_equal(a[c].iloc[:len(b)],b[c])
    def test_purge(self):
        with tempfile.TemporaryDirectory() as d:
            x=L.dataset(Path(d)/"m.db",market(Path(d)/"m.db",0,n=2000,k=2),None); t=int(x.time.median()); m=L.train_mask(x,t); self.assertTrue((x[m].end<t).all()); self.assertLessEqual(x[m].time.max(),t-16*900)
    def test_rollover_is_ignored(self):
        """Un creux de Bid a minuit, impossible a trader, ne doit rien prouver."""
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); s=market(d/"m.db",0.,seed=4)
            with closing(sqlite3.connect(d/"m.db")) as c,c:
                c.execute("UPDATE candles SET close=close*.997,low=low*.997 WHERE (time%86400)/3600 IN (22,23,0)")
            q=dict(db=str(d/"m.db"),sources="none",out=str(d/"o"),symbols=s); L.train(q); m=json.loads((d/"o"/(d/"o"/"actuel.txt").read_text()/"meta.json").read_text()); self.assertFalse(m["proven"])
            u=L.usable(L.dataset(d/"m.db",s,None)); self.assertFalse(((u.time+900)%86400//3600).isin([22,23,0,1]).any()); self.assertFalse(((u.end+900)%86400//3600).isin([22,23,0,1]).any())
    def test_macro_never_early(self):
        old=D.DB
        with tempfile.TemporaryDirectory() as d:
            try:
                D.DB=Path(d)/"s.db"; days=pd.date_range("2023-01-02","2024-05-01",freq="D").strftime("%Y-%m-%d"); D.store("FRED",[("VIXCLS",x,18. if x<"2024-03-10" else 36.) for x in days]); D.store("CFTC",[("COT_EUR",x,.1*np.sin(i)) for i,x in enumerate(days[::7])])
                m=L.macro_frame(D.DB); self.assertAlmostEqual(m.vix["2024-03-12"],0); self.assertAlmostEqual(m.vix["2024-03-13"],np.log(2))
                s=market(Path(d)/"m.db",0); q=dict(db=str(Path(d)/"m.db"),sources=str(D.DB),out=str(Path(d)/"o"),symbols=s); L.train(q); r=json.loads((Path(d)/"o"/(Path(d)/"o"/"actuel.txt").read_text()/"meta.json").read_text()); self.assertIn("m_vix",r["experts"]["arbres_complet"]["columns"]); self.assertNotIn("m_vix",r["experts"]["arbres_prix"]["columns"]); self.assertEqual(len(L.predict(q)["predictions"]),6)
            finally: D.DB=old
    def test_hedge_moves_to_best_with_delay(self):
        l=np.tile([.7,.6],(200,1)); p,w=L.hedge(l,np.arange(200)*86400); self.assertGreater(w[1],.9); np.testing.assert_allclose(p[:4],.5); self.assertTrue(np.allclose(p.sum(1),1))
        l[100:]=[.6,.7]; _,w=L.hedge(l,np.arange(200)*86400); self.assertGreater(w[0],.7)
class Sources(unittest.TestCase):
    def test_parsers(self):
        self.assertEqual(D.parse_fred("observation_date,VIXCLS\n2026-12-22,18.5\n2026-12-23,.\n","VIXCLS"),[("VIXCLS","2026-12-22",18.5)])
        with self.assertRaises(ValueError): D.parse_fred("<html>","VIXCLS")
        self.assertEqual(D.parse_ecb("KEY,TIME_PERIOD,OBS_VALUE\r\nA,2026-12-23,3.2953301081\r\n","EU10Y"),[("EU10Y","2026-12-23",3.2953301081)])
        self.assertEqual(D.parse_cot('[{"report_date_as_yyyy_mm_dd":"2026-12-21T00:00:00.000","cftc_contract_market_code":"099741","open_interest_all":"100","noncomm_positions_long_all":"20","noncomm_positions_short_all":"30"},{"cftc_contract_market_code":"x"}]'),[("COT_EUR","2026-12-21",-.1)])
        self.assertEqual(D.parse_fng('{"data":[{"value":"16","timestamp":"1798329600"}]}'),[("FNG","2026-12-27",16.)])
    def test_store_lag_and_no_rewrite(self):
        old=D.DB
        with tempfile.TemporaryDirectory() as d:
            try:
                D.DB=Path(d)/"s.db"; D.store("CFTC",[("COT_EUR","2026-12-22",.1)]); D.store("CFTC",[("COT_EUR","2026-12-22",.9)])
                with closing(sqlite3.connect(D.DB)) as c: self.assertEqual(c.execute("SELECT available,value FROM series").fetchall(),[("2026-12-28",.1)])
                self.assertEqual(D.snapshot()["sources"][2]["series"][0]["value"],.1)
            finally: D.DB=old
if __name__=="__main__": unittest.main()
