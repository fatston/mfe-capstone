# Price movement versus options IV

## Purpose

Show when recent ES price variation is materially above a short-window estimate based on options implied volatility.

## ADDED Requirements

### Requirement: Compare the same time window
The dashboard SHALL compare variation from fresh five-second ES midpoint observations over five minutes with the start-of-window 3–5-day at-the-money IV scaled to five minutes. It SHALL show the window, both percentage values and the ratio.

#### Scenario: Observed variation exceeds the estimate
- **WHEN** a complete window has realized variation more than 1.25 times the IV-based estimate
- **THEN** the dashboard shows a separate labeled volatility highlight
- **AND** the highlight can be active at the same time as either depth imbalance highlight

#### Scenario: Missing or mismatched data
- **WHEN** a sample or the matching start-of-window IV is missing, invalid or stale, or the contract or source changes
- **THEN** the volatility highlight is off and the dashboard shows a waiting or unavailable reason
