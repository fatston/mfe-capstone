# Mandatory three-turn workflow

Apply this workflow to every repository change, including features and fixes. Use a separate turn for each stage and follow the stages in order. The agent may continue automatically on the next turn. Human approval is required only when the user asks to review or approve a stage before work continues.

1. **OpenSpec review.** Create or update the proposal, requirements, design as needed, and tasks. Validate them, present the scope and acceptance criteria, and end the turn. Write no tests or implementation in this stage.
2. **Red.** Add only tests for the planned behavior. Run them against the unchanged implementation. Report the exact command and expected failure, then end the turn. A broken environment or unrelated failure does not count. If a test passes unexpectedly, investigate and report before proceeding.
3. **Green.** Implement the planned behavior, rerun the same tests and the regression suite, and report results and limitations. Preserve the assertions. Do not weaken or skip tests to obtain a pass.

Review feedback stays in the current stage. Return to OpenSpec review when scope changes. If a change has no obvious automated test, propose a repeatable acceptance check in turn one and demonstrate its failure in turn two. Never silently bypass a stage.

## Exception for trivial changes

For a clearly trivial, low-risk change, such as a one-line configuration edit that does not control a feature flag, the agent may ask the human to skip the three-turn workflow. Describe the exact change and why it qualifies before editing. Only explicit human approval for that specific change permits the skip. Silence, ambiguity, or an expanded scope means the full workflow applies. Feature flag changes always follow all three turns.
