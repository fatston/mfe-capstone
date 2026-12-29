# Design

## Context

The Python 3.11 clock probe deliberately limits its wire messages to session setup and time. See proposal.md for the separate depth use case.

## Goals / Non-Goals

Keep the demo deterministic and usable without a broker SDK. Preserve the existing probe and avoid any trading or account synchronization path.

## Decisions

- Use a separate command and a shared positional book for synthetic and IBKR updates. A price-keyed map loses the row shifts after insertions and deletions.
- Represent ES prices as integer quarter-point ticks. Preserve half-tick midpoints when rendering. Validate the final snapshot after processing updates because the two sides arrive independently.
- Use an optional low-level IBKR client such as ib_async with explicit CME ES selection. Avoid automatic portfolio synchronization and keep broker text out of diagnostics. Bound connection and observation to five seconds each and clean up on every exit.
- Select the expiry manually. Automatic selection could mix contracts around rollover.

## Risks / Trade-offs

- Incomplete or unavailable depth → Report missing access or unusable data. A valid snapshot describes only displayed liquidity.
- Protocol changes → Pin the optional dependency and test with simulated callbacks. Keep authenticated verification separate from offline tests.
- Licensing limits → Keep received data in memory and use synthetic fixtures exclusively for tests and shared examples.

## Migration Plan

Add an opt-in command with no data migration. Removing it and its optional dependency leaves the clock probe intact.
