"""Matched short-dated ES options and their annualized model IV."""

import asyncio
import math
import sys
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

IV_MAX_AGE = 30
LOOKUP_TIMEOUT = 4
MAX_CONTRACTS = 4096


def cme_date(instant):
    return instant.astimezone(ZoneInfo("America/Chicago")).date()


def cme_today():
    return cme_date(datetime.now(timezone.utc))


def expiration_dates(today):
    return tuple(today + timedelta(days=days) for days in (4, 3, 5))


@dataclass(frozen=True)
class OptionPair:
    expiry: date
    strike: float
    call: object
    put: object


def select_pair(details, future, midpoint, today):
    eligible = expiration_dates(today)
    pairs = {}
    for detail in details:
        contract = detail.contract
        if (detail.underConId != future.conId or contract.secType != "FOP" or
                contract.symbol != "ES" or contract.right not in ("C", "P") or contract.conId <= 0 or
                contract.multiplier != "50" or not math.isfinite(contract.strike) or contract.strike <= 0):
            continue
        try:
            expiry = date.fromisoformat((detail.realExpirationDate or contract.lastTradeDateOrContractMonth)[:8])
        except ValueError:
            continue
        if expiry not in eligible:
            continue
        key = (expiry, contract.strike, contract.tradingClass)
        legs = pairs.setdefault(key, {})
        prior = legs.get(contract.right)
        if prior is None or contract.conId < prior.conId:
            legs[contract.right] = contract
    complete = [key for key, legs in pairs.items() if {"C", "P"} <= legs.keys()]
    if not complete:
        return None
    expiry, strike, trading_class = min(
        complete, key=lambda key: (eligible.index(key[0]), abs(key[1] - midpoint), key[1], key[2]),
    )
    legs = pairs[expiry, strike, trading_class]
    return OptionPair(expiry, strike, legs["C"], legs["P"])


def iv_view(source, *, reason=None, expiry=None, strike=None, days=None, annual=None, age=None):
    return {"source": source, "reason": reason, "expiry": expiry, "strike": strike, "days": days,
            "annual_percent": annual * 100 if annual is not None else None,
            "age_seconds": round(age, 1) if age is not None else None}


def synthetic_iv(elapsed):
    """Use deterministic model-IV legs for the explicit synthetic source."""
    expiry = date(2027, 3, 5).isoformat()
    return iv_view("Synthetic options", expiry=expiry, strike=6000, days=4,
                   annual=(0.19 + 0.21) / 2, age=elapsed % 2)


