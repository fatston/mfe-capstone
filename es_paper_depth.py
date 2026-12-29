"""Read-only streaming depth for an explicitly confirmed local IBKR session."""

import asyncio
import math
import re
import threading
import time
from collections import OrderedDict, deque
from types import SimpleNamespace

from es_book import REQUEST, ROWS, Book, Depth
from es_imbalance import Imbalance
from es_options import PaperOptions, iv_view
from es_volatility import SAMPLE_SECONDS, VolatilityWindow

STALE_SECONDS = 3
PUBLISH_SECONDS = 0.1
ACCOUNT_LABELS = {"paper": "Paper Trading", "regular": "regular account"}


def validate_broker_settings(mode, month, port, *, paper_confirmed=False,
                             regular_confirmed=False, read_only_confirmed=False):
    if mode not in ACCOUNT_LABELS:
        raise ValueError("Select Paper Trading or regular-account mode.")
    confirmations = {"paper": paper_confirmed, "regular": regular_confirmed}
    other_mode = "regular" if mode == "paper" else "paper"
    if confirmations[mode] is not True or confirmations[other_mode] or read_only_confirmed is not True:
        raise ValueError(f"Confirm the {ACCOUNT_LABELS[mode]} login and Read-Only API in TWS or IB Gateway.")
    if not isinstance(month, str) or not re.fullmatch(r"20[0-9]{2}(03|06|09|12)", month):
        raise ValueError("Use a quarterly ES delivery month in YYYYMM format.")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Set --ibkr-port to the configured local API socket port.")


