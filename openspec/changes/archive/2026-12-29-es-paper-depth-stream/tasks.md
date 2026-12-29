# Tasks

## 1. Red after OpenSpec approval

- [x] 1.1 Add acceptance tests. Use a fake broker for paper confirmation, request scope, reset, timeouts, stale states, cleanup and known timing.
- [x] 1.2 Run the new checks against the unchanged implementation, report the expected failures and end the turn.

## 2. Green after the red turn

- [x] 2.1 Implement this change and its user-facing documentation.
- [x] 2.2 Rerun the same checks and the existing offline regression suite. Use a fake broker for paper confirmation, request scope, reset, timeouts, stale states, cleanup and known timing. Try one authenticated paper-only smoke test if the user confirms the session and has CME depth. Report the results and limits.

`python -B -m unittest -v` passed all 20 tests. Chrome displayed paper quotes from the fake broker, acknowledged one displayed update, and cleared stale and disconnected depth. The authenticated smoke test requires a confirmed paper session with CME depth permissions and was not run.
