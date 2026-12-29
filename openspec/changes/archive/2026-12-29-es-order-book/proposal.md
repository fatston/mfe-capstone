# Proposal

## Why

The current probe checks connectivity and server time. To study ES liquidity we need to see how quoted prices and sizes change at one expiry without placing orders.

## What Changes

- Display one snapshot of up to five bid and ask rows for CME E-mini S&P 500 futures (ES), with quantities, spread in ticks and midpoint.
- Default to clearly labelled synthetic data. Allow a separate read-only IBKR request for one explicit quarterly contract month.
- Withhold invalid books and explain unavailable depth without exposing account data.

## Capabilities

### New Capabilities

- `es-depth` covers position-based reconstruction and display of a single ES book.

### Modified Capabilities

## Impact

Add a Python command with an optional IBKR client dependency. Preserve the clock probe, ping and offline test suite. Live depth requires local authentication and CME depth access. Exclude trading, other instruments, automatic rollover, historical storage, model training and redistribution.
