# Tasks

## 1. Red

- [x] 1.1 Add offline acceptance checks for the explicit regular-account startup path, confirmation before connection, loopback binding, and permitted broker requests.
- [x] 1.2 Add checks for source labels, two-sided depth, stale and disconnected states, options entitlement failures, and teardown. Record the expected failures against the unchanged implementation.

`python -B -m unittest test_es_regular_account -v` failed against the unchanged dashboard because regular-account startup and the shared adapter entry point were absent.

## 2. Green

- [x] 2.1 Implement the regular-account startup and broker mode with the shared adapter and document setup in TWS and IB Gateway.
- [x] 2.2 Verify the new and existing offline tests and exercise regular, paper, and synthetic source states in Chrome.

All 33 offline tests passed. Headless Chrome verified the three sources, two-sided fake depth and frame timing, and withholding of denied options IV and stale depth.

## 3. Authenticated verification

- [ ] 3.1 With the user's confirmed and authorized local read-only regular session, show real-time two-sided CME depth for the selected quarterly ES contract in Chrome. Record the source, contract, quote age and local timing, or record the observed blocker.
- [ ] 3.2 Check whether the same session delivers both subscribed option legs and the matched underlying model IV inputs. Verify the displayed annualized IV or record the entitlement, contract, or data availability blocker.

IB Gateway is installed and open at the sign-in screen. Both checks require a signed-in regular account, confirmed Read-Only API settings, and the configured API socket port.
