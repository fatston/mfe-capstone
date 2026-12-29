# Tasks

## 1. Red

- [x] 1.1 Add acceptance tests. Test CME-date boundaries, tie rules, exact underlying matching, percent conversion, stale or missing legs and subscription cleanup.
- [x] 1.2 Run the new checks against the unchanged implementation and report the expected failures.

## 2. Green

- [x] 2.1 Implement this change and its user-facing documentation.
- [x] 2.2 Rerun the same checks and the existing offline regression suite. Test CME-date boundaries, tie rules, exact underlying matching, percent conversion, stale or missing legs and subscription cleanup. Verify paper option and underlying entitlements if available. Report the results and limits.

All 26 applicable offline tests passed. Chrome displayed 20.00% from matched fake paper options, withheld the value for missing or delayed data, and displayed a separate synthetic reference in replay. The integrated fake session cancelled all three quote subscriptions. Authenticated paper option and underlying entitlements were unavailable for verification.
