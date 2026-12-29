# ES AI decision signal

## Purpose

Evaluate short written ES setups against a research policy and present a single labeled directional signal.

## ADDED Requirements

### Requirement: One decision per text evaluation
On explicit submission of ES setup text, the dashboard SHALL evaluate the supplied text against the selected research policy and display exactly one of Buy, Sell, or Hold for a completed evaluation. The result SHALL identify the policy used and be labeled as a research signal.

#### Scenario: Clear or insufficient evidence
- **WHEN** the submitted facts satisfy a directional condition in the configured policy
- **THEN** the result displays the corresponding Buy or Sell label
- **AND** when the submitted facts lack a required input or conflict under that policy, the result displays Hold

#### Scenario: Invalid evaluation
- **WHEN** the text is blank, the model is unavailable or times out, or the response fails validation
- **THEN** the dashboard displays a specific status and clears any earlier signal for that input

### Requirement: Local and read-only evaluation
Inference SHALL work on the local machine after setup, including while replay is offline. Model input SHALL be limited to the submitted text and configured policy. The feature SHALL have no access to broker order methods, account data, or action tools.

#### Scenario: Replay or unrelated instructions
- **WHEN** an evaluation is submitted in offline replay or the text contains instructions to change the policy or place an order
- **THEN** the evaluation uses the configured policy, keeps the existing dashboard usable, and sends no broker request
