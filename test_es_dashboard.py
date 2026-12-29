"""Acceptance tests for the local ES order-book dashboard."""

import http.client
import importlib
import json
import threading
import unittest
from unittest.mock import patch


class ManualClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class ReplayAcceptanceTests(unittest.TestCase):
    def setUp(self):
        try:
            self.dashboard = importlib.import_module("es_dashboard")
        except ModuleNotFoundError as error:
            if error.name != "es_dashboard":
                raise
            self.fail("The approved local ES dashboard entry point (es_dashboard) is missing.")

        self.clock = ManualClock()
        # Timed replay events use the positional book's update fields.
        self.events = [
            (0, "depth", (0, 0, 1, 6000.00, 10)),
            (0, "depth", (1, 0, 1, 5999.75, 20)),
            (0, "depth", (0, 0, 0, 6000.25, 10)),
            (0, "depth", (1, 0, 0, 6000.50, 15)),
            (2, "depth", (0, 1, 1, 6000.00, 14)),
            (4, "reset", ()),
            (5, "depth", (0, 0, 1, 6001.00, 12)),
            (6, "depth", (0, 0, 0, 6001.25, 11)),
        ]

        with patch("socket.socket.connect", side_effect=AssertionError("Replay opened a network connection")):
            replay = self.dashboard.Replay(clock=self.clock, events=self.events)
            self.server = self.dashboard.create_server(replay, port=0)
        self.addCleanup(self.server.server_close)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)

    def stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=3)
        self.assertFalse(self.thread.is_alive(), "The dashboard server did not stop.")

    def connect(self):
        host, port = self.server.server_address[:2]
        return http.client.HTTPConnection(host, port, timeout=3)

    def snapshot(self):
        connection = self.connect()
        try:
            connection.request("GET", "/events", headers={"Accept": "text/event-stream"})
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            self.assertTrue(response.getheader("Content-Type", "").startswith("text/event-stream"))
            payload = []
            for line in response:
                if line.startswith(b"data:"):
                    payload.append(line.partition(b":")[2].strip())
                if line.strip() == b"" and payload:
                    return json.loads(b"\n".join(payload))
            self.fail("The event stream closed before sending a snapshot.")
        finally:
            connection.close()

    def control(self, action):
        connection = self.connect()
        try:
            connection.request("POST", f"/replay/{action}")
            response = connection.getresponse()
            self.assertIn(response.status, (200, 204))
            response.read()
        finally:
            connection.close()

    def test_local_page_and_stream_report_the_initial_ladder(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        connection = self.connect()
        try:
            connection.request("GET", "/")
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            self.assertIn("text/html", response.getheader("Content-Type", ""))
            page = response.read().decode("utf-8")
        finally:
            connection.close()

        for label in ("Bid", "Ask", "Pause", "Resume", "Restart"):
            with self.subTest(label=label):
                self.assertIn(label.casefold(), page.casefold())

        state = self.snapshot()
        self.assertEqual(state["source"], "synthetic")
        self.assertIn("ES", state["contract"])
        self.assertEqual(state["status"], "ready")
        self.assertEqual(state["replay_seconds"], 0)
        self.assertEqual(
            [(row["price"], row["size"]) for row in state["bids"]],
            [(6000.00, 10), (5999.75, 20)],
        )
        self.assertEqual(
            [(row["price"], row["size"]) for row in state["asks"]],
            [(6000.25, 10), (6000.50, 15)],
        )
        self.assertEqual(state["spread_ticks"], 1)
        self.assertEqual(state["midpoint"], 6000.125)

    def test_pause_freezes_time_and_restart_restores_the_initial_book(self):
        initial = self.snapshot()
        self.clock.advance(1)
        self.control("pause")
        paused = self.snapshot()
        self.assertEqual(paused["replay_seconds"], 1)
        self.clock.advance(10)
        still_paused = self.snapshot()
        for key in ("replay_seconds", "quote_age_seconds", "bids", "asks"):
            with self.subTest(key=key):
                self.assertEqual(still_paused[key], paused[key])

        self.control("resume")
        self.clock.advance(1)
        resumed = self.snapshot()
        self.assertEqual(resumed["replay_seconds"], 2)
        self.assertEqual(resumed["bids"][0]["size"], 14)
        self.assertEqual(resumed["asks"], initial["asks"])

        self.control("restart")
        restarted = self.snapshot()
        for key in ("replay_seconds", "bids", "asks", "spread_ticks", "midpoint"):
            with self.subTest(key=key):
                self.assertEqual(restarted[key], initial[key])

    def test_reset_withholds_the_book_until_both_sides_recover(self):
        self.assertEqual(self.snapshot()["status"], "ready")
        self.clock.advance(4)
        reset = self.snapshot()
        self.assertEqual(reset["status"], "unavailable")
        self.assertFalse(reset["bids"])
        self.assertFalse(reset["asks"])

        self.clock.advance(1)
        one_sided = self.snapshot()
        self.assertEqual(one_sided["status"], "unavailable")
        self.assertIsNone(one_sided["midpoint"])

        self.clock.advance(1)
        recovered = self.snapshot()
        self.assertEqual(recovered["status"], "ready")
        self.assertEqual([row["price"] for row in recovered["bids"]], [6001.00])
        self.assertEqual([row["price"] for row in recovered["asks"]], [6001.25])
        self.assertEqual(recovered["spread_ticks"], 1)
        self.assertEqual(recovered["midpoint"], 6001.125)


if __name__ == "__main__":
    unittest.main()
