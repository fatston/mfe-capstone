# Chrome order-book replay

## Context

This is the first change. It provides the browser view and shared snapshot format for the paper feed and later indicators.

## Decisions

Serve the page and its event stream from one loopback address. Use server-sent events for one-way updates. Send sequenced snapshots with source, contract, stream status and quote age. Keep the newest snapshot for a slow tab. Replay runs on a fixture clock so pause does not age the simulated data. Use the existing positional book and keep the snapshot CLI intact.

## Verification

Test deterministic controls and snapshot values, source labels, reset and loopback-only startup. In Chrome, verify size bars, best quotes and the pause–resume–restart sequence.

## Acceptance example

The replay opens at bid 6000.00 and ask 6000.25. Chrome shows a one-tick spread and a midpoint of 6000.125. Give one bid and one ask the same size. Their bars should have the same width. Pause before a known size update and check that the book and replay time stay fixed. Resume and check that the update appears. Restart and check that the starting quotes and replay time return. Then let the fixture reach a reset and check that depth returns only once both sides are valid again. Later changes can add synthetic option values and longer replay scenarios without changing these controls.
