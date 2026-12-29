# Paper depth session selection

## MODIFIED Requirements

### Requirement: Paper-only connection
In Paper Trading mode, the dashboard SHALL accept an explicit quarterly ES month and require confirmation of a local read-only paper session before opening the socket. It SHALL request one direct CME depth subscription for that contract and SHALL issue only session setup and the approved market-data requests.

#### Scenario: Unknown account mode
- **WHEN** the user selects Paper Trading mode but has not confirmed Paper Trading and Read-Only API for the configured endpoint
- **THEN** the app opens no IBKR connection and explains how to check the settings
- **AND** the socket port alone cannot satisfy the confirmation

#### Scenario: Source status and cleanup
- **WHEN** depth permission is denied, data resets or drops, or the session closes
- **THEN** the app exposes the relevant waiting, stale, unavailable or disconnected state and withholds invalid depth
- **AND** it cancels active subscriptions where possible and disconnects when stopping the session
- **AND** it never switches to replay automatically
