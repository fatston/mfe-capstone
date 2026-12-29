# Tasks

## 1. Red

- [x] 1.1 Add acceptance tests. Test mirrored books, equal-level selection, threshold edges and timing, pause, stale data and both labels in Chrome.
- [x] 1.2 Run the new checks against the unchanged implementation and report the expected failures.

## 2. Green

- [x] 2.1 Implement this change and its user-facing documentation.
- [x] 2.2 Rerun the same checks and the existing offline regression suite. Test mirrored books, equal-level selection, threshold edges and timing, pause, stale data and both labels in Chrome. Report the results and limits.

All 23 applicable offline tests passed. Chrome showed neutral, bid-heavy and ask-heavy states, froze persistence while paused and cleared the indicator on reset. Paper depth was exercised with a fake broker.
