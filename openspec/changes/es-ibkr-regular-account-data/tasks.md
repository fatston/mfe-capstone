# Tasks

## 1. Red

- [ ] 1.1 Add offline acceptance checks for the explicit regular-account startup path, confirmation before connection, loopback binding, and permitted broker requests.
- [ ] 1.2 Add checks for source labels, two-sided depth, stale and disconnected states, options entitlement failures, and teardown. Record the expected failures against the unchanged implementation.

## 2. Green

- [ ] 2.1 Implement the regular-account startup and broker mode with the shared adapter and document setup in TWS and IB Gateway.
- [ ] 2.2 Verify the new and existing offline tests and exercise regular, paper, and synthetic source states in Chrome.

## 3. Authenticated verification

- [ ] 3.1 With the user's confirmed and authorized local read-only regular session, show real-time two-sided CME depth for the selected quarterly ES contract in Chrome. Record the source, contract, quote age and local timing, or record the observed blocker.
- [ ] 3.2 Check whether the same session delivers both subscribed option legs and the matched underlying model IV inputs. Verify the displayed annualized IV or record the entitlement, contract, or data availability blocker.
