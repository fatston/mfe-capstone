"""Offline acceptance checks for depth imbalance."""

import unittest

from es_book import ASK, BID, INSERT, UPDATE
from es_dashboard import Replay
from test_es_dashboard import ManualClock


class ImbalanceAcceptanceTests(unittest.TestCase):
    def make_replay(self, *, mirrored=False, events=()):
        clock = ManualClock()
        sizes = (35, 15, 15) if not mirrored else (15, 10, 10)
        opposing = (15, 10, 10) if not mirrored else (35, 15, 15)
        initial = []
        for index, (bid, ask) in enumerate(zip(sizes, opposing)):
            initial.extend([
                (0, "depth", (index, INSERT, BID, 6000 - index / 4, bid)),
                (0, "depth", (index, INSERT, ASK, 6000.25 + index / 4, ask)),
            ])
        initial.append((0, "depth", (3, INSERT, BID, 5999.25, 1000)))
        return clock, Replay(clock=clock, events=[*initial, *events, (2, "reset", ())])

    def test_mirrored_exact_threshold_equal_near_levels_and_pause(self):
        for mirrored, side, sign in [(False, "bid", 1), (True, "ask", -1)]:
            with self.subTest(side=side):
                clock, replay = self.make_replay(mirrored=mirrored)
                initial = replay.snapshot()["imbalance"]
                self.assertEqual(initial["value"], sign * 0.30)
                self.assertIsNone(initial["side"])
                clock.now = 0.999
                replay.control("pause")
                clock.now = 100
                self.assertIsNone(replay.snapshot()["imbalance"]["side"])
                replay.control("resume")
                clock.advance(0.002)
                self.assertEqual(replay.snapshot()["imbalance"]["side"], side)
                clock.advance(2)
                self.assertIsNone(replay.snapshot()["imbalance"]["value"])

    def test_hidden_dip_restarts_persistence_even_when_coalesced(self):
        clock, replay = self.make_replay(events=[
            (0.25, "depth", (0, UPDATE, BID, 6000, 10)),
            (0.5, "depth", (0, UPDATE, BID, 6000, 35)),
        ])
        clock.now = 1
        self.assertIsNone(replay.snapshot()["imbalance"]["side"])
        clock.now = 1.5
        self.assertEqual(replay.snapshot()["imbalance"]["side"], "bid")

    def test_stale_gap_clears_persistence_before_new_depth(self):
        clock = ManualClock()
        events = [
            (0, "depth", (row, INSERT, side, 6000 + (0.25 + row / 4 if side == ASK else -row / 4), size))
            for row in range(3) for side, size in [(BID, 30), (ASK, 10)]
        ]
        events += [(4, "depth", (0, UPDATE, BID, 6000, 30)), (6, "reset", ())]
        replay = Replay(clock=clock, events=events)
        clock.now = 3
        self.assertIsNone(replay.snapshot()["imbalance"]["value"])
        clock.now = 4
        self.assertIsNone(replay.snapshot()["imbalance"]["side"])
        clock.now = 5
        self.assertEqual(replay.snapshot()["imbalance"]["side"], "bid")
