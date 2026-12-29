# Price movement versus options IV

## Context

Requires the Chrome dashboard and the matched 3–5-day options IV. The imbalance indicator can be delivered independently.

## Decisions

Every five seconds sample a fresh ES midpoint. For 61 samples covering a full five minutes, take the square root of the sum of the 60 squared log returns. Scale the annual IV observed at the start by the square root of 300 seconds divided by 365 days in seconds. Compare the resulting return scales. Use one amber highlight with text when realized variation is more than 1.25 times the IV-based estimate. Show both values in percent for the five-minute window. The 25% margin is a starting setting for replay review. Short-dated IV reflects a longer interval and the scaling assumes a steady rate of variation, so this is an estimate. Reset sampling on gaps and source or contract changes. Never fill gaps with old prices.

## Verification

Check the calculation against hand-computed returns, quiet and choppy windows, the exact threshold, gaps, invalid denominators, source changes and simultaneous labels.

## Acceptance example

Start the five-minute window with annualized IV at 20%. The five-minute estimate is about 0.0617%. Use 61 valid five-second samples. In the quiet case, keep the midpoint at 6000.125 and expect no highlight. In the choppy case, move once to 6003.625 and back to 6000.125. Keep the other samples flat. Expect about 0.0825% realized variation and the highlight, even though the first and last prices match. Remove a sample and check that the dashboard waits for a complete window. Check the exact 1.25 threshold separately before rounding either value for display.
