# es-market-dashboard Specification

## Purpose

See how the ES order book changes over time in Chrome using repeatable synthetic data.

## Requirements

### Requirement: Readable depth ladder
The dashboard SHALL show up to five levels per side, best first, with price, quantity, proportional size bars, spread in ticks and midpoint. Source and contract SHALL remain visible.

#### Scenario: Compare displayed depth
- **WHEN** Chrome displays a valid replay snapshot
- **THEN** the bid and ask sizes share one scale and the best prices, spread and midpoint agree with the fixture
- **AND** labels identify each side without relying on color

### Requirement: Offline replay
The dashboard SHALL start in synthetic replay on loopback and provide pause, resume and restart. Replay SHALL require no IBKR connection or outside service.

#### Scenario: Replay the same sequence
- **WHEN** the user pauses, resumes and then restarts replay
- **THEN** pause freezes the event and simulated clock, resume continues, and restart returns to the same initial book

#### Scenario: Unusable book
- **WHEN** the fixture resets depth or the current book is invalid
- **THEN** the ladder displays the unavailable state until a valid two-sided snapshot resumes
