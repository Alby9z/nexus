import tempfile,unittest
from pathlib import Path
from agent_learning import exchange,summary

class TestInstrumentJournal(unittest.TestCase):
    def test_selected_instrument_routes_persist(self):
        symbols=['EURUSD','GBPJPY','GER40.cash','XAUEUR']
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'journal.sqlite'
            rows={s:{'ok':True,'features':{'last_bar':900,'close':100},'strategies':[{'id':'Q01','signal':'HAUSSIER'}],'quote_state':'stale'} for s in symbols}
            r=exchange('cycle',rows,{'status':'not_validated'},lambda *x:None,db)
            self.assertEqual(len(r['recent']),20)
            self.assertEqual(r['total_messages'],56)
            self.assertEqual(set(r['recent_by_symbol']),set(symbols))
            for s in symbols:
                routes=r['recent_by_symbol'][s]
                self.assertEqual(len(routes),14)
                self.assertTrue(all(x['symbol']==s for x in routes))
                self.assertEqual(len({x['seq'] for x in routes}),14)
            self.assertEqual(summary(db)['recent_by_symbol'],r['recent_by_symbol'])
            self.assertEqual(summary(db)['execution'],'locked')
            self.assertFalse(summary(db)['automatic_weight_changes'])
