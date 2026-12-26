import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import nexus_risk as r
import nexus_memory as m
class RiskTest(unittest.TestCase):
    def setUp(self):
        self.now=1000;self.day="2026-12-26"
        self.a=dict(ok=True,demo=True,account_ref="test-account",updated=1000,currency="USD",equity=10000.,balance=10000.,positions=[],additional_stop_loss=100.,unquantified_positions=0)
        self.q={"EURUSD":dict(ok=True,time=999)}
        self.l=dict(day=self.day,currency="USD",daily=9500.,total=9000.)
    def check(self): return r.check(self.a,self.q,self.l,self.now,self.day)
    def test_floors(self):
        v=self.check();self.assertEqual(v["status"],"above_confirmed_floors");self.assertEqual(v["daily_headroom"],400);self.assertEqual(v["execution"],"locked")
    def test_breach(self):
        self.a["equity"]=9600;self.assertEqual(self.check()["status"],"breach")
    def test_no_limits(self):
        self.l=None;self.assertEqual(self.check()["status"],"not_validated")
    def test_stale_data(self):
        self.q["EURUSD"]["time"]=500;self.assertEqual(self.check()["status"],"incomplete")
    def test_future_tick(self):
        self.q["EURUSD"]["time"]=8200;self.assertEqual(self.check()["status"],"incomplete")
    def test_unknown_stops(self):
        self.a["unquantified_positions"]=1;self.a["additional_stop_loss"]=None;self.assertEqual(self.check()["status"],"not_validated")
    def test_old_limits(self):
        self.l["day"]="2026-12-25";self.assertEqual(self.check()["status"],"not_validated")
    def test_live_locked(self):
        self.a["demo"]=False;self.assertEqual(self.check()["execution"],"locked");self.assertEqual(self.check()["status"],"incomplete")
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as t,patch.object(r,"DB",Path(t)/"risk.sqlite"),patch.object(r,"today",return_value=self.day):
            r.save_limits(self.a,9500,9000);self.assertEqual(r.load_limits(self.a)["daily"],9500);self.assertIsNone(r.load_limits(dict(self.a,account_ref="other")))
            with self.assertRaises(ValueError):r.save_limits(self.a,float("nan"),1)
class MemoryTest(unittest.TestCase):
    def test_mismatch(self):
        self.assertIsNone(m.cosine([1.,2.],[1.]));self.assertIsNone(m.cosine([1.],[float("nan")]))
    def test_cosine(self):
        self.assertAlmostEqual(m.cosine([1.,0.],[1.,0.]),1.);self.assertEqual(m.cosine([1.,0.],[0.,1.]),0.)
    def test_scoped_retrieval(self):
        v=[1.]*1024
        def rec(symbol,bar):
            return dict(key=f"nexus:{symbol}:M15:{bar}",symbol=symbol,last_bar=bar,query="test",text='{"features":{"close":1.1},"signals":{"Q01":"NEUTRE"}}')
        with tempfile.TemporaryDirectory() as t,patch.object(m,"DB",Path(t)/"memory.sqlite"),patch.object(m,"embeddings",side_effect=lambda xs:[v]*len(xs)):
            m.process([rec("EURUSD",1),rec("BTCUSD",1),dict(rec("EURUSD",1),key="nexus:EURUSD:H1:1")])
            result=m.process([rec("EURUSD",2)])["EURUSD"]
            self.assertEqual(result["dimensions"],1024);self.assertEqual(result["indexed"],2);self.assertTrue(result["current_indexed"]);self.assertEqual(len(result["historical"]),1)
            self.assertEqual(result["historical"][0]["evidence"]["signals"]["Q01"],"NEUTRE")
            self.assertTrue(result["historical"][0]["key"].startswith("nexus:EURUSD:"))
if __name__=="__main__":unittest.main()
