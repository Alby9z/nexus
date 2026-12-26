import unittest
from unittest.mock import patch
from types import SimpleNamespace as N
import desk_reader as d

class TestTransactions(unittest.TestCase):
    def test_read_only_sort_filter_net_and_limit(self):
        mt=d.mt5
        buy=mt.DEAL_TYPE_BUY; sell=mt.DEAL_TYPE_SELL
        deals=[N(type=buy if i%2 else sell,entry=mt.DEAL_ENTRY_OUT,time=i,time_msc=i*1000,ticket=i,symbol="EURUSD",volume=.1,price=1.1,profit=10,commission=-2,swap=-1,fee=-.5) for i in range(25)]
        deals.append(N(type=mt.DEAL_TYPE_BALANCE))
        with patch.object(d,"connect",return_value=N(currency="USD",trade_mode=mt.ACCOUNT_TRADE_MODE_DEMO)),patch.object(mt,"positions_get",return_value=[]),patch.object(mt,"history_deals_get",return_value=deals),patch.object(mt,"shutdown") as stop:
            a=d.transactions()
        self.assertEqual(a["history_count"],25);self.assertEqual(len(a["history"]),20);self.assertEqual(a["history"][0]["time"],24);self.assertEqual(a["history"][0]["net"],6.5);self.assertEqual(a["execution"],"locked");stop.assert_called_once()
    def test_missing_history_not_empty(self):
        mt=d.mt5
        with patch.object(d,"connect",return_value=N(currency="EUR",trade_mode=mt.ACCOUNT_TRADE_MODE_DEMO)),patch.object(mt,"positions_get",return_value=[]),patch.object(mt,"history_deals_get",return_value=None),patch.object(mt,"shutdown"):
            a=d.transactions()
        self.assertIsNone(a["history"]);self.assertIsNone(a["history_count"]);self.assertEqual(a["positions"],[])
