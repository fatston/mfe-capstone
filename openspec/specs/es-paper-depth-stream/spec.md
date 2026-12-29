# es-paper-depth-stream Specification

## Purpose

Display available real-time CME ES depth from an explicitly confirmed IBKR paper session and report local timing.

## Requirements

### Requirement: Paper-only connection
The dashboard SHALL accept an explicit quarterly ES month and SHALL require confirmation of a local read-only paper session before opening the socket. It SHALL request one direct CME depth subscription for that contract and SHALL issue only session setup and the approved market-data requests.

#### Scenario: Unknown account mode
- **WHEN** the user has not confirmed Paper Trading and Read-Only API for the configured endpoint
- **THEN** the app opens no IBKR connection and explains how to check the settings
- **AND** the socket port alone cannot satisfy the confirmation

#### Scenario: Source status and cleanup
- **WHEN** depth permission is denied, data resets or drops, or the session closes
- **THEN** the app exposes the relevant waiting, stale, unavailable or disconnected state and withholds invalid depth
- **AND** it cancels active subscriptions where possible and disconnects when stopping the session
- **AND** it never switches to replay automatically

### Requirement: Local display delay
The dashboard SHALL report callback-to-browser-frame p50 and p95 and sample count for displayed updates. It SHALL show time since the last usable quote separately and SHALL identify upstream exchange-to-callback delay as unavailable without a trustworthy source timestamp.

#### Scenario: Test the timing boundaries
- **WHEN** an update has known callback and frame times in a benchmark
- **THEN** the recorded delay agrees with their difference within the benchmark clock tolerance
- **AND** dropped or coalesced events are excluded from displayed-update timing
