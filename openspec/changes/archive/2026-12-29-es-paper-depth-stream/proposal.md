# IBKR paper depth and timing

## Why

The dashboard needs an optional IBKR stream and a way to measure how long an update takes to appear after the local app receives it.

## What Changes

Add one continuous CME ES depth subscription through a local read-only paper session. Show feed state and measure local update delay.

## Capabilities

### New Capabilities

- es-paper-depth-stream

### Modified Capabilities

None.

## Impact

Requires the Chrome order-book replay and the existing positional depth book.

This project is for paper trading research only. The dashboard is read-only.