class IBKRDepth:
    def __init__(self, *, client_factory=None, clock=time.monotonic,
                 wall_clock_ms=lambda: time.time_ns() / 1_000_000, with_options=False, mode="paper"):
        if mode not in ACCOUNT_LABELS:
            raise ValueError("Select Paper Trading or regular-account mode.")
        self.mode = mode
        self.client_factory = client_factory
        self.clock = clock
        self.wall_clock_ms = wall_clock_ms
        self.with_options = with_options
        self.lock = threading.RLock()
        self.lifecycle = asyncio.Lock()
        self.sequence = 0
        self.month = None
        self.feed = self.client = None
        self.options_task = None
        self.volatility_task = None
        self.subscribed = False
        self._reset("disconnected", "IBKR session is stopped")

    def _reset(self, status, message):
        self.book = Book()
        self.imbalance = Imbalance()
        self.volatility = VolatilityWindow()
        self.status, self.message = status, message
        self.last_quote = self.callback_ms = self.last_published_at = None
        self.published = OrderedDict()
        self.delays = OrderedDict()
        self.intervals = deque(maxlen=512)
        self.sequence += 1

    async def start(self, month, port, *, paper_confirmed=False, regular_confirmed=False, read_only_confirmed):
        validate_broker_settings(self.mode, month, port, paper_confirmed=paper_confirmed,
                                 regular_confirmed=regular_confirmed, read_only_confirmed=read_only_confirmed)
        async with self.lifecycle:
            self._close()
            with self.lock:
                self.month = month
                self._reset("waiting", f"Connecting to the confirmed {ACCOUNT_LABELS[self.mode]} session")
                self.feed = IBKRCallbacks(self)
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
                if self.with_options:
                    with self.lock:
                        options = self.feed.options = PaperOptions(self.client, contract, clock=self.clock)
                    self.options_task = asyncio.create_task(self._watch_options(options))
                    self.volatility_task = asyncio.create_task(self._watch_volatility(self.feed))
            except asyncio.CancelledError:
                self._close()
                raise
            except ImportError:
                self._close("unavailable", "Install requirements-depth.txt to use the IBKR feed")
            except Exception:
                self._close("unavailable", "Could not start IBKR depth. Check the local API and CME access")

    def _close(self, status="disconnected", message="IBKR session is stopped"):
        with self.lock:
            client, subscribed = self.client, self.subscribed
            options = self.feed.options if self.feed else None
            self.feed = self.client = None
            self.subscribed = False
            self._reset(status, message)
        tasks = [task for task in (self.options_task, self.volatility_task) if task is not None]
        self.options_task = self.volatility_task = None
        for task in tasks:
            task.cancel()
        if options is not None:
            options.close(message)
        if client is not None:
            try:
                if subscribed and client.isConnected():
                    client.cancelMktDepth(REQUEST, False)
            except Exception:
                pass
            finally:
                client.disconnect()
        return tasks

    async def stop(self):
        async with self.lifecycle:
            tasks = self._close()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

    def _midpoint(self):
        with self.lock:
            _, _, _, bids, asks, _ = self._snapshot_levels(self.clock())
            return (bids[0][0] + asks[0][0]) / 8 if bids else None

    async def _watch_options(self, options):
        next_retry = 0
        try:
            while options.client.isConnected():
                now = self.clock()
                options.expire_if_due()
                midpoint = self._midpoint()
                if midpoint is not None and now >= next_retry and options.needs_selection():
                    await options.select(midpoint, latest_midpoint=self._midpoint)
                    next_retry = self.clock() + 30
                await asyncio.sleep(0.25)
        except asyncio.CancelledError:
            raise
        except Exception:
            options.close("IBKR options unavailable. Check CME access and timezone data")

    async def _watch_volatility(self, feed):
        last_bucket = None
        while self.feed is feed and self.client.isConnected():
            with self.lock:
                now = self.clock()
                bucket = math.floor(now / SAMPLE_SECONDS) * SAMPLE_SECONDS
                if bucket != last_bucket:
                    last_bucket = bucket
                    midpoint = self._midpoint()
                    annual = feed.options.snapshot()["annual_percent"] if midpoint is not None else None
                    self.volatility.observe(bucket, f"ibkr-{self.mode}", self.month, midpoint,
                                            annual / 100 if annual is not None else None)
            await asyncio.sleep(PUBLISH_SECONDS)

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
        return "ready", "Receiving real-time CME depth", age, bids, asks, spread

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
            options = self.feed.options if self.feed else None
            iv = options.snapshot() if options else iv_view("IBKR model IV", reason=message)
            if not bids:
                self.volatility.clear("Waiting for fresh ES midpoints")
            return {
                "source": f"ibkr-{self.mode}", "contract": f"ES {self.month or ''}".strip(),
                "sequence": self.sequence, "status": status, "message": message,
                "quote_age_seconds": round(age, 1) if age is not None else None,
                "bids": [{"price": price / 4, "size": size} for price, size in bids],
                "asks": [{"price": price / 4, "size": size} for price, size in asks],
                "spread_ticks": spread,
                "midpoint": (bids[0][0] + asks[0][0]) / 8 if bids else None,
                "imbalance": self.imbalance.view(now, bids, asks, unavailable=message if not bids else None),
                "iv": iv,
                "volatility": self.volatility.result,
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


PaperDepth = IBKRDepth


class IBKRCallbacks(Depth):
    """Handle positional market data on the broker loop and ignore old sessions."""

    def __init__(self, session):
        self.session = session
        self.options = None

    def connectionClosed(self):
        session = self.session
        with session.lock:
            if session.feed is self:
                session._reset("disconnected", "IBKR connection closed. Restart to reconnect")
                if self.options:
                    self.options.close("IBKR connection closed")

    def error(self, request, code, *_):
        session = self.session
        with session.lock:
            if session.feed is not self or session.status == "disconnected":
                return
            if code == 317 and request in (-1, REQUEST) and session.status != "unavailable":
                session._reset("waiting", "CME depth reset. Waiting for fresh quotes")
            elif request == REQUEST or code in (1100, 1101, 1300, 2103, 316):
                session._reset("unavailable", "CME depth interrupted. Check access and restart the session")
                if self.options and code in (1100, 1101, 1300):
                    self.options.close("IBKR connection interrupted")
            elif self.options:
                self.options.error(request, code)

    def contractDetails(self, request, detail):
        if self.options:
            self.options.contract_detail(request, detail)

    def contractDetailsEnd(self, request):
        if self.options:
            self.options.details_end(request)

    def marketDataType(self, request, kind):
        if self.options:
            self.options.data_type(request, kind)

    def tickOptionComputation(self, request, tick_type, attributes, implied_vol, *_):
        if self.options:
            self.options.model_tick(request, tick_type, implied_vol)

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
                session.volatility.clear("Waiting for a complete window after stale depth")
            session.imbalance.view(now, bids, asks)
            session.last_quote = now
            session.callback_ms = callback_ms
            session.status = "ready"
            session.message = "Waiting for two-sided CME depth"
