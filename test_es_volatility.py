"""Offline acceptance checks for the five-minute volatility comparison."""

import math
import unittest

from es_dashboard import Replay
from test_es_dashboard import ManualClock


class VolatilityAcceptanceTests(unittest.TestCase):
    def test_replay_shows_simultaneous_labels_and_resets_both(self):
        clock = ManualClock()
        replay = Replay(clock=clock)
        clock.now = 319
        before = replay.snapshot()
        self.assertEqual(before["imbalance"]["side"], "bid")
        self.assertFalse(before["volatility"]["highlight"])
        clock.now = 320
        complete = replay.snapshot()
        self.assertEqual(complete["imbalance"]["side"], "bid")
        self.assertTrue(complete["volatility"]["highlight"])
        self.assertAlmostEqual(complete["volatility"]["realized_percent"], 0.0825, places=4)
        self.assertAlmostEqual(complete["volatility"]["expected_percent"], 0.0617, places=4)
        replay.control("restart")
        restarted = replay.snapshot()
        self.assertIsNone(restarted["imbalance"]["side"])
        self.assertFalse(restarted["volatility"]["highlight"])
        self.assertIsNone(restarted["volatility"]["ratio"])

    def test_quiet_choppy_windows_and_exact_threshold(self):
        from es_volatility import VolatilityWindow, exceeds_estimate

        self.assertFalse(exceeds_estimate(0.125, 0.1))
        self.assertTrue(exceeds_estimate(math.nextafter(0.125, 1), 0.1))
        for choppy in (False, True):
            with self.subTest(choppy=choppy):
                window = VolatilityWindow()
                for step in range(61):
                    midpoint = 6003.625 if choppy and step == 40 else 6000.125
                    result = window.observe(step * 5, "synthetic", "ES 202703", midpoint, 0.20)
                expected = math.sqrt(2) * math.log(6003.625 / 6000.125) if choppy else 0
                self.assertAlmostEqual(result["realized_percent"], expected * 100)
                self.assertAlmostEqual(result["expected_percent"], 20 * math.sqrt(300 / (365 * 86400)))
                self.assertEqual(result["highlight"], choppy)

    def test_gap_source_contract_and_invalid_start_iv(self):
        from es_volatility import VolatilityWindow

        for gap, source, contract, start_iv in [
            (True, "synthetic", "ES 202703", 0.20),
            (False, "ibkr-paper", "ES 202703", 0.20),
            (False, "synthetic", "ES 202706", 0.20),
            (False, "synthetic", "ES 202703", 0),
            (False, "synthetic", "ES 202703", float("nan")),
        ]:
            with self.subTest(gap=gap, source=source, contract=contract, start_iv=start_iv):
                window = VolatilityWindow()
                window.observe(0, "synthetic", "ES 202703", 6000, start_iv)
                for step in range(1, 61):
                    result = window.observe(step * 5, source, contract,
                                            None if gap and step == 30 else 6000, 0.20)
                self.assertFalse(result["highlight"])
                self.assertTrue(result["reason"])
