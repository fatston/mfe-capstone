# ES order-book decision design

## Context

The loopback dashboard already publishes a structured depth snapshot with source, contract, prices, sizes, and quote age. Its market-data connection does not request IBKR positions. The decision panel takes a net position entered by the user for the displayed contract.

## Decisions

- Use OpenAI's `POST /v1/decisions` with `gpt-6-luna` and one `choice` question. The choices are `BUY`, `HOLD`, and `SELL`. Buy indicates a direction to increase net contracts, Sell to decrease net contracts, and Hold to keep the same exposure. Quantity and execution are outside this change.
- Capture and validate the book and position when the user selects Evaluate. The versioned JSON carries the source, contract, timestamp, quote age, up to five prices and sizes on each side, spread, midpoint, and signed net contracts for that contract. Positive is long, negative is short, and an explicit zero is flat. Changing the contract requires confirming its position. Add future inputs through explicit schema fields and corresponding evaluation fixtures.
- Send the allowlisted snapshot and a versioned decision policy from the server. Keep API credentials server-side. Synthetic replay is the first enabled source. Apply the existing market-data permissions and project restrictions before forwarding any other feed. Keep personal identifiers, account details, and raw broker messages out of requests.
- Evaluate once per user action, independently of the feed's update cadence. Freeze the input for the request and show its timestamp. If the contract, source, or position changes before the response, discard that response. Keep request timeout, stale book, missing position, model refusal, and invalid output distinct from a completed Hold signal.

[OpenAI Decisions API guide](https://developers.openai.com/api/docs/guides/decisions)

## Evaluation

Define the decision horizon and Buy, Hold, and Sell conditions before assessing signal quality. Include long, flat, and short positions and test how the same snapshot behaves across position values. Cover stale and invalid inputs, conflicting evidence, and provider failures. Report agreement by label, end-to-end latency, and billed input tokens on synthetic requests. Evaluate market outcomes separately using data authorized for that purpose.