class PaperOptions:
    """One bounded lookup at a time and at most three streaming subscriptions."""

    def __init__(self, client, instrument, *, clock=time.monotonic, today=cme_today):
        self.client = client
        self.instrument = instrument
        self.clock = clock
        self.today = today
        self.lock = threading.RLock()
        self.next_request = 100
        self.pending = None
        self.requests = {}
        self.values = {}
        self.blocked = {}
        self.pair = None
        self.reason = "Waiting for a fresh ES midpoint"

    def _id(self):
        self.next_request += 1
        return self.next_request

    async def _details(self, contract):
        request = self._id()
        result = asyncio.get_running_loop().create_future()
        self.pending = (request, result, [])
        try:
            self.client.reqContractDetails(request, contract)
            return await asyncio.wait_for(result, LOOKUP_TIMEOUT)
        finally:
            self.pending = None

    def contract_detail(self, request, detail):
        if self.pending and self.pending[0] == request:
            _, result, rows = self.pending
            if result.done():
                return
            if len(rows) >= MAX_CONTRACTS:
                result.set_exception(ValueError("CME contract lookup exceeded its limit"))
                return
            rows.append(detail)

    def details_end(self, request):
        if self.pending and self.pending[0] == request:
            _, result, rows = self.pending
            if not result.done():
                result.set_result(rows)

    async def select(self, midpoint, *, latest_midpoint=None):
        self.close("Looking up matching CME options")
        try:
            today = self.today()
            details = await self._details(self.instrument)
            month = self.instrument.lastTradeDateOrContractMonth
            futures = {
                detail.contract.conId: detail.contract for detail in details
                if detail.contract.conId > 0 and detail.contract.secType == "FUT"
                and detail.contract.symbol == "ES"
                and detail.contract.lastTradeDateOrContractMonth.startswith(month)
            }
            if len(futures) != 1:
                self.close("Could not qualify the exact ES future")
                return
            future = next(iter(futures.values()))
            for expiry in expiration_dates(today):
                query = type(self.instrument)(symbol="ES", secType="FOP", exchange="CME", currency="USD",
                                              multiplier="50", lastTradeDateOrContractMonth=expiry.strftime("%Y%m%d"))
                details = await self._details(query)
                if latest_midpoint is not None:
                    midpoint = latest_midpoint()
                    if midpoint is None:
                        self.close("Waiting for a fresh ES midpoint")
                        return
                pair = select_pair(details, future, midpoint, today)
                if pair is not None:
                    with self.lock:
                        self.pair = pair
                        self.reason = None
                    self._subscribe(future, "future")
                    self._subscribe(pair.call, "call")
                    self._subscribe(pair.put, "put")
                    return
            self.close("No qualified 3–5-day call and put pair on this future")
        except asyncio.CancelledError:
            raise
        except Exception:
            self.close("CME options lookup unavailable. Check contract data access")

    def _subscribe(self, contract, leg):
        request = self._id()
        with self.lock:
            self.requests[request] = leg
        self.client.reqMktData(request, contract, "", False, False, [])

    def error(self, request, code):
        if self.pending and self.pending[0] == request:
            _, result, _ = self.pending
            if not result.done():
                if code == 200:
                    self.details_end(request)
                else:
                    result.set_exception(ValueError("CME contract lookup declined"))
        with self.lock:
            if request in self.requests:
                self.blocked[request] = "Check CME option and underlying permissions"
                self.values.pop(request, None)

    def data_type(self, request, kind):
        with self.lock:
            if request not in self.requests:
                return
            if kind != 1:
                self.blocked[request] = "Option or underlying data is delayed or frozen"
                self.values.pop(request, None)
            else:
                self.blocked.pop(request, None)

    def model_tick(self, request, tick_type, value):
        with self.lock:
            if self.requests.get(request) not in ("call", "put") or tick_type not in (13, 83):
                return
            if tick_type == 83:
                self.data_type(request, 3)
            elif request not in self.blocked:
                if value is not None and math.isfinite(value) and 0 < value < sys.float_info.max / 100:
                    self.values[request] = (value, self.clock())
                else:
                    self.values.pop(request, None)

    def needs_selection(self):
        with self.lock:
            return self.pair is None

    def expire_if_due(self):
        with self.lock:
            expired = self.pair is not None and self.pair.expiry not in expiration_dates(self.today())
        if expired:
            self.close("Option expiry is outside the 3–5-day range")

    def close(self, reason="Paper options stream is stopped"):
        if self.pending and not self.pending[1].done():
            self.pending[1].cancel()
        with self.lock:
            requests = tuple(self.requests)
            self.requests.clear()
            self.values.clear()
            self.blocked.clear()
            self.pair, self.reason = None, reason
        for request in requests:
            try:
                if self.client.isConnected():
                    self.client.cancelMktData(request)
            except Exception:
                continue

    def snapshot(self):
        with self.lock:
            source = "IBKR model IV"
            if self.pair is None:
                return iv_view(source, reason=self.reason)
            pair = self.pair
            days = (pair.expiry - self.today()).days
            fields = {"expiry": pair.expiry.isoformat(), "strike": pair.strike, "days": days}
            if not 3 <= days <= 5:
                return iv_view(source, reason="Option expiry is outside the 3–5-day range", **fields)
            if self.blocked:
                return iv_view(source, reason=next(iter(self.blocked.values())), **fields)
            if len(self.values) != 2:
                return iv_view(source, reason="Waiting for two valid model IV legs", **fields)
            values, times = zip(*self.values.values())
            age = self.clock() - min(times)
            if not 0 <= age <= IV_MAX_AGE:
                return iv_view(source, reason="An option's model IV is stale", age=age, **fields)
            return iv_view(source, annual=sum(values) / 2, age=age, **fields)
