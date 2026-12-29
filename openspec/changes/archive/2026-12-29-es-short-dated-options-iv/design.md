# 3–5-day options implied volatility

## Context

Requires the dashboard and its paper-only connection. Replay uses synthetic option data.

## Decisions

Use CME local calendar dates for 3–5 days to expiry, inclusive. Qualify the future and option contracts and match the underlying contract ID. Choose the date nearest four days to expiry and prefer the earlier date on a tie. Choose the strike nearest the fresh futures midpoint when selecting, preferring the lower strike on a tie. Keep the pair fixed until refresh, contract change or loss of date eligibility. Subscribe to the qualified call and put and the underlying top-of-book if needed. Average the fresh IBKR model IV values with equal weights and label the source. Keep the lookup and quote subscriptions bounded. Carry explicit source, option identity and timestamps. Start with a 30-second age limit for each IV leg.

## Verification

Test CME-date boundaries, tie rules, exact underlying matching, percent conversion, stale or missing legs and subscription cleanup. Verify paper option and underlying entitlements if available.

## Acceptance example

Offer same-underlying pairs at three and five calendar days to expiry. Also offer a four-day pair whose underlying is a different ES futures month. Select the three-day pair. With an ES midpoint of 6002.50 and paired strikes at 6000 and 6005, select 6000. A 19% call and a 21% put produce 20% model IV. If the put's value becomes older than 30 seconds, show IV as unavailable and keep the depth ladder usable.
