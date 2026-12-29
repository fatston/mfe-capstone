# IBKR paper depth and timing

## Context

Requires the Chrome order-book replay and the existing positional depth book.

## Decisions

Keep the dashboard and gateway socket on loopback. Require the user to confirm the Paper Trading and Read-Only API settings for each session before connecting. A configured port does not identify account mode. Run the pinned low-level client and process all positional deltas before coalescing browser snapshots. Invalidate data on reset, disconnect or bad updates and require fresh depth on reconnect. Record local callback and browser frame times for displayed updates using a same-host clock reference. Record an elapsed-time distribution with sample count and publish cadence. The local measurement starts after upstream delivery. No orders, account queries, credential capture, live-account mode, or broker-data recording or redistribution. Add the paper-only project policy and paper setup to ES_BOOK.md during implementation. Start with a three-second stale depth threshold. Transport state and quote age can differ when markets are quiet.

## Verification

Use a fake broker for paper confirmation, request scope, reset, timeouts, stale states, cleanup and known timing. Try one authenticated paper-only smoke test if the user confirms the session and has CME depth.

## Acceptance example

Start a fake paper session and deliver three depth updates. Let the browser display the first and third updates 25 ms after their callbacks. Coalesce the second update before display. The timing sample count is two and both percentiles are 25 ms. Show quote age separately and mark exchange-to-callback delay unavailable. Count one sample per displayed sequence, even if Chrome redraws it. Reset the timing sample when the source or connection changes. Ignore samples with invalid clock readings.

For the paper smoke test, record whether the confirmed paper session receives two-sided CME depth. Report callback-to-browser timing for foreground Chrome with sample count and observed publication cadence. If permissions or a paper session are unavailable, record the specific reason.
