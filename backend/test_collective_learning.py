import copy,sqlite3,tempfile,unittest
from pathlib import Path
from collective_adaptation import learn
from agent_learning import exchange,summary

class TestCollective(unittest.TestCase):
    def test_candidate_uses_training_only(self):
        times=list(range(100))
        samples={"Q01":[(.01,.0096)]*100,"Q02":[(-.01,-.0104)]*100,"Q06":[None]*100}
        a=learn(samples,times,.0004)
        self.assertEqual(a["candidate_weights"],{"Q01":1.0})
        self.assertEqual(a["status"],"candidate_for_review")
        changed=copy.deepcopy(samples);changed["Q01"][75:]=[(-.02,-.0204)]*25
        b=learn(changed,times,.0004)
        self.assertEqual(b["candidate_weights"],a["candidate_weights"])
        self.assertEqual(b["comparison"]["validation"],a["comparison"]["validation"])
        self.assertEqual(b["status"],"candidate_rejected")
        self.assertFalse(b["automatic_weight_changes"])
    def test_insufficient_zero_and_no_candidate(self):
        self.assertEqual(learn({"Q01":[None]*20},list(range(20)),.0004)["status"],"insufficient_history")
        self.assertEqual(learn({"Q01":[None]*100},list(range(100)),.0004)["status"],"no_positive_training_candidate")
    def test_persistent_real_observations(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/"memory.sqlite"
            def go(cid,bar,price):
                r={"EURUSD":{"ok":True,"features":{"last_bar":bar,"close":price},"strategies":[{"id":"Q01","signal":"HAUSSIER"}],"quote_state":"stale","history_fingerprint":"test","historical_learning":{"version":"v","status":"candidate_rejected"}}}
                out=exchange(cid,r,{"status":"not_validated"},lambda *x:None,db)
                self.assertEqual(r["EURUSD"]["peer_feedback"]["execution"]["decision"],"locked")
                return out,r
            a,_=go("one",900,100)
            self.assertEqual(a["observed"],1);self.assertEqual(a["evaluated"],0)
            self.assertEqual(len(a["routes"]),14);self.assertEqual(a["total_messages"],14)
            b,_=go("two",900,100)
            self.assertEqual(b["observed"],1);self.assertEqual(b["historical_runs"],1)
            self.assertEqual(b["routes"],[]);self.assertEqual(b["total_messages"],14) # meme etat : aucun echange fictif
            self.assertEqual(len(b["recent_by_symbol"]["EURUSD"]),14)
            c,r=go("three",1800,99)
            self.assertEqual(c["evaluated"],1);self.assertEqual(r["EURUSD"]["collective_memory"]["observations"]["Q01"]["losses"],1)
            e,_=go("four",3600,101)
            self.assertEqual(e["evaluated"],1) # no fabricated outcome across gap
            self.assertEqual(summary(db)["total_messages"],42)
            go("five",3600,101);self.assertEqual(summary(db)["total_messages"],42)
            with self.assertRaises(ValueError):go("four",3600,101)
            self.assertEqual(summary(db)["total_messages"],42)

if __name__=="__main__":unittest.main()
