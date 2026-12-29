# Tasks

## 1. Turn two — failing tests only

- [x] 1.1 Add offline tests for the demo, row shifts, reset and invalid books. Verify expected failures with python -B -m unittest -v test_es_book.
- [x] 1.2 Add fake-client tests for expiry, loopback, subscription scope, timeout, cleanup and privacy. Run the same command, report the missing behavior and stop for review.

## 2. Turn three — implementation after approval

- [x] 2.1 Implement and document the synthetic command and positional book. Verify the one-tick example and all book tests pass.
- [x] 2.2 Add the optional pinned depth client and document local read-only setup. Verify the fake-client tests pass without network access or credentials.
- [x] 2.3 Run python -B -m unittest -v and confirm the existing clock and ping tests still pass. Report any unverified live behavior separately.
