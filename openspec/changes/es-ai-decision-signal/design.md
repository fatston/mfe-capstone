# ES text-to-decision design

## Context

The browser dashboard already runs on loopback and supports synthetic replay independently of IBKR. The decision panel adds a manual text evaluation that can be exercised without an IBKR connection.

## Decision engine options

| Option | How it works | When it fits |
| --- | --- | --- |
| Zero-shot text classifier | Scores the text against predefined descriptions for Buy, Sell, and Hold | The text already expresses a directional view and there are no labeled training examples |
| Small local language model with structured output | Applies a supplied policy to the text and returns an enumerated decision | The text contains observations that need to be interpreted under a rule |
| Trained text classifier | Fits a linear classifier to text features and user-labeled decisions | There is a representative set of examples and low inference cost is the priority |

Start with the small local language model. Pass only the submitted text and a separately configured, versioned research policy. Use a local inference runtime with schema-constrained output, such as Ollama. Pin the chosen model after checking its footprint and latency on the target machine. Validate the enum in the dashboard before displaying it. Choose Hold for insufficient or conflicting facts and display a distinct unavailable state for a request or schema failure.

## Evaluation

Define the Buy, Sell, and Hold conditions with the user before evaluating model quality. Use labeled fixtures with direct, paraphrased, conflicting, incomplete, and unrelated input. Report agreement by label and local response time. Fixtures validate policy behavior without implying trading performance.

The first version evaluates text only, on demand. It has no tools, order execution, automatic market-data input, position management, or stored prompts. Local inference can be disabled independently of replay and IBKR feeds.
