# Chrome order-book replay

## Why

The current ES command prints one snapshot. A local Chrome dashboard gives the user a place to follow changes and try the interface before connecting to IBKR.

## What Changes

Build a compact five-level price ladder with size bars, best quotes, spread and midpoint. Add deterministic synthetic replay with pause, resume and restart.

## Capabilities

### New Capabilities

- es-market-dashboard

### Modified Capabilities

None.

## Impact

This is the first change. It provides the browser view and shared snapshot format for the paper feed and later indicators.

This project is for paper trading research only. The dashboard is read-only.
