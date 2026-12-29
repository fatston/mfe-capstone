# Tasks

## 1. Review and red

- [ ] 1.1 Define the decision horizon and versioned Buy, Hold, and Sell policy. Prepare labeled replay fixtures for long, flat, and short positions, conflicting evidence, and missing inputs.
- [ ] 1.2 Add offline checks for on-demand snapshot capture, contract-aligned position, output validation, timeouts, context changes, restricted sources, and absence of broker requests. Run them against the unchanged dashboard and record the expected failures.

## 2. Implementation and verification

- [ ] 2.1 Add the position input and decision panel. Integrate OpenAI Decisions server-side with a versioned, allowlisted payload. Document provider setup and feed eligibility, and verify that replay and IBKR entry points work independently of the model.
- [ ] 2.2 Run the tests and verify the three signals and unavailable state in Chrome. With an authorized OpenAI API project, run the labeled synthetic replay evaluation and report agreement by label, response time, and billed input tokens.
