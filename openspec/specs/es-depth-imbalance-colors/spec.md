# es-depth-imbalance-colors Specification

## Purpose

Help the user spot a persistent difference in displayed bid and ask sizes near the current ES price.

## Requirements

### Requirement: Persistent imbalance
The dashboard SHALL compute (bid size minus ask size) divided by total size using equal numbers of near levels on each side, up to five and at least three. It SHALL highlight the heavier side when the signed value stays at or beyond plus or minus 0.30 for one second of active source time.

#### Scenario: Brief then sustained imbalance
- **WHEN** replay shows a brief threshold crossing followed by a full second above the threshold
- **THEN** the first crossing stays neutral and the sustained crossing shows the heavier side and the numeric imbalance
- **AND** paused replay does not advance the timer

#### Scenario: Stale or shallow book
- **WHEN** depth becomes stale or fewer than three valid levels remain on either side
- **THEN** the highlight clears and the dashboard explains why the imbalance is unavailable
