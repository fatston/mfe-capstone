"""Track persistent size imbalance before display updates are coalesced."""


class Imbalance:
    def __init__(self):
        self.candidate = None
        self.since = None

    def view(self, now, bids, asks, *, unavailable=None):
        levels = min(len(bids), len(asks), 5)
        if unavailable or levels < 3:
            self.candidate = self.since = None
            return {"value": None, "side": None,
                    "reason": unavailable or "Need at least three levels on each side"}

        bid_size = sum(size for _, size in bids[:levels])
        ask_size = sum(size for _, size in asks[:levels])
        total = bid_size + ask_size
        difference = bid_size - ask_size
        side = None
        if abs(difference) * 10 >= total * 3:
            side = "bid" if difference > 0 else "ask"
        if side != self.candidate:
            self.candidate, self.since = side, now
        active = side if side and now - self.since >= 1 else None
        return {"value": difference / total, "side": active, "reason": None}
