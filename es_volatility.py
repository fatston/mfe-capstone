"""Compare five-minute realized variation with the starting option IV."""

import math
from collections import deque

SAMPLE_SECONDS = 5
WINDOW_SECONDS = 300
IV_SCALE = math.sqrt(WINDOW_SECONDS / (365 * 86400))
SAMPLES = WINDOW_SECONDS // SAMPLE_SECONDS + 1


def exceeds_estimate(realized, expected):
    return realized > 1.25 * expected


def unavailable(reason):
    return {"window_seconds": WINDOW_SECONDS, "reason": reason, "highlight": False,
            "realized_percent": None, "expected_percent": None, "ratio": None}


class VolatilityWindow:
    def __init__(self):
        self.samples = deque(maxlen=SAMPLES)
        self.instrument = None
        self.result = unavailable("Waiting for a complete five-minute window")

    def clear(self, reason):
        self.samples.clear()
        self.result = unavailable(reason)

    def observe(self, when, source, contract, midpoint, annual_iv):
        instrument = (source, contract)
        if instrument != self.instrument or (self.samples and when - self.samples[-1][0] != SAMPLE_SECONDS):
            self.clear("Waiting for a complete five-minute window")
        self.instrument = instrument
        if midpoint is None or not math.isfinite(midpoint) or midpoint <= 0:
            self.clear("Waiting for fresh ES midpoints")
            return self.result

        self.samples.append((when, math.log(midpoint), annual_iv))
        if len(self.samples) < SAMPLES:
            self.result = unavailable("Waiting for a complete five-minute window")
            return self.result

        start_iv = self.samples[0][2]
        if start_iv is None or not math.isfinite(start_iv) or start_iv <= 0:
            self.result = unavailable("No valid matched IV at the start of the window")
            return self.result
        expected = start_iv * IV_SCALE
        log_midpoints = [sample[1] for sample in self.samples]
        realized = math.sqrt(math.fsum((later - prior) ** 2 for prior, later in
                                       zip(log_midpoints, log_midpoints[1:])))
        ratio = realized / expected if expected > 0 else math.inf
        if not math.isfinite(ratio):
            self.result = unavailable("The start-of-window IV gives an invalid estimate")
            return self.result
        self.result = {"window_seconds": WINDOW_SECONDS, "reason": None,
                       "highlight": exceeds_estimate(realized, expected),
                       "realized_percent": realized * 100, "expected_percent": expected * 100,
                       "ratio": ratio}
        return self.result
