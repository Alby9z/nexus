import unittest
from unittest.mock import patch
from backtest_engine import simulate, WARMUP, validate_cost
from strategy_engine import evaluate

def fixture(n=360):
    return [dict(time=1700000000+i*3600,open=100+i*.01,close=(100+i*.01)*1.001,high=(100+i*.01)*1.002,low=100+i*.01-.02) for i in range(n)]
class ResearchTest(unittest.TestCase):
    def test_causal_and_costs(self):
        bars=fixture(); ends=[]
        def fixed(prefix,detailed=False):
            ends.append(prefix[-1]["time"])
            return [dict(id=f"Q{i:02d}",signal="NEUTRE" if i==6 else "HAUSSIER") for i in range(1,9)]
        with patch("backtest_engine.evaluate",fixed):
            result=simulate(bars,2,1,1)
        self.assertEqual(ends,[b["time"] for b in bars[WARMUP-1:-1]])
        q=result["strategies"][0]
        self.assertEqual(q["all"]["trades"],60)
        self.assertEqual(q["validation"]["trades"],18)
        self.assertAlmostEqual(q["all"]["net_return"],100*((1+.0006)**60-1),places=7)
        self.assertGreater(q["all"]["gross_return"],q["all"]["net_return"])
        self.assertEqual(result["strategies"][5]["all"]["trades"],0)
        self.assertIsNone(result["strategies"][5]["all"]["win_rate"])
    def test_validation(self):
        for v in ("nan","inf",-1,1001):
            with self.assertRaises(ValueError): validate_cost(v)
        with self.assertRaises(ValueError): simulate(fixture(300),2,1,1)
    def test_same_directional_rules(self):
        bars=fixture()
        self.assertEqual([(r["id"],r["signal"]) for r in evaluate(bars)],[(r["id"],r["signal"]) for r in evaluate(bars,detailed=False)])
if __name__=="__main__": unittest.main()
