"""Local Chrome dashboard for synthetic or confirmed read-only IBKR ES depth."""

import argparse
import asyncio
import json
import logging
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from es_book import ASK, BID, INSERT, ROWS, UPDATE, Book
from es_imbalance import Imbalance
from es_options import synthetic_iv
from es_paper_depth import PUBLISH_SECONDS, STALE_SECONDS, IBKRDepth, validate_broker_settings
from es_volatility import SAMPLE_SECONDS, VolatilityWindow

HOST = "127.0.0.1"
CONTRACT = "ES 202703"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/dashboard.css": ("dashboard.css", "text/css"),
    "/dashboard.js": ("dashboard.js", "text/javascript"),
}


def fixture_events():
    events = []
    for position in range(ROWS):
        events.append((0, "depth", (position, INSERT, BID, 6000 - position / 4, 12 + position * 4)))
        events.append((0, "depth", (position, INSERT, ASK, 6000.25 + position / 4, 12 + position * 3)))
    events.extend([
        (1, "depth", (0, UPDATE, BID, 6000, 100)),
        (1.5, "depth", (0, UPDATE, BID, 6000, 12)),
        (2, "depth", (0, UPDATE, BID, 6000, 100)),
        (4, "depth", (0, UPDATE, BID, 6000, 24)),
        (6, "depth", (0, UPDATE, ASK, 6000.25, 130)),
        (8, "depth", (0, UPDATE, ASK, 6000.25, 30)),
        (12, "reset", ()),
    ])
    for position in range(ROWS):
        events.append((14, "depth", (position, INSERT, BID, 6000.25 - position / 4, 10 + position * 2)))
    for position in range(ROWS):
        events.append((16, "depth", (position, INSERT, ASK, 6000.50 + position / 4, 13 + position * 3)))
    events.append((20, "depth", (0, UPDATE, ASK, 6000.50, 18)))
    reverse_rows = range(ROWS - 1, -1, -1)
    for when in range(22, 331, 2):
        shift = 3.5 if 210 <= when < 215 else 0
        bid_size = 140 if when >= 318 else 10
        if when in (210, 216):
            # Move the two sides in order so every intermediate book preserves
            # the price ordering and does not cross during the synthetic move.
            sides = ((ASK, reverse_rows), (BID, range(ROWS))) if shift else (
                (BID, reverse_rows), (ASK, range(ROWS)),
            )
            for side, positions in sides:
                for row in positions:
                    price = 6000.25 - row / 4 if side == BID else 6000.50 + row / 4
                    size = 10 + row * 2 if side == BID else 18 if row == 0 else 13 + row * 3
                    events.append((when, "depth", (row, UPDATE, side, price + shift, size)))
        else:
            events.append((when, "depth", (0, UPDATE, BID, 6000.25 + shift, bid_size)))
    return events


