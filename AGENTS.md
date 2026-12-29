# Mandatory three-turn workflow

Apply this rule to every repository change, including features and fixes. Each stage requires a separate user turn. Never combine stages, even when using OpenSpec apply or an automated workflow.

1. **OpenSpec review.** Create or update the proposal, requirements, design as needed, and tasks. Validate them, present the scope and acceptance criteria, then stop. Write no tests or implementation. Wait for the user to approve moving to tests.
2. **Red.** Add only tests for the approved behavior. Run them against the unchanged implementation. Report the exact command and expected failure, then stop. A broken environment or unrelated failure does not count. If the test passes unexpectedly, investigate and report before proceeding. Wait for the user to authorize implementation.
3. **Green.** Implement the approved behavior, rerun the same tests and the regression suite, and report results and limitations. Preserve the assertions. Do not weaken or skip tests to obtain a pass.

Review feedback stays in the current stage. Return to OpenSpec review when scope changes. If a change has no obvious automated test, propose a repeatable acceptance check in turn one and demonstrate its failure in turn two. Never silently bypass a stage.

## Exception for trivial changes

For a clearly trivial, low-risk change, such as a one-line configuration edit that does not control a feature flag, the agent may ask the human to skip the three-turn workflow. Describe the exact change and why it qualifies before editing. Only explicit human approval for that specific change permits the skip. Silence, ambiguity, or an expanded scope means the full workflow applies. Feature flag changes always follow all three turns.
