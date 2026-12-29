# es-depth Specification

## Purpose

Show the available bids and asks for one E-mini S&P 500 futures expiry so researchers can inspect displayed liquidity safely.

## Requirements

### Requirement: Offline snapshot
The default command SHALL display five synthetic bid and ask rows with prices, contract quantities, spread in ticks and midpoint without network access.

#### Scenario: One tick spread
- **WHEN** the user runs the default demo
- **THEN** the output labels the book synthetic and shows best bid 6000.00, best ask 6000.25, spread 1 tick and midpoint 6000.125

### Requirement: Reconstruct depth
The book SHALL apply positional inserts, replacements and deletions independently on each side and display up to five rows per side, best first.

#### Scenario: Shift and replace
- **WHEN** a new best bid arrives, the second bid changes size and the first bid is deleted
- **THEN** the updated second bid becomes best and asks remain unchanged

#### Scenario: Reset
- **WHEN** IBKR sends a depth reset (317)
- **THEN** both sides clear and only subsequent updates can appear

#### Scenario: Invalid data
- **WHEN** an impossible position, off-tick price or invalid quantity arrives, or the final book is one-sided, unsorted, locked or crossed
- **THEN** the command fails without displaying a snapshot

### Requirement: Read-only local depth
IBKR mode SHALL require an explicit quarterly ES month, use only loopback and request only CME depth for that expiry after session setup. It MUST never place orders, request account details, or collect or log credentials or sensitive identifiers.

#### Scenario: Select one contract
- **WHEN** the user selects IBKR mode with a valid quarterly YYYYMM
- **THEN** one five-row ES depth subscription is opened and any displayed snapshot identifies its source and month

#### Scenario: Invalid month
- **WHEN** the specified month is missing in IBKR mode or is outside March, June, September and December
- **THEN** the request is rejected before connecting

#### Scenario: End of session
- **WHEN** the snapshot completes, access is denied, the connection drops or the deadline expires
- **THEN** the client cancels any active subscription when connected and disconnects
- **AND** failures exit nonzero with a sanitized diagnostic and no fallback to synthetic prices
