# Depth imbalance colors

## Context

Requires the Chrome ladder and its replay clock. Validate the same behavior on the paper feed when available.

## Decisions

Use the same number of valid levels on both sides, up to five and at least three. Divide the difference between summed bid and ask sizes by their total. A value of +0.30 is about 65% bid size. Start with a threshold of 0.30 and one continuous second. Clear immediately on invalid data, stale data or a source reset. Use distinct side colors plus text and a numeric value. The starting threshold is a display choice to review in replay, not a calibrated forecast.

## Verification

Test mirrored books, equal-level selection, threshold edges and timing, pause, stale data and both labels in Chrome.

## Acceptance example

Use three levels on each side with combined bid size 65 and ask size 35. The imbalance is +0.30. At 999 ms the label is neutral. At 1,000 ms it shows the bid-heavy state if the book stays valid and the threshold holds. Invert the sizes to check the ask-heavy state. Process every depth update for the persistence rule before combining browser updates. A brief dip below the threshold starts a new one-second window even when Chrome never draws the brief dip.
