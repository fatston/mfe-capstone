# Read-only ES data from a regular IBKR account

## Why

The dashboard can stream CME data from a paper session. The user wants to use the data subscriptions on the regular IBKR account they sign into in TWS or IB Gateway.

## What Changes

- Add an explicit regular-account market-data mode for a local TWS or IB Gateway session with Read-Only API enabled.
- Verify CME ES depth first, then verify the existing matched options IV using the regular account's data permissions.
- Label the source and preserve the existing paper and synthetic replay entry points.
- Limit requests to session setup, contract qualification, approved market-data subscriptions, and cancellation.

## Capabilities

### New Capabilities

- `es-ibkr-regular-account-data`: Read-only ES depth and matched options IV from a confirmed regular IBKR session.

### Modified Capabilities

- `es-paper-depth-stream`: Apply the paper confirmation requirement specifically to Paper Trading mode.

## Impact

Update dashboard startup, broker source routing, browser labels, setup instructions, and offline acceptance coverage. The authenticated check depends on the user's configured socket, confirmed session settings, and CME API data permissions.
