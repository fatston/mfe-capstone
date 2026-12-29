# Price movement versus options IV

## Why

The desired alert is about actual price variation exceeding what options implied. An IV spike measures a change in expectations. A single price jump is useful to see but can miss a choppy interval that ends near where it started.

## What Changes

Compare the last five minutes of ES midpoint movement with a five-minute estimate based on the short-dated options IV at the start of the window. Show a separate volatility highlight with both values.

## Capabilities

### New Capabilities

- es-volatility-comparison

### Modified Capabilities

None.

## Impact

Requires the Chrome dashboard and the matched 3–5-day options IV. The imbalance indicator can be delivered independently.

This project is for paper trading research only. The dashboard is read-only.
