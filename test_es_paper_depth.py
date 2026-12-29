"""Offline acceptance tests for the read-only IBKR paper depth stream."""

import importlib
import unittest

from es_book import ASK, BID, INSERT, UPDATE, REQUEST


class FakeBroker:
    def __init__(self, wrapper, *, fail_connect=False):
        self.wrapper = wrapper
        self.fail_connect = fail_connect
        self.calls = []
        self.connected = False

    async def connectAsync(self, host, port, clientId, timeout):
        self.calls.append(("connect", host, port))
        if self.fail_connect:
            raise TimeoutError("private broker detail")
        self.connected = True

    def isConnected(self):
        return self.connected

    def reqMktDepth(self, request, contract, rows, smart, options):
        self.calls.append((
            "depth", request, contract.symbol, contract.secType, contract.exchange,
            contract.lastTradeDateOrContractMonth, rows, smart,
        ))

    def cancelMktDepth(self, request, smart):
        self.calls.append(("cancel", request, smart))

    def disconnect(self):
        self.calls.append(("disconnect",))
        self.connected = False

    def quote(self, side, price, size=10, operation=INSERT):
        self.wrapper.updateMktDepth(REQUEST, 0, operation, side, price, size)

    def drop(self):
        self.connected = False
        self.wrapper.connectionClosed()


class PaperDepthAcceptanceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        try:
            paper = importlib.import_module("es_paper_depth")
        except ModuleNotFoundError as error:
            if error.name != "es_paper_depth":
                raise
            self.fail("The approved IBKR paper depth service (es_paper_depth) is missing.")

        self.time = 0.0
        self.clients = []
        self.fail_connect = False
        self.session = paper.PaperDepth(
            client_factory=self.new_client,
            clock=lambda: self.time,
            wall_clock_ms=lambda: 100_000 + 1000 * self.time,
        )
        self.addAsyncCleanup(self.session.stop)

    def new_client(self, wrapper):
        broker = FakeBroker(wrapper, fail_connect=self.fail_connect)
        self.clients.append(broker)
        return broker

    async def connect(self):
        await self.session.start("202703", 4002, paper_confirmed=True, read_only_confirmed=True)
        return self.clients[-1]

    def ready_book(self, broker):
        broker.quote(BID, 6000.00)
        broker.quote(ASK, 6000.25)
        return self.session.snapshot()

    async def test_paper_and_read_only_confirmations_and_quarterly_contract_are_required(self):
        for month, paper, read_only in [
            ("202703", False, True),
            ("202703", True, False),
            ("202702", True, True),
        ]:
            with self.subTest(month=month, paper=paper, read_only=read_only):
                with self.assertRaises(ValueError):
                    await self.session.start(
                        month, 4002, paper_confirmed=paper, read_only_confirmed=read_only,
                    )
                self.assertEqual(self.clients, [])

        broker = await self.connect()
        self.assertEqual(broker.calls, [
            ("connect", "127.0.0.1", 4002),
            ("depth", REQUEST, "ES", "FUT", "CME", "202703", 5, False),
        ])
        self.assertEqual(self.session.snapshot()["status"], "waiting")
        await self.session.stop()
        self.assertEqual(broker.calls[-2:], [("cancel", REQUEST, False), ("disconnect",)])

    async def test_reset_stale_data_and_disconnect_never_return_synthetic_quotes(self):
        broker = await self.connect()
        state = self.ready_book(broker)
        self.assertEqual(state["source"], "ibkr-paper")
        self.assertEqual(state["status"], "ready")
        self.assertEqual(state["spread_ticks"], 1)

        self.time = 3.1
        stale = self.session.snapshot()
        self.assertEqual(stale["status"], "stale")
        self.assertAlmostEqual(stale["quote_age_seconds"], 3.1)
        self.assertFalse(stale["bids"])
        self.assertFalse(stale["asks"])

        broker.wrapper.error(REQUEST, 317, "depth reset")
        broker.quote(BID, 6001.00)
        self.assertEqual(self.session.snapshot()["status"], "waiting")
        broker.quote(ASK, 6001.25)
        self.assertEqual(self.session.snapshot()["bids"][0]["price"], 6001.00)

        broker.drop()
        disconnected = self.session.snapshot()
        self.assertEqual(disconnected["source"], "ibkr-paper")
        self.assertEqual(disconnected["status"], "disconnected")
        self.assertFalse(disconnected["bids"])

    async def test_connection_timeout_and_permission_denial_do_not_leak_broker_text(self):
        self.fail_connect = True
        timed_out = await self.connect()
        self.assertEqual(self.session.snapshot()["status"], "unavailable")
        self.assertEqual(timed_out.calls, [("connect", "127.0.0.1", 4002), ("disconnect",)])

        self.fail_connect = False
        broker = await self.connect()
        self.ready_book(broker)
        broker.wrapper.error(REQUEST, 354, "private broker detail")
        state = self.session.snapshot()
        self.assertEqual(state["status"], "unavailable")
        self.assertFalse(state["bids"])
        self.assertNotIn("private broker detail", str(state))
        await self.session.stop()
        self.assertEqual(broker.calls[-2:], [("cancel", REQUEST, False), ("disconnect",)])

    async def test_display_percentiles_use_only_unique_displayed_updates(self):
        broker = await self.connect()
        first = self.ready_book(broker)["sequence"]
        self.time = 0.1
        broker.quote(BID, 6000.00, size=11, operation=UPDATE)
        self.time = 0.2
        broker.quote(BID, 6000.00, size=12, operation=UPDATE)
        third = self.session.snapshot()["sequence"]
        self.assertNotEqual(first, third)

        self.session.acknowledge_frame(first, frame_ms=100_025)
        self.session.acknowledge_frame(third, frame_ms=100_225)
        self.session.acknowledge_frame(third, frame_ms=100_350)
        self.session.acknowledge_frame(third + 100, frame_ms=100_350)
        timing = self.session.snapshot()["timing"]
        self.assertEqual(timing["sample_count"], 2)
        self.assertAlmostEqual(timing["p50_ms"], 25)
        self.assertAlmostEqual(timing["p95_ms"], 25)
        self.assertIsNone(timing["exchange_to_callback_ms"])

        await self.session.stop()
        await self.connect()
        self.assertEqual(self.session.snapshot()["timing"]["sample_count"], 0)


if __name__ == "__main__":
    unittest.main()
