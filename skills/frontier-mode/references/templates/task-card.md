# Task card template

Launch description: `[task:<id>] <short title>`

```
GOAL
<One or two sentences on the outcome.>
Accepted when the user sees: <their own words>

EXISTING PATTERN (reuse, do not rewrite)
- <path>: <the helper or sibling feature to follow>

CONTEXT (read first)
- <path>: <why it matters>
- <path>, lines <a>-<b>: <why>

READ ONLY
- <paths>

WRITE ONLY
- <paths>
- Branch or worktree: <name>

DONE WHEN
- <for a bug: the reproduction that failed before now passes>
- <check 1, for example: tests in tests/test_export.py pass>
- <check 2, for example: the page renders at the local URL with no console errors>

TESTS
- Only the tests for what you touched: <command>

LIMITS
- About 40 tool calls. At the limit: save progress (commit only on your own local branch, where the project
  allows it; never push), write the handoff, stop.
- Headless browser only.

FAILED APPROACHES (retry only if the conditions changed)
- <what was tried and why it failed (with the conditions at the time) or "none">

HAND-BACK
End with the HANDOFF block from templates/handoff.md. Keep the report under about 1,500 characters.
```
