# ES AI decision signal

## Why

The ES dashboard shows the order book. The user wants a decision model to evaluate that book in the context of their current ES position and return a single research signal.

## What Changes

- Evaluate a snapshot of the displayed order book and the user's current net position through the OpenAI Decisions API.
- Return exactly one of Buy, Hold, or Sell for a completed evaluation and show the source, contract, and snapshot time.
- Use a versioned input format that can accommodate additional signals and context later.
- Start with on-demand evaluation against synthetic replay. Follow the project's market-data restrictions when enabling other sources.

## Capabilities

### New Capabilities

- `es-ai-decision-signal` covers read-only Buy, Hold, or Sell signals from an ES depth snapshot and net position.

### Modified Capabilities

None.

## Impact

Add a dashboard panel, a server-side OpenAI Decisions integration, evaluation fixtures, and setup instructions. Replay and IBKR market data can run independently of the model. The user enters their net position in contracts, and the signal has no order execution path.