class Replay:
    """Apply all fixture events up to the current simulated time."""

    def __init__(self, *, clock=time.monotonic, events=None):
        self.clock = clock
        self.events = tuple(fixture_events() if events is None else events)
        self.lock = threading.Lock()
        self.sequence = 0
        self.previous = None
        self._restart(self.clock())

    def _restart(self, now):
        self.book = Book()
        self.imbalance = Imbalance()
        self.volatility = VolatilityWindow()
        self.next_sample = 0
        self.started = now
        self.offset = 0.0
        self.paused = False
        self.next_event = 0
        self.last_quote_time = None

    def _elapsed(self, now):
        if self.paused:
            return self.offset
        end = self.events[-1][0] if self.events else 0.0
        return min(end, self.offset + now - self.started)

    def control(self, action):
        with self.lock:
            now = self.clock()
            if action == "restart":
                self._restart(now)
            elif action == "pause" and not self.paused:
                self.offset = self._elapsed(now)
                self.paused = True
            elif action == "resume" and self.paused:
                self.started = now
                self.paused = False

    def _levels(self):
        try:
            return self.book.levels()
        except ValueError:
            return [], [], None

    def _sample_until(self, through):
        while self.next_sample <= through:
            when = self.next_sample
            self.next_sample += SAMPLE_SECONDS
            bids, asks, _ = self._levels()
            midpoint = None
            if bids and self.last_quote_time is not None and when - self.last_quote_time < STALE_SECONDS:
                midpoint = (bids[0][0] + asks[0][0]) / 8
            self.volatility.observe(when, "synthetic", CONTRACT, midpoint,
                                    synthetic_iv(when)["annual_percent"] / 100)

    def snapshot(self):
        with self.lock:
            elapsed = self._elapsed(self.clock())
            while self.next_event < len(self.events):
                when, kind, fields = self.events[self.next_event]
                if when > elapsed:
                    break
                # A sample on an event boundary sees all deltas at that time.
                self._sample_until(math.nextafter(when, -math.inf))
                self.next_event += 1
                if kind == "reset":
                    self.book = Book()
                    self.last_quote_time = None
                    self.volatility.clear("Waiting for depth after reset")
                else:
                    if self.last_quote_time is not None and when - self.last_quote_time >= STALE_SECONDS:
                        self.imbalance = Imbalance()
                        self.volatility.clear("Waiting for a complete window after stale depth")
                    try:
                        self.book.apply(*fields)
                    except (TypeError, ValueError, OverflowError):
                        self.book = Book()
                        self.last_quote_time = None
                        self.volatility.clear("Waiting for valid depth")
                    else:
                        self.last_quote_time = when
                bids, asks, _ = self._levels()
                self.imbalance.view(when, bids, asks)

            self._sample_until(elapsed)
            bids, asks, spread = self._levels()

            finished = self.next_event == len(self.events)
            quote_age = elapsed - self.last_quote_time if bids else None
            if not bids or quote_age >= STALE_SECONDS:
                self.volatility.clear("Waiting for fresh ES midpoints")
            imbalance = self.imbalance.view(
                elapsed, bids, asks,
                unavailable="Depth is stale" if quote_age is not None and quote_age >= STALE_SECONDS else None,
            )
            state = {
                "source": "synthetic",
                "contract": CONTRACT,
                "status": "ready" if bids else "unavailable",
                "replay_state": "finished" if finished else "paused" if self.paused else "playing",
                "replay_seconds": round(elapsed, 2),
                "quote_age_seconds": round(quote_age, 2) if quote_age is not None else None,
                "bids": [{"price": price / 4, "size": size} for price, size in bids],
                "asks": [{"price": price / 4, "size": size} for price, size in asks],
                "spread_ticks": spread,
                "midpoint": (bids[0][0] + asks[0][0]) / 8 if bids else None,
                "imbalance": imbalance,
                "iv": synthetic_iv(elapsed),
                "volatility": self.volatility.result,
            }
            if state != self.previous:
                self.previous = state
                self.sequence += 1
            return {"sequence": self.sequence, **state}


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, replay, port):
        self.replay = replay
        self.closed = threading.Event()
        self.assets = Path(__file__).resolve().parent / "dashboard"
        super().__init__((HOST, port), DashboardHandler)

    def server_close(self):
        self.closed.set()
        super().server_close()


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _local_request(self):
        port = self.server.server_address[1]
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if host not in (f"{HOST}:{port}", f"localhost:{port}") or origin not in (None, f"http://{host}"):
            self.send_error(403)
            return False
        return True

    def do_GET(self):
        if not self._local_request():
            return
        if self.path == "/events":
            self._stream()
            return
        asset = ASSETS.get(self.path)
        if asset is None:
            self.send_error(404)
            return
        filename, content_type = asset
        body = (self.server.assets / filename).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if not self._local_request():
            return
        if self.path == "/frame" and isinstance(self.server.replay, IBKRDepth):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 1 <= length <= 256 or self.headers.get("Content-Type") != "application/json":
                    raise ValueError
                report = json.loads(self.rfile.read(length))
                sequence, frame_ms = report["sequence"], report["frame_ms"]
                if type(sequence) is not int or type(frame_ms) not in (int, float):
                    raise ValueError
                self.server.replay.acknowledge_frame(sequence, frame_ms=frame_ms)
            except (KeyError, TypeError, ValueError, OverflowError):
                self.send_error(400)
                return
        elif (isinstance(self.server.replay, Replay) and
              self.path in ("/replay/pause", "/replay/resume", "/replay/restart")):
            self.server.replay.control(self.path.rsplit("/", 1)[1])
        else:
            self.send_error(404)
            return
        self.send_response(204)
        self.end_headers()

    def _stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        cursor = None
        keep_alive = time.monotonic()
        try:
            while not self.server.closed.is_set():
                state = self.server.replay.snapshot()
                sequence = state["sequence"]
                now = time.monotonic()
                if state != cursor:
                    self.wfile.write(f"id: {sequence}\ndata: {json.dumps(state)}\n\n".encode())
                    cursor = state
                    keep_alive = now
                elif now - keep_alive >= 10:
                    self.wfile.write(b": keep-alive\n\n")
                    keep_alive = now
                self.server.closed.wait(PUBLISH_SECONDS)
        except (ConnectionError, TimeoutError):
            return


def create_server(replay=None, *, port=8765):
    return DashboardServer(Replay() if replay is None else replay, port)


async def serve_ibkr(args, *, mode, month, broker_port):
    feed = IBKRDepth(mode=mode, with_options=True)
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with create_server(feed, port=args.port) as server:
            await feed.start(month, broker_port, paper_confirmed=args.confirm_paper,
                             regular_confirmed=args.confirm_regular, read_only_confirmed=args.confirm_read_only)
            print(f"Chrome dashboard: http://{HOST}:{server.server_address[1]}", flush=True)
            try:
                await asyncio.to_thread(server.serve_forever)
            finally:
                server.shutdown()
                await feed.stop()
    finally:
        logging.disable(previous)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="Local HTTP port (default 8765)")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--paper", metavar="YYYYMM", help="Stream one CME ES contract from IBKR paper")
    source.add_argument("--regular", metavar="YYYYMM", help="Stream one CME ES contract from a regular IBKR session")
    parser.add_argument("--ibkr-port", type=int, help="Configured local IBKR API port (paper default 7497)")
    parser.add_argument("--confirm-paper", action="store_true", help="Confirm Paper Trading in TWS or Gateway")
    parser.add_argument("--confirm-regular", action="store_true", help="Confirm the regular login in TWS or Gateway")
    parser.add_argument("--confirm-read-only", action="store_true", help="Confirm Read-Only API is enabled")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535.")
    if args.paper is not None or args.regular is not None:
        mode = "paper" if args.paper is not None else "regular"
        month = args.paper if mode == "paper" else args.regular
        broker_port = args.ibkr_port
        if mode == "paper" and broker_port is None:
            broker_port = 7497
        try:
            validate_broker_settings(mode, month, broker_port, paper_confirmed=args.confirm_paper,
                                     regular_confirmed=args.confirm_regular, read_only_confirmed=args.confirm_read_only)
            asyncio.run(serve_ibkr(args, mode=mode, month=month, broker_port=broker_port))
        except ValueError as error:
            parser.error(str(error))
        except KeyboardInterrupt:
            pass
        return
    if args.confirm_regular or args.confirm_paper or args.confirm_read_only:
        parser.error("Select --regular or --paper when confirming an IBKR session.")
    with create_server(port=args.port) as server:
        print(f"Chrome dashboard: http://{HOST}:{server.server_address[1]}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
