"""Acceptance checks for the read-only regular IBKR account."""

import asyncio
import io
import unittest
from contextlib import redirect_stderr
from datetime import date
from unittest.mock import AsyncMock, patch

import es_dashboard
from es_book import ASK, BID, REQUEST
from test_es_options import FakeOptionBroker
from test_es_paper_depth import FakeBroker


class RegularTestBroker(FakeBroker, FakeOptionBroker):
    @property
    def options(self):
        return self.wrapper.options


class RegularStartupTests(unittest.TestCase):
    def test_cli_requires_explicit_mode_confirmations_and_port(self):
        with patch.object(es_dashboard, "serve_ibkr", new_callable=AsyncMock, create=True) as serve:
            for args in [
                ["--confirm-regular", "--confirm-read-only", "--ibkr-port", "4001"],
                ["--regular", "202703", "--confirm-read-only", "--ibkr-port", "4001"],
                ["--regular", "202703", "--confirm-regular", "--ibkr-port", "4001"],
                ["--regular", "202703", "--confirm-regular", "--confirm-read-only"],
                ["--regular", "202702", "--confirm-regular", "--confirm-read-only", "--ibkr-port", "4001"],
                ["--paper", "202703", "--regular", "202703", "--ibkr-port", "4001"],
            ]:
                with self.subTest(args=args), redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as error:
                        es_dashboard.main(args)
                    self.assertEqual(error.exception.code, 2)
            serve.assert_not_awaited()
            es_dashboard.main(["--regular", "202703", "--confirm-regular", "--confirm-read-only",
                               "--ibkr-port", "4001"])
            serve.assert_awaited_once()


class RegularBrokerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from es_paper_depth import IBKRDepth

        self.clock = 0.0
        self.clients = []
        self.session = IBKRDepth(mode="regular", client_factory=self.make_broker, with_options=True,
                                 clock=lambda: self.clock, wall_clock_ms=lambda: self.clock * 1000)
        self.addAsyncCleanup(self.session.stop)
        today = patch("es_options.cme_date", return_value=date(2027, 3, 1))
        today.start()
        self.addCleanup(today.stop)

    def make_broker(self, wrapper):
        client = RegularTestBroker(wrapper)
        self.clients.append(client)
        return client

    async def start_regular(self):
        await self.session.start("202703", 4001, regular_confirmed=True, read_only_confirmed=True)
        return self.clients[-1]

    async def test_scoped_requests_timing_options_entitlements_and_teardown(self):
        with self.assertRaises(ValueError):
            await self.session.start("202703", 4001, paper_confirmed=True, read_only_confirmed=True)
        self.assertEqual(self.clients, [])

        broker = await self.start_regular()
        self.assertEqual(broker.calls, [
            ("connect", "127.0.0.1", 4001),
            ("depth", REQUEST, "ES", "FUT", "CME", "202703", 5, False),
        ])
        broker.quote(BID, 6000)
        broker.quote(ASK, 6000.25)
        snapshot = self.session.snapshot()
        self.assertEqual(snapshot["source"], "ibkr-regular")
        self.assertEqual(snapshot["midpoint"], 6000.125)
        self.assertEqual(snapshot["quote_age_seconds"], 0)
        self.session.acknowledge_frame(snapshot["sequence"], frame_ms=25)
        self.assertEqual(self.session.snapshot()["timing"]["p95_ms"], 25)

        async with asyncio.timeout(2):
            while len(broker.calls) < 7:
                await asyncio.sleep(0.01)
        self.assertEqual([(row[0], *row[2:]) for row in broker.calls[2:]], [
            ("lookup", "FUT", "202703"), ("lookup", "FOP", "20270305"),
            ("quotes", 71, "", False, False), ("quotes", 120, "", False, False),
            ("quotes", 121, "", False, False),
        ])
        underlying, call, put = (row[1] for row in broker.calls[-3:])
        broker.wrapper.tickOptionComputation(call, 13, 0, 0.19)
        broker.wrapper.tickOptionComputation(put, 13, 0, 0.21)
        self.assertAlmostEqual(self.session.snapshot()["iv"]["annual_percent"], 20)
        broker.wrapper.error(put, 354, "private account detail")
        snapshot = self.session.snapshot()
        self.assertIsNone(snapshot["iv"]["annual_percent"])
        self.assertIn("permissions", snapshot["iv"]["reason"])
        self.assertNotIn("private account detail", str(snapshot))
        self.assertEqual(snapshot["status"], "ready")
        await self.session.stop()
        self.assertEqual(broker.calls[-5:], [
            ("cancel", underlying), ("cancel", call), ("cancel", put),
            ("cancel", REQUEST, False), ("disconnect",),
        ])
        self.assertEqual(self.session.snapshot()["source"], "ibkr-regular")

    async def test_reset_stale_denied_and_disconnected_depth_keeps_source(self):
        broker = await self.start_regular()
        broker.quote(BID, 6000)
        broker.quote(ASK, 6000.25)
        self.clock = 3.1
        self.assert_status("stale")
        broker.wrapper.error(REQUEST, 317, "reset")
        self.assert_status("waiting")
        broker.wrapper.error(REQUEST, 354, "private account detail")
        self.assert_status("unavailable")
        broker.drop()
        self.assert_status("disconnected")

    def assert_status(self, status):
        snapshot = self.session.snapshot()
        self.assertEqual(snapshot["status"], status)
        self.assertEqual(snapshot["source"], "ibkr-regular")
        self.assertEqual(snapshot["bids"], [])
        self.assertEqual(snapshot["asks"], [])
