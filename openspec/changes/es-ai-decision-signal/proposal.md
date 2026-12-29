# ES AI decision signal

## Why

The ES dashboard shows market data and indicators. A text-to-label feature would let the user test how a lightweight model turns a written ES setup into a consistent research signal.

## What Changes

- Add an on-demand input in Chrome for a short ES observation or research scenario.
- Return exactly one of Buy, Sell, or Hold for a completed evaluation and show which preset research policy was applied.
- Run inference locally and verify the feature with synthetic and manually supplied examples.
- Keep the signal read-only and provide an unavailable status when the model fails.

## Capabilities

### New Capabilities

- `es-ai-decision-signal` covers local classification of ES setup text into Buy, Sell, or Hold.

### Modified Capabilities

None.

## Impact

Add a dashboard panel, a local model integration, an evaluation fixture, and setup instructions. Replay and IBKR market data can run independently of the model. This change covers research signals from submitted text and excludes broker order execution.
