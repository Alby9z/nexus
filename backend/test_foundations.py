import json,subprocess,sys,unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch
import server_clock as K, http_guard as H, units, event_backtest as B
class Clock(unittest.TestCase):
    def setUp(self): K.reset()
    def tearDown(self): K.reset()
    def test_two_moving_ticks_needed(self):
        now=1798358335. # hiver : New York UTC-5, serveur UTC+2
        self.assertFalse(K.feed(now+7199,now)); self.assertEqual(K.utc(5000),5000)
        self.assertFalse(K.feed(now+7199,now+10)) # tick fige : non confirme
        self.assertTrue(K.feed(now+7219,now+20)); self.assertEqual(K.status()["offset_hours"],2); self.assertEqual(K.status()["rule"],"New York + 7 h")
        self.assertEqual(K.utc(now+7200),now)
    def test_summer_bars(self):
        now=1798358335.; K.feed(now+7199,now); K.feed(now+7209,now+10)
        self.assertEqual(K.utc(1782043200),1782043200-3*3600) # 21 juin 2026 : UTC+3
    def test_stale_rejected(self):
        now=1798358335.
        for i in range(5): self.assertFalse(K.feed(1798156496,now+10*i))
        self.assertFalse(K.status()["confirmed"])
class Guard(unittest.TestCase):
    def test_paths(self):
        for p in ("/","/index.html","/cockpit","/cockpit.mjs?v=1","/node_modules/three/build/three.module.js"): self.assertTrue(H.static_path(p),p)
        for p in ("/.env","/.env.txt","/data/market.sqlite3","/backend/server.py","/node_modules/three/build/..%2f..%2f..%2f.env.txt","/node_modules/three/build/../../../.env.txt","/node_modules/three/build/..%5c..%5c.env.txt",
                  "/node_modules/three/build/%252e%252e%252f.env.txt","//.env.txt","/node_modules/three/build/","/C:/x.js","/index.html/"): self.assertIsNone(H.static_path(p),p)
    def test_host(self): self.assertTrue(H.host_ok("127.0.0.1:8771",8771)); self.assertFalse(H.host_ok("evil.test:8771",8771)); self.assertFalse(H.host_ok(None,8771))
class Units(unittest.TestCase):
    def test_units(self):
        f=lambda n,a,b,d:units.unit_for(N(name=n,currency_base=a,currency_profit=b,digits=d,point=10.**-d,trade_tick_size=10.**-d))
        self.assertEqual(f("EURUSD","EUR","USD",5)[1],"pip"); self.assertAlmostEqual(f("USDJPY","USD","JPY",3)[0],.01); self.assertEqual(f("GER40.cash","EUR","EUR",2),(.01,"tick")); self.assertEqual(f("XAUUSD","XAU","USD",2)[1],"tick")
def bar(i,o,h,l,c): return dict(time=i*900,open=o,high=h,low=l,close=c,spread=0)
class Events(unittest.TestCase):
    def go(self,bars,want,**k):
        sig=[(i,{"X":w},1.,1.) for i,w in enumerate(want)]
        return B.run(bars,sig,"X",0.,**{**dict(sl=1,tp=2,spread_bps=0,commission_bps=0,slippage_bps=0),**k})
    def test_next_open_and_target(self):
        t=self.go([bar(0,9,9,9,9),bar(1,10,10.5,9.5,10),bar(2,10,12.5,9.8,12)],[1,1])[0]
        self.assertEqual((t["entry"],t["exit"],t["reason"],t["r"]),(10,12,"objectif",2))
    def test_stop_first_when_ambiguous(self): self.assertEqual(self.go([bar(0,9,9,9,9),bar(1,10,13,8,12)],[1])[0]["r"],-1)
    def test_gap_worse_than_stop(self):
        t=self.go([bar(0,9,9,9,9),bar(1,10,10.5,9.5,10),bar(2,7,7.5,6.5,7)],[1,1])[0]; self.assertEqual((t["reason"],t["r"]),("stop (gap)",-3))
    def test_cost_once_per_trade(self):
        n=40; b=[bar(i,100,100.2,99.8,100) for i in range(n)]
        t=self.go(b,[1]*(n-1),commission_bps=5,max_hold=999); self.assertEqual(len(t),1); self.assertAlmostEqual(t[0]["fee_r"],.1); self.assertAlmostEqual(t[0]["r"],-.1)
    def test_spread_both_sides(self):
        b=[bar(0,100,100,100,100),bar(1,100,100.1,99.9,100)]
        for w in (1,-1): self.assertAlmostEqual(self.go(b,[w],spread_bps=10)[0]["r"],-.1)
    def test_causal(self):
        import math
        b=[bar(i,*(lambda p,q:(p,max(p,q)+.2,min(p,q)-.2,q))(100+5*math.sin(i/9),100+5*math.sin((i+1)/9))) for i in range(420)]
        changed=b[:400]+[dict(x,open=x["open"]*2,high=x["high"]*2,low=x["low"]*2,close=x["close"]*2) for x in b[400:]]
        self.assertEqual(B.signals(b)[:100],B.signals(changed)[:100]) # le futur ne modifie aucun signal passe
        a=B.backtest(b)
        self.assertGreater(sum(s["all"]["trades"] for s in a["strategies"]),5)
class NoOrders(unittest.TestCase):
    def test_no_execution_call(self):
        for f in Path(__file__).parent.rglob("*.py"):
            if f.name.startswith("test_"): continue
            s=f.read_text(encoding="utf-8-sig"); self.assertNotIn("order_"+"send",s,f.name); self.assertNotIn("order_"+"check",s,f.name)
if __name__=="__main__": unittest.main()
