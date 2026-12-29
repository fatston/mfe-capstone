"""Five-row ES depth snapshot. Offline by default. Python 3.11+."""

import argparse
import asyncio
import logging
import math
import re
from itertools import zip_longest
from types import SimpleNamespace

ROWS = 5
ASK, BID = 0, 1
INSERT, UPDATE, DELETE = 0, 1, 2
REQUEST = 1


class Book:
    """Maintain IBKR's positional rows, with prices in integer ES ticks."""

    def __init__(self):
        self.asks = []
        self.bids = []

    def apply(self, position, operation, side, price, size):
        if side not in (ASK, BID) or operation not in (INSERT, UPDATE, DELETE):
            raise ValueError
        rows = self.bids if side == BID else self.asks
        if not isinstance(position, int) or not 0 <= position <= len(rows):
            raise ValueError
        if position >= ROWS and operation != DELETE:
            raise ValueError
        if operation != INSERT and position == len(rows):
            raise ValueError
        if operation == DELETE:
            rows.pop(position)
            return
        if not (math.isfinite(price) and price > 0 and (price * 4) % 1 == 0
                and math.isfinite(size) and size > 0 and size % 1 == 0):
            raise ValueError
        row = (int(price * 4), int(size))
        if operation == INSERT:
            rows.insert(position, row)
            del rows[ROWS + 1:]  # Allow a trailing delete after a full-book insert.
        else:
            rows[position] = row

    def levels(self):
        bids, asks = self.bids[:ROWS], self.asks[:ROWS]
        if not bids or not asks:
            raise ValueError("Missing depth on one or both sides.")
        for rows, direction in [(bids, -1), (asks, 1)]:
            if any((b[0] - a[0]) * direction < 0 for a, b in zip(rows, rows[1:])):
                raise ValueError("Unsorted book.")
        spread = asks[0][0] - bids[0][0]
        if spread <= 0:
            raise ValueError("Locked or crossed book.")
        return bids, asks, spread

    def snapshot(self):
        bids, asks, spread = self.levels()
        lines = [" Bid qty       Bid  |       Ask   Ask qty"]
        for bid, ask in zip_longest(bids, asks):
            left = f"{bid[1]:8} {bid[0]/4:9.2f}" if bid else " " * 18
            right = f"{ask[0]/4:9.2f} {ask[1]:9}" if ask else ""
            lines.append(f"{left}  | {right}")
        unit = "tick" if spread == 1 else "ticks"
        midpoint = (asks[0][0] + bids[0][0]) / 8
        lines.append(f"Spread {spread} {unit}   Midpoint {midpoint:.3f}")
        return "\n".join(lines)


def demo():
    book = Book()
    for i in range(ROWS):
        book.apply(i, INSERT, BID, 6000 - i / 4, 12 + i * 3)
        book.apply(i, INSERT, ASK, 6000.25 + i / 4, 9 + i * 4)
    book.apply(0, UPDATE, BID, 6000, 17)
    return book


class Depth:
    """Minimal low-level ib_async callbacks. Ignore unsolicited identifiers."""

    accounts = ()  # Client needs a truthy readiness marker after managedAccounts.

    def __init__(self):
        self.book = Book()
        self.failure = None
        self.stop = asyncio.Event()

    def managedAccounts(self, _):
        self.accounts = ("ready",)

    def connectAck(self):
        pass

    def nextValidId(self, _):
        pass

    def connectionClosed(self):
        self.stop.set()

    def error(self, request, code, *_):
        if code == 317 and request in (-1, REQUEST):
            self.book = Book()
        elif request == REQUEST or code in (1100, 1101, 1300, 2103, 316):
            self.failure = "IBKR rejected or interrupted depth. Check CME access and expiry."
            self.stop.set()

    def updateMktDepth(self, request, *fields):
        if request == REQUEST:
            try:
                self.book.apply(*fields)
            except (TypeError, ValueError, OverflowError):
                self.failure = "Invalid depth update. Start a fresh subscription."
                self.stop.set()

    def updateMktDepthL2(self, request, position, maker, operation, side, price, size, smart):
        self.updateMktDepth(request, position, operation, side, price, size)


class DepthError(Exception):
    """Safe diagnostics generated locally, never from raw broker text."""


async def read_depth(month, port, client_factory, seconds):
    feed = Depth()
    fields = dict(symbol="ES", secType="FUT", exchange="CME", currency="USD",
                  multiplier="50", lastTradeDateOrContractMonth=month)
    if client_factory is None:
        from ib_async import Contract
        from ib_async.client import Client

        client_factory = Client
        contract = Contract(**fields)
    else:
        # Offline clients consume the same contract fields without the SDK.
        contract = SimpleNamespace(**fields)

    client = client_factory(feed)
    subscribed = False
    try:
        async with asyncio.timeout(5):
            await client.connectAsync("127.0.0.1", port, clientId=72, timeout=5)
        if not client.isConnected() or feed.stop.is_set():
            raise ConnectionError
        client.reqMktDepth(REQUEST, contract, ROWS, False, [])
        subscribed = True
        try:
            await asyncio.wait_for(feed.stop.wait(), seconds)
        except TimeoutError:
            if not feed.stop.is_set() and client.isConnected():
                return feed.book.snapshot()
        raise DepthError(feed.failure or "IBKR disconnected before the snapshot.")
    finally:
        try:
            if subscribed and client.isConnected():
                client.cancelMktDepth(REQUEST, False)
        finally:
            client.disconnect()


def main(argv=None, *, client_factory=None, seconds=5):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ibkr", metavar="YYYYMM", help="CME ES quarterly delivery month")
    parser.add_argument("--port", type=int, default=7497, help="local API port (default 7497)")
    args = parser.parse_args(argv)
    if args.ibkr is None:
        print("ES | SYNTHETIC DEMO")
        print(demo().snapshot())
        return 0
    if not re.fullmatch(r"20[0-9]{2}(03|06|09|12)", args.ibkr) or not 1 <= args.port <= 65535:
        parser.error("Use a quarterly ES month and valid local port.")

    # Suppress library diagnostics while handling unsolicited broker messages.
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        result = asyncio.run(read_depth(args.ibkr, args.port, client_factory, seconds))
    except DepthError as error:
        print(error)
        return 1
    except ImportError:
        print("Install requirements-depth.txt in your virtual environment.")
        return 1
    except TimeoutError:
        print("Local IBKR connection timed out.")
        return 1
    except Exception:
        # Raw exception text can contain broker-supplied identifiers.
        print("No valid ES book. Check local TWS/Gateway, CME Level 2 and contract month.")
        return 1
    finally:
        logging.disable(previous)
    print("ES", args.ibkr, "| IBKR")
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
