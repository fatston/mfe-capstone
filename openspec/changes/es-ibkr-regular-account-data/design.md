# Read-only regular-account data

## Context

The dashboard starts in synthetic replay and already has a loopback-only low-level IBKR adapter for confirmed Paper Trading sessions. The adapter owns depth reconstruction, display timing, options qualification, and subscription cleanup.

## Goals

Reuse that adapter for a confirmed regular session. Retain the selected source in every published state. Use the existing depth, matched option IV, imbalance, and volatility displays.

The scope is ES market data. Orders, positions, balances, credentials, and changes to the standalone snapshot command are outside this change.

## Decisions

- Add a distinct regular-account startup option. Require the configured API port and separate confirmation of the selected login mode and Read-Only API before connecting. Keep existing paper and replay commands available.
- Use a mode field on the shared broker adapter and clear all broker settings and display state on teardown. Give regular, paper, and synthetic sources distinct labels. Preserve the regular-account label through errors and disconnects.
- Establish direct CME depth for the specified quarterly future. Once a fresh midpoint exists, reuse the bounded matched-options lookup and subscribe to the qualified call, put, and underlying as needed.
- Verify outbound request scope with a fake broker. In Chrome, verify source labels and quote clearing, then run the authenticated depth and option checks in that order when the user has confirmed their session and authorized the check.

## Risks and verification limits

The socket port identifies the configured listener. The account mode and the Read-Only API setting rely on the user's confirmation in TWS or IB Gateway. The adapter's restricted requests provide a separate control.

API market-data access depends on the logged-in user's entitlements and market availability. Record depth and options readiness independently, with the observed connection, permission, or stale-data reason for any blocked check.
