# Tasks

## 1. Red

- [x] 1.1 Add acceptance tests. Check the calculation against hand-computed returns, quiet and choppy windows, the exact threshold, gaps, invalid denominators, source changes and simultaneous labels.
- [x] 1.2 Run the new checks against the unchanged implementation and report the expected failures.

## 2. Green

- [x] 2.1 Implement this change and its user-facing documentation.
- [x] 2.2 Rerun the same checks and the existing offline regression suite. Check the calculation against hand-computed returns, quiet and choppy windows, the exact threshold, gaps, invalid denominators, source changes and simultaneous labels. Report the results and limits.

All 30 offline tests passed. Chrome displayed 0.0825% realized variation, a 0.0617% estimate and a 1.34× ratio alongside the bid-heavy depth label. Restart cleared both highlights and the comparison. Authenticated IBKR paper data was unavailable.
