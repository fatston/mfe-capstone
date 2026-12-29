"""Local Chrome dashboard for synthetic or confirmed IBKR paper ES depth."""

import argparse
import asyncio
import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from es_book import ASK, BID, INSERT, ROWS, UPDATE, Book
from es_imbalance import Imbalance
from es_options import synthetic_iv
from es_paper_depth import PUBLISH_SECONDS, STALE_SECONDS, PaperDepth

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

    def snapshot(self):
        with self.lock:
            elapsed = self._elapsed(self.clock())
            while self.next_event < len(self.events):
                when, kind, fields = self.events[self.next_event]
                if when > elapsed:
                    break
                self.next_event += 1
                if kind == "reset":
                    self.book = Book()
                    self.last_quote_time = None
                else:
                    if self.last_quote_time is not None and when - self.last_quote_time >= STALE_SECONDS:
                        self.imbalance = Imbalance()
                    try:
                        self.book.apply(*fields)
                    except (TypeError, ValueError, OverflowError):
                        self.book = Book()
                        self.last_quote_time = None
                    else:
                        self.last_quote_time = when
                try:
                    bids, asks, _ = self.book.levels()
                except ValueError:
                    bids, asks = [], []
                self.imbalance.view(when, bids, asks)

            try:
                bids, asks, spread = self.book.levels()
            except ValueError:
                bids, asks, spread = [], [], None

            finished = self.next_event == len(self.events)
            quote_age = elapsed - self.last_quote_time if bids else None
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
        if self.path == "/frame" and isinstance(self.server.replay, PaperDepth):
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


async def serve_paper(args):
    paper = PaperDepth(with_options=True)
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with create_server(paper, port=args.port) as server:
            await paper.start(args.paper, args.ibkr_port, paper_confirmed=args.confirm_paper,
                              read_only_confirmed=args.confirm_read_only)
            print(f"Chrome dashboard: http://{HOST}:{server.server_address[1]}", flush=True)
            try:
                await asyncio.to_thread(server.serve_forever)
            finally:
                server.shutdown()
                await paper.stop()
    finally:
        logging.disable(previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="Local HTTP port (default 8765)")
    parser.add_argument("--paper", metavar="YYYYMM", help="Stream one CME ES contract from IBKR paper")
    parser.add_argument("--ibkr-port", type=int, default=7497, help="Local IBKR API port (default 7497)")
    parser.add_argument("--confirm-paper", action="store_true", help="Confirm Paper Trading in TWS or Gateway")
    parser.add_argument("--confirm-read-only", action="store_true", help="Confirm Read-Only API is enabled")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535.")
    if args.paper is not None:
        try:
            asyncio.run(serve_paper(args))
        except ValueError as error:
            parser.error(str(error))
        except KeyboardInterrupt:
            pass
        return
    with create_server(port=args.port) as server:
        print(f"Chrome dashboard: http://{HOST}:{server.server_address[1]}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
