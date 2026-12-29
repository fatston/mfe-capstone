"""Acceptance tests for matched CME options and fresh model IV."""

import asyncio
import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace


def future():
    return SimpleNamespace(conId=71, secType="FUT", symbol="ES",
                           lastTradeDateOrContractMonth="20270319")


def pair(expiry, strike, *, underlying=71, id_base=100):
    return [
        SimpleNamespace(underConId=underlying, realExpirationDate=expiry, contract=SimpleNamespace(
            conId=id_base + index, secType="FOP", symbol="ES", right=right,
            lastTradeDateOrContractMonth=expiry, strike=strike, tradingClass="EW", multiplier="50",
        ))
        for index, right in enumerate(("C", "P"))
    ]


class OptionSelectionTests(unittest.TestCase):
    def test_cme_date_and_exact_underlying_expiry_and_strike_ties(self):
        from es_options import cme_date, expiration_dates, select_pair

        self.assertEqual(cme_date(datetime(2027, 3, 1, 5, 59, tzinfo=timezone.utc)), date(2027, 2, 28))
        self.assertEqual(cme_date(datetime(2027, 3, 1, 6, 0, tzinfo=timezone.utc)), date(2027, 3, 1))
        self.assertEqual(expiration_dates(date(2027, 3, 1)),
                         (date(2027, 3, 5), date(2027, 3, 4), date(2027, 3, 6)))
        details = [
            *pair("20270305", 6000, underlying=999),
            *pair("20270306", 6000),
            *pair("20270304", 6005, id_base=110),
            *pair("20270304", 6000, id_base=120),
            *pair("20270303", 6002.5),
        ]
        matched = select_pair(details, future(), 6002.5, date(2027, 3, 1))
        self.assertEqual((matched.expiry, matched.strike), (date(2027, 3, 4), 6000))
        self.assertEqual((matched.call.conId, matched.put.conId), (120, 121))


class FakeOptionBroker:
    def __init__(self):
        self.calls = []
        self.options = None

    def isConnected(self):
        return True

    def reqContractDetails(self, request, contract):
        self.calls.append(("lookup", request, contract.secType, contract.lastTradeDateOrContractMonth))
        rows = [SimpleNamespace(contract=future())] if contract.secType == "FUT" else [
            *pair(contract.lastTradeDateOrContractMonth, 6000, underlying=999),
            *pair(contract.lastTradeDateOrContractMonth, 6005, id_base=110),
            *pair(contract.lastTradeDateOrContractMonth, 6000, id_base=120),
        ]
        for row in rows:
            self.options.contract_detail(request, row)
        self.options.details_end(request)

    def reqMktData(self, request, contract, ticks, snapshot, regulatory, options):
        self.calls.append(("quotes", request, contract.conId, ticks, snapshot, regulatory))

    def cancelMktData(self, request):
        self.calls.append(("cancel", request))


class PaperOptionTests(unittest.IsolatedAsyncioTestCase):
    async def test_qualified_subscriptions_freshness_delayed_values_and_cleanup(self):
        from es_options import PaperOptions

        broker = FakeOptionBroker()
        clock = 50
        instrument = SimpleNamespace(secType="FUT", symbol="ES", lastTradeDateOrContractMonth="202703")
        options = PaperOptions(broker, instrument, clock=lambda: clock, today=lambda: date(2027, 3, 1))
        broker.options = options
        self.addCleanup(options.close)
        await options.select(6002.5)
        subscriptions = [row for row in broker.calls if row[0] == "quotes"]
        self.assertEqual([(row[2], row[3:]) for row in subscriptions],
                         [(71, ("", False, False)), (120, ("", False, False)), (121, ("", False, False))])
        _, call, put = [request for _, request, *_ in subscriptions]
        options.model_tick(call, 13, 0.19)
        self.assertIsNone(options.snapshot()["annual_percent"])
        options.model_tick(put, 13, 0.21)
        snapshot = options.snapshot()
        self.assertAlmostEqual(snapshot["annual_percent"], 20)
        self.assertEqual((snapshot["expiry"], snapshot["days"], snapshot["strike"]), ("2027-03-05", 4, 6000))
        self.assertEqual(snapshot["age_seconds"], 0)
        options.model_tick(put, 83, 0.21)
        self.assertIsNone(options.snapshot()["annual_percent"])
        options.data_type(put, 1)
        options.model_tick(put, 13, 0.21)
        clock = 81
        options.model_tick(call, 13, 0.19)
        self.assertIn("stale", options.snapshot()["reason"])
        options.error(put, 354)
        self.assertIn("permissions", options.snapshot()["reason"])
        options.close()
        self.assertEqual([row[1] for row in broker.calls if row[0] == "cancel"],
                         [row[1] for row in subscriptions])

    async def test_pending_lookup_can_be_cancelled(self):
        from es_options import PaperOptions

        broker = FakeOptionBroker()
        broker.reqContractDetails = lambda *_: None
        instrument = SimpleNamespace(secType="FUT", symbol="ES", lastTradeDateOrContractMonth="202703")
        options = PaperOptions(broker, instrument, today=lambda: date(2027, 3, 1))
        task = asyncio.create_task(options.select(6000))
        await asyncio.sleep(0)
        options.close()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(broker.calls, [])

    async def test_date_roll_cancels_ineligible_pair_without_fresh_depth(self):
        from es_options import PaperOptions

        day = date(2027, 3, 1)
        broker = FakeOptionBroker()
        instrument = SimpleNamespace(secType="FUT", symbol="ES", lastTradeDateOrContractMonth="202703")
        options = PaperOptions(broker, instrument, today=lambda: day)
        self.addCleanup(options.close)
        broker.options = options
        await options.select(6000)
        self.assertFalse(options.needs_selection())
        day = date(2027, 3, 3)
        options.expire_if_due()
        self.assertTrue(options.needs_selection())
        self.assertIn("outside", options.snapshot()["reason"])
        self.assertEqual(len([row for row in broker.calls if row[0] == "cancel"]), 3)
