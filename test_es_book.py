"""Offline acceptance tests for the ES depth command."""

import asyncio
import importlib
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch


class DepthTests(unittest.TestCase):
    def setUp(self):
        try:
            self.es = importlib.import_module("es_book")
        except ModuleNotFoundError as exc:
            if exc.name != "es_book":
                raise
            self.fail("The proposed es_book command and depth API are missing.")

    def test_demo_is_offline_and_shows_five_rows(self):
        output = io.StringIO()
        with patch("socket.socket.connect") as connect, redirect_stdout(output):
            self.assertEqual(self.es.main([]), 0)
        connect.assert_not_called()
        text = output.getvalue().lower()
        self.assertIn("synthetic", text)
        rows = [line.split() for line in text.splitlines()
                if line.strip() and line.strip()[0].isdigit()]
        self.assertEqual(len(rows), 5)
        for row in rows:
            self.assertGreater(int(row[0]), 0)
            self.assertGreater(int(row[-1]), 0)
        self.assertEqual(rows[0][1], "6000.00")
        self.assertEqual(rows[0][-2], "6000.25")
        self.assertRegex(text, r"spread\D+1 tick\b")
        self.assertRegex(text, r"midpoint\D+6000\.125\b")

    def test_shift_replace_delete_preserves_other_side(self):
        book = self.es.Book()
        book.apply(0, 0, 0, 6000.50, 8)
        book.apply(0, 0, 1, 6000, 7)
        book.apply(0, 0, 1, 6000.25, 4)
        book.apply(1, 1, 1, 6000, 19)
        book.apply(0, 2, 1, 0, 0)
        self.assertEqual(book.bids, [(24000, 19)])
        self.assertEqual(book.asks, [(24002, 8)])

    def test_reset_discards_both_sides(self):
        feed = self.es.Depth()
        feed.updateMktDepth(1, 0, 0, 0, 6001, 4)
        feed.updateMktDepth(1, 0, 0, 1, 6000, 5)
        feed.error(1, 317, "reset")
        self.assertEqual((feed.book.bids, feed.book.asks), ([], []))
        feed.updateMktDepth(1, 0, 0, 1, 5999, 3)
        self.assertEqual(feed.book.bids, [(23996, 3)])

    def test_invalid_updates_rejected(self):
        for event in [(1, 0, 1, 6000, 1), (0, 1, 1, 6000, 1),
                      (0, 2, 0, 0, 0), (0, 0, 0, 6000.1, 1),
                      (0, 0, 1, 6000, 0), (0, 0, 1, 6000, 1.5)]:
            with self.subTest(event=event), self.assertRaises(ValueError):
                self.es.Book().apply(*event)

    def test_invalid_final_book_withheld(self):
        for bids, asks in [([6000], []), ([6000], [6000]), ([6000], [5999]),
                           ([6000, 6001], [6002]), ([6000], [6002, 6001])]:
            with self.subTest(bids=bids, asks=asks):
                book = self.es.Book()
                for side, prices in enumerate((asks, bids)):
                    for index, price in enumerate(prices):
                        book.apply(index, 0, side, price, 5)
                with self.assertRaises(ValueError):
                    book.snapshot()

    def run_feed(self, mode, args=("--ibkr", "202703", "--port", "4002")):
        calls = []
        output = io.StringIO()
        marker = "PRIVATE_TEST_MARKER"

        class FakeClient:
            """Only the permitted depth operations are available."""

            def __init__(self, feed):
                self.feed = feed
                self.connected = False

            async def connectAsync(self, host, port, clientId, timeout):
                calls.append(("connect", host, port, timeout))
                if mode == "timeout":
                    raise TimeoutError(marker)
                self.connected = True
                self.feed.managedAccounts([marker])

            def isConnected(self):
                return self.connected

            def reqMktDepth(self, reqId, contract, numRows, isSmartDepth, mktDepthOptions):
                calls.append(("depth", reqId, contract.symbol, contract.secType,
                              contract.exchange, contract.lastTradeDateOrContractMonth,
                              numRows, isSmartDepth))
                if mode == "denied":
                    self.feed.error(reqId, 354, marker)
                elif mode == "drop":
                    self.connected = False
                    self.feed.connectionClosed()
                elif mode == "success":
                    self.feed.updateMktDepthL2(reqId, 0, "CME", 0, 1, 6100, 3, False)
                    self.feed.updateMktDepth(reqId, 0, 0, 0, 6100.25, 7)

            def cancelMktDepth(self, reqId, isSmartDepth):
                calls.append(("cancel", reqId, isSmartDepth))

            def disconnect(self):
                calls.append(("disconnect",))
                self.connected = False

        # Windows uses a loopback socket pair to build the event loop.
        # Initialize it before guarding all connections made by the command.
        with (asyncio.Runner() as runner,
              patch("asyncio.run", runner.run),
              redirect_stdout(output), redirect_stderr(output),
              patch("socket.socket.connect") as connect):
            try:
                status = self.es.main(list(args), client_factory=FakeClient, seconds=0.01)
            except SystemExit as exc:
                status = exc.code
        connect.assert_not_called()
        text = output.getvalue()
        self.assertNotIn(marker, text)
        self.assertNotIn("synthetic", text.lower())
        return status, text, calls

    def test_single_local_es_subscription(self):
        status, text, calls = self.run_feed("success")
        self.assertEqual(status, 0)
        for value in ("ES", "IBKR", "202703", "6100.00", "6100.25"):
            self.assertIn(value, text)
        self.assertEqual(calls[0][:3], ("connect", "127.0.0.1", 4002))
        self.assertTrue(0 < calls[0][3] <= 5)
        self.assertEqual(calls[1:], [
            ("depth", 1, "ES", "FUT", "CME", "202703", 5, False),
            ("cancel", 1, False), ("disconnect",)
        ])

    def test_bad_expiry_rejected_before_connection(self):
        for args in [("--ibkr",), ("--ibkr", "202705"), ("--ibkr", "20270301")]:
            with self.subTest(args=args):
                status, _, calls = self.run_feed("success", args)
                self.assertNotEqual(status, 0)
                self.assertEqual(calls, [])

    def test_denial_drop_and_deadlines_fail_safely(self):
        for mode in ("denied", "drop", "timeout", "silent"):
            with self.subTest(mode=mode):
                status, text, calls = self.run_feed(mode)
                self.assertNotEqual(status, 0)
                self.assertTrue(text.strip())
                self.assertNotIn("midpoint", text.lower())
                self.assertEqual(calls[-1], ("disconnect",))
                expected = ["connect"]
                if mode != "timeout":
                    expected.append("depth")
                if mode in ("silent", "denied"):
                    expected.append("cancel")
                self.assertEqual([call[0] for call in calls[:-1]], expected)
