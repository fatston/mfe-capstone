# Tasks

## 1. Review and red

- [ ] 1.1 Define the versioned Buy, Sell, and Hold research policy with the user. Prepare labeled fixtures for the three outcomes, paraphrases, and missing or conflicting facts.
- [ ] 1.2 Add offline checks for on-demand evaluation, enum validation, timeout, stale result clearing, and absence of broker requests. Run them against the unchanged dashboard and record the expected failures.

## 2. Implementation and verification

- [ ] 2.1 Add the text panel and local model integration. Verify that replay and the existing IBKR entry points work independently of the model.
- [ ] 2.2 Run the tests and verify the three signals and unavailable state in Chrome. Run the labeled evaluation with the selected local model and report agreement by label and response time.
