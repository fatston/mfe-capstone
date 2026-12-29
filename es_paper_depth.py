"""Read-only streaming depth for an explicitly confirmed IBKR paper session."""

import asyncio
import math
import re
import threading
import time
from collections import OrderedDict, deque
from types import SimpleNamespace

from es_book import REQUEST, ROWS, Book, Depth
from es_imbalance import Imbalance

STALE_SECONDS = 3
PUBLISH_SECONDS = 0.1


class PaperDepth:
    def __init__(self, *, client_factory=None, clock=time.monotonic,
                 wall_clock_ms=lambda: time.time_ns() / 1_000_000):
        self.client_factory = client_factory
        self.clock = clock
        self.wall_clock_ms = wall_clock_ms
        self.lock = threading.RLock()
        self.lifecycle = asyncio.Lock()
        self.sequence = 0
        self.month = None
        self.feed = self.client = None
        self.subscribed = False
        self._reset("disconnected", "Paper session is stopped")

    def _reset(self, status, message):
        self.book = Book()
        self.imbalance = Imbalance()
        self.status, self.message = status, message
        self.last_quote = self.callback_ms = self.last_published_at = None
        self.published = OrderedDict()
        self.delays = OrderedDict()
        self.intervals = deque(maxlen=512)
        self.sequence += 1

    async def start(self, month, port, *, paper_confirmed, read_only_confirmed):
        if paper_confirmed is not True or read_only_confirmed is not True:
            raise ValueError("Confirm Paper Trading and Read-Only API in TWS or IB Gateway first.")
        if not re.fullmatch(r"20[0-9]{2}(03|06|09|12)", month) or not 1 <= port <= 65535:
            raise ValueError("Use a quarterly ES month and a valid localhost broker port.")
        async with self.lifecycle:
            self._close()
            with self.lock:
                self.month = month
                self._reset("waiting", "Connecting to the confirmed paper session")
                self.feed = PaperCallbacks(self)
            try:
                fields = dict(symbol="ES", secType="FUT", exchange="CME", currency="USD",
                              multiplier="50", lastTradeDateOrContractMonth=month)
                if self.client_factory is None:
                    from ib_async import Contract
                    from ib_async.client import Client

                    self.client = Client(self.feed)
                    contract = Contract(**fields)
                else:
                    self.client = self.client_factory(self.feed)
                    contract = SimpleNamespace(**fields)
                async with asyncio.timeout(5):
                    await self.client.connectAsync("127.0.0.1", port, clientId=73, timeout=5)
                if not self.client.isConnected():
                    raise ConnectionError
                with self.lock:
                    self._reset("waiting", "Waiting for two-sided CME depth")
                self.subscribed = True
                self.client.reqMktDepth(REQUEST, contract, ROWS, False, [])
            except asyncio.CancelledError:
                self._close()
                raise
            except ImportError:
                self._close("unavailable", "Install requirements-depth.txt to use the paper feed")
            except Exception:
                self._close("unavailable", "Could not start paper depth. Check the local API and CME access")

    def _close(self, status="disconnected", message="Paper session is stopped"):
        with self.lock:
            client, subscribed = self.client, self.subscribed
            self.feed = self.client = None
            self.subscribed = False
            self._reset(status, message)
        if client is not None:
            try:
                if subscribed and client.isConnected():
                    client.cancelMktDepth(REQUEST, False)
            except Exception:
                pass
            finally:
                client.disconnect()

    async def stop(self):
        async with self.lifecycle:
            self._close()

    def _snapshot_levels(self, now):
        age = None if self.last_quote is None else max(0, now - self.last_quote)
        if self.status not in ("waiting", "ready"):
            return self.status, self.message, age, [], [], None
        if age is not None and age >= STALE_SECONDS:
            return "stale", "CME depth has gone stale", age, [], [], None
        try:
            bids, asks, spread = self.book.levels()
        except ValueError:
            return "waiting", self.message, age, [], [], None
        return "ready", "Receiving CME paper depth", age, bids, asks, spread

    def snapshot(self):
        with self.lock:
            now = self.clock()
            status, message, age, bids, asks, spread = self._snapshot_levels(now)
            if bids and self.sequence not in self.published:
                self.published[self.sequence] = self.callback_ms
                if len(self.published) > 512:
                    self.published.popitem(last=False)
                if self.last_published_at is not None:
                    self.intervals.append(now - self.last_published_at)
                self.last_published_at = now
            samples = sorted(self.delays.values())
            return {
                "source": "ibkr-paper", "contract": f"ES {self.month or ''}".strip(),
                "sequence": self.sequence, "status": status, "message": message,
                "quote_age_seconds": round(age, 1) if age is not None else None,
                "bids": [{"price": price / 4, "size": size} for price, size in bids],
                "asks": [{"price": price / 4, "size": size} for price, size in asks],
                "spread_ticks": spread,
                "midpoint": (bids[0][0] + asks[0][0]) / 8 if bids else None,
                "imbalance": self.imbalance.view(now, bids, asks, unavailable=message if not bids else None),
                "timing": {
                    "sample_count": len(samples),
                    "p50_ms": self._percentile(samples, 0.50),
                    "p95_ms": self._percentile(samples, 0.95),
                    "publication_interval_ms": round(1000 * sum(self.intervals) / len(self.intervals), 1)
                    if self.intervals else None,
                    "exchange_to_callback_ms": None,
                },
            }

    @staticmethod
    def _percentile(samples, percent):
        return samples[math.ceil(percent * len(samples)) - 1] if samples else None

    def acknowledge_frame(self, sequence, *, frame_ms):
        with self.lock:
            callback_ms = self.published.get(sequence)
            if callback_ms is None or sequence in self.delays or not math.isfinite(frame_ms):
                return
            delay = frame_ms - callback_ms
            if not 0 <= delay <= 1000 * STALE_SECONDS:
                return
            self.delays[sequence] = delay
            if len(self.delays) > 512:
                self.delays.popitem(last=False)


class PaperCallbacks(Depth):
    """Handle positional market data on the broker loop and ignore old sessions."""

    def __init__(self, session):
        self.session = session

    def connectionClosed(self):
        session = self.session
        with session.lock:
            if session.feed is self:
                session._reset("disconnected", "IBKR paper connection closed. Restart to reconnect")

    def error(self, request, code, *_):
        session = self.session
        with session.lock:
            if session.feed is not self or session.status == "disconnected":
                return
            if code == 317 and request in (-1, REQUEST) and session.status != "unavailable":
                session._reset("waiting", "CME depth reset. Waiting for fresh quotes")
            elif request == REQUEST or code in (1100, 1101, 1300, 2103, 316):
                session._reset("unavailable", "CME depth interrupted. Check access and restart the session")

    def updateMktDepth(self, request, *fields):
        session = self.session
        now, callback_ms = session.clock(), session.wall_clock_ms()
        with session.lock:
            if request != REQUEST or session.feed is not self or session.status not in ("waiting", "ready"):
                return
            try:
                session.book.apply(*fields)
            except (TypeError, ValueError, OverflowError):
                session._reset("unavailable", "Invalid CME depth update. Restart the session")
                return
            session.sequence += 1
            try:
                bids, asks, _ = session.book.levels()
            except ValueError:
                session.imbalance = Imbalance()
                return
            if session.last_quote is not None and now - session.last_quote >= STALE_SECONDS:
                session.imbalance = Imbalance()
            session.imbalance.view(now, bids, asks)
            session.last_quote = now
            session.callback_ms = callback_ms
            session.status = "ready"
            session.message = "Waiting for two-sided CME depth"
