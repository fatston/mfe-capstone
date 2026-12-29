# Regular-account IBKR market data

## Purpose

Display entitled real-time CME ES depth and its matching short-dated options IV from a regular IBKR session with Read-Only API enabled.

## ADDED Requirements

### Requirement: Explicit read-only regular-account connection
The dashboard SHALL require explicit regular-account mode, a quarterly ES delivery month, a configured local API port and per-session confirmation of a regular IBKR login with Read-Only API enabled. The broker connection SHALL use loopback.

#### Scenario: Missing or invalid settings
- **WHEN** mode or Read-Only API confirmation is missing, the delivery month is invalid, or the broker port is missing or invalid
- **THEN** the dashboard opens no broker connection for the regular-account request and explains how to correct the settings
- **AND** the port alone cannot confirm the account mode

### Requirement: Market-data requests only
The dashboard SHALL restrict outbound requests to session setup, contract qualification, approved ES market-data subscriptions and their cancellation. It MUST NOT request account data, submit orders, collect credentials or expose account identifiers.

#### Scenario: End the session
- **WHEN** the user stops the dashboard or the feed connection ends
- **THEN** the dashboard cancels its subscriptions where connected and closes the broker socket

### Requirement: Real-time depth with visible source
The dashboard SHALL request five levels from one direct CME depth subscription for the specified ES future. It SHALL label the regular-account source and show local display timing and quote age when available.

#### Scenario: First valid quote
- **WHEN** the confirmed session delivers a valid real-time two-sided book
- **THEN** Chrome shows bids, asks, spread and midpoint for the selected future under the regular-account source label

#### Scenario: Depth is unusable
- **WHEN** the connection fails, depth permission is denied, depth resets, or quotes go stale
- **THEN** Chrome withholds invalid depth and shows the relevant waiting, stale, unavailable or disconnected state
- **AND** the dashboard never substitutes replay data

### Requirement: Matched options IV in regular-account mode
The dashboard SHALL apply the existing 3–5 CME calendar day option selection and model IV rules to the exact underlying displayed in regular-account mode. Lack of eligible or entitled options SHALL leave the depth stream usable.

#### Scenario: Entitled or missing option quotes
- **WHEN** both matched option legs supply fresh real-time IBKR model IV
- **THEN** the dashboard displays their mean annualized IV with source, expiry, strike and age
- **AND** if a leg later becomes unavailable, delayed or stale, the combined IV clears with a reason while valid depth stays visible
