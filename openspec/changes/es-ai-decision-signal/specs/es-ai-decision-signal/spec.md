# ES AI decision signal

## Purpose

Evaluate an ES order-book snapshot and current net position against a research policy and present one read-only decision signal.

## ADDED Requirements

### Requirement: Position-aware order-book input
On explicit evaluation, the dashboard SHALL capture a valid snapshot of the displayed ES book and the user's entered net position for the same contract. It SHALL include book source, contract, snapshot time, and an input version.

#### Scenario: Book and position are available
- **WHEN** OpenAI evaluation is enabled and the user evaluates a fresh two-sided book from an eligible source with an explicit long, short, or flat position for its contract
- **THEN** the dashboard submits the captured bid and ask levels and signed net contracts to the decision provider for that evaluation

#### Scenario: Stale book or missing position
- **WHEN** the book is invalid or stale, or the user has not entered a position for the selected contract
- **THEN** the dashboard shows why evaluation is unavailable and sends no decision request

### Requirement: One typed research signal
The dashboard SHALL use the OpenAI Decisions API to return exactly one of Buy, Hold, or Sell for a completed evaluation and show the policy and input snapshot used. The evaluation SHALL have no broker account requests or order execution path.

#### Scenario: Valid response
- **WHEN** OpenAI returns one of the three choices for the captured book and position
- **THEN** the dashboard displays that research signal for the captured input
- **AND** Hold represents a completed evaluation that calls for keeping the same exposure

#### Scenario: Evaluation cannot be used
- **WHEN** the provider times out, refuses, returns an invalid choice, or the active contract, source, or position changes during evaluation
- **THEN** the dashboard withholds the result and reports the relevant status

### Requirement: Controlled provider input
The dashboard SHALL restrict external inference to allowlisted fields and market-data sources eligible for external processing. It SHALL keep provider credentials server-side and allow replay and IBKR displays to operate independently of evaluation.

#### Scenario: External provider is disabled or the source is restricted
- **WHEN** the provider is disabled or unconfigured, or the selected feed is restricted from external processing
- **THEN** no snapshot is sent for evaluation and the market-data display remains usable
