# OpenSpec workflow

When asked to complete the open specs, inventory all active OpenSpec changes and work through them in dependency order. Continue in the same turn through review, red, green, verification, spec sync and archive while any change has actionable work. If one change is blocked, continue with independent work. Pause for approval only when the user explicitly requests it or a step requires authorization.

1. **OpenSpec review.** Read the proposal, requirements, design and tasks, and validate the change. Resolve routine details within the agreed scope before testing. Revisit the spec if the scope changes.
2. **Red.** Add acceptance tests or a repeatable check for new behavior and run them against the unchanged implementation. Record the command and expected failure. An unrelated failure does not count.
3. **Green.** Implement the behavior and update any required documentation. Rerun the same checks and the regression suite. Preserve the assertions and report any verification limits.
4. **Close.** Check off verified tasks, sync the delta into the main specs and archive the completed change. Keep genuinely blocked requirements open and record their blocker.

On every turn that changes the repository, commit and push the in-scope changes before replying. For longer turns, commit and push verified milestones as they are completed. Verify that the remote branch contains the final commit. Honor an explicit request to withhold a commit or push, and report any blocker and any changes still pending.

Preserve unrelated work and report any remaining checks that require the user's environment or access.

# Decision rationale

For each decision you make on this project, tell the user what you chose and why. Explain what the choice gains and gives up compared with the relevant alternatives. Describe the complexity the choice adds or removes, including implementation effort, testing, ongoing maintenance, and runtime or operational impact where relevant. Keep routine decisions brief and give more detail for consequential decisions.
