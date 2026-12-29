# 3–5-day options implied volatility

## Purpose

Give the dashboard a short-dated options implied volatility reference tied to the exact ES future in the ladder.

## ADDED Requirements

### Requirement: Match option and future
The dashboard SHALL select a qualified call and put on the displayed ES future, at one shared strike closest to the futures midpoint at selection, with a shared expiration 3–5 CME calendar days away. It SHALL show the actual expiry, strike and days to expiry.

#### Scenario: Resolve more than one candidate
- **WHEN** several eligible pairs exist
- **THEN** the expiry closest to four calendar days is picked first, using the earlier expiry on ties, and the closest strike is picked with the lower strike on ties
- **AND** options on a different future are excluded

### Requirement: Labeled annualized IV
The dashboard SHALL display the mean of the two fresh IBKR model implied volatilities as an annualized percentage, with source and age. It SHALL show an unavailable reason if the pair is missing, permissions are denied, or either value is missing, delayed, stale or invalid.

#### Scenario: One fresh leg
- **WHEN** the call reports usable model IV and the put does not
- **THEN** the combined IV stays unavailable without substituting an unrelated or synthetic value in IBKR mode
