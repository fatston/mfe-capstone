"use strict";

const byId = (id) => document.getElementById(id);
const controls = [...document.querySelectorAll("[data-action]")];
const stream = new EventSource("/events");
let connected = false;
let playback = "";
let commandPending = false;

function updateControls() {
  for (const button of controls) {
    const action = button.dataset.action;
    button.disabled = !connected || commandPending ||
      (action === "pause" && playback !== "playing") ||
      (action === "resume" && playback !== "paused");
  }
}

function writeText(id, text) {
  const element = byId(id);
  if (element.textContent !== text) {
    element.textContent = text;
  }
}

function renderRows(side, levels, largestSize) {
  if (levels.length === 0) {
    byId(side).replaceChildren();
    return;
  }
  byId(side).replaceChildren(...levels.map(({price, size}) => {
    const row = document.createElement("tr");
    const priceCell = document.createElement("td");
    const sizeCell = document.createElement("td");
    priceCell.className = "price";
    priceCell.textContent = price.toFixed(2);
    sizeCell.className = "quantity";
    sizeCell.textContent = size.toLocaleString("en-US");
    const bar = document.createElement("span");
    bar.className = "size-bar";
    bar.style.width = ((size / largestSize) * 100) + "%";
    bar.setAttribute("aria-hidden", "true");
    sizeCell.append(bar);
    row.append(...(side === "bids" ? [sizeCell, priceCell] : [priceCell, sizeCell]));
    return row;
  }));
}

let lastDepth = "";
let live = false;
let pendingState = null;
let framePending = false;
let acknowledged = null;
const sourceLabels = {
  "ibkr-paper": "IBKR paper · CME",
  "ibkr-regular": "IBKR regular · Read-only · CME",
};

function milliseconds(value) {
  return value == null ? "—" : value.toFixed(1) + " ms";
}

function renderImbalance(state) {
  const indicator = byId("imbalance");
  const side = state?.side ?? "";
  indicator.dataset.side = side;
  const label = {bid: "Bid-heavy", ask: "Ask-heavy"}[side] ?? "Neutral";
  if (state?.value != null) {
    const sign = state.value > 0 ? "+" : "";
    writeText("imbalance", `Depth imbalance · ${label} · ${sign}${(state.value * 100).toFixed(1)}%`);
  } else {
    writeText("imbalance", "Depth imbalance unavailable · " + (state?.reason ?? "Waiting for quotes"));
  }
}

function renderIV(iv) {
  writeText("iv-value", iv?.annual_percent != null ? iv.annual_percent.toFixed(2) + "%" : "—");
  writeText("iv-expiry", iv?.expiry ? `${iv.expiry} · ${iv.days}d` : "—");
  writeText("iv-strike", iv?.strike?.toFixed(2) ?? "—");
  writeText("iv-age", iv?.age_seconds != null ? iv.age_seconds.toFixed(1) + " s" : "—");
  writeText("iv-status", iv ? [iv.source, iv.reason].filter(Boolean).join(" · ") : "Waiting for options data");
}

function renderVolatility(state) {
  writeText("vol-realized", state?.realized_percent != null ? state.realized_percent.toFixed(4) + "%" : "—");
  writeText("vol-expected", state?.expected_percent != null ? state.expected_percent.toFixed(4) + "%" : "—");
  writeText("vol-ratio", state?.ratio != null ? state.ratio.toFixed(2) + "×" : "—");
  byId("vol-status").classList.toggle("volatility-highlight", Boolean(state?.highlight));
  const label = state?.highlight ? "Volatility elevated · Realized variation exceeds the IV estimate by more than 25%" :
    "Realized variation within the alert threshold";
  writeText("vol-status", state?.reason ?? (state ? label : "Waiting for fresh ES midpoints"));
}

function render(state) {
  const {bids, asks, midpoint} = state;
  const sourceLabel = sourceLabels[state.source];
  live = Boolean(sourceLabel);
  const signature = JSON.stringify([bids, asks]);
  if (lastDepth !== signature) {
    const largestSize = Math.max(1, ...[...bids, ...asks].map(({size}) => size));
    renderRows("bids", bids, largestSize);
    renderRows("asks", asks, largestSize);
    lastDepth = signature;
  }
  writeText("contract", state.contract);
  writeText("source", sourceLabel ?? "Synthetic replay");
  writeText("best-bid", bids[0]?.price.toFixed(2) ?? "—");
  writeText("best-ask", asks[0]?.price.toFixed(2) ?? "—");
  const ticks = state.spread_ticks;
  writeText("spread", ticks === null ? "—" : ticks + (ticks === 1 ? " tick" : " ticks"));
  writeText("midpoint", midpoint?.toFixed(3) ?? "—");
  byId("replay-clock").hidden = live;
  controls[0].parentElement.hidden = live;
  byId("paper-timing").hidden = !live;
  writeText("replay-time", live ? "—" : state.replay_seconds.toFixed(1) + " s");
  writeText("quote-age", state.quote_age_seconds === null ? "—" : state.quote_age_seconds.toFixed(1) + " s");
  writeText("book-status", live ? state.message :
    state.status === "unavailable" ? "Depth unavailable · Waiting for bids and asks" :
    ({playing: "Replay running", paused: "Replay paused", finished: "Replay complete"})[state.replay_state]);
  if (live) {
    const timing = state.timing;
    writeText("p50", milliseconds(timing.p50_ms));
    writeText("p95", milliseconds(timing.p95_ms));
    writeText("sample-count", String(timing.sample_count));
    writeText("publication", milliseconds(timing.publication_interval_ms));
  }
  renderImbalance(state.imbalance);
  renderIV(state.iv);
  renderVolatility(state.volatility);
  playback = state.replay_state;
  updateControls();
}

stream.onmessage = ({data}) => {
  connected = true;
  pendingState = JSON.parse(data);
  if (framePending) return;
  framePending = true;
  requestAnimationFrame(() => {
    framePending = false;
    const state = pendingState;
    if (!connected || !state) return;
    render(state);
    if (live && state.status === "ready" && state.sequence !== acknowledged) {
      acknowledged = state.sequence;
      fetch("/frame", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({sequence: state.sequence, frame_ms: performance.timeOrigin + performance.now()}),
      }).catch(() => {});
    }
  });
};

stream.onerror = () => {
  connected = false;
  pendingState = null;
  acknowledged = null;
  lastDepth = "";
  byId("bids").replaceChildren();
  byId("asks").replaceChildren();
  for (const id of ["best-bid", "best-ask", "spread", "midpoint", "replay-time", "quote-age"]) {
    writeText(id, "—");
  }
  for (const id of ["p50", "p95", "sample-count", "publication"]) writeText(id, "—");
  renderImbalance(null);
  renderIV(null);
  renderVolatility(null);
  writeText("book-status", "Dashboard disconnected · Reconnecting");
  updateControls();
};

for (const button of controls) {
  button.addEventListener("click", async () => {
    const errorMessage = byId("control-error");
    commandPending = true;
    updateControls();
    errorMessage.hidden = true;
    try {
      const response = await fetch("/replay/" + button.dataset.action, {method: "POST"});
      if (!response.ok) {
        throw new Error("Replay command failed");
      }
    } catch {
      errorMessage.textContent = "The replay command failed. Try again when the connection returns.";
      errorMessage.hidden = false;
    } finally {
      commandPending = false;
      updateControls();
    }
  });
}
updateControls();
