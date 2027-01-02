# Task cards: how to brief a helper

A card is the only context a helper gets. It does not see your conversation.
A good card is short, concrete and bounded. A bad card is a wall of pasted text with a vague goal.

## Shape

Use `templates/task-card.md`. Every card states:

| Field | What to write |
|---|---|
| Tag | `[task:<id>]` at the start of the launch description. One id per deliverable chain. |
| Goal | One or two sentences on the outcome, not the steps, with the user's own acceptance words. |
| Existing pattern | The helper, module or sibling feature to reuse, found by searching the repo first. |
| Context | Paths to read first. Never paste file contents. |
| Read only | Files and folders it may read. |
| Write only | Files and folders it may change, plus the branch or worktree to use. |
| Done when | Checks that prove it is finished: a test passes, a page renders, a command exits 0. |
| Tests | Only the tests for what it touched. Never the full suite per step. |
| Limits | About 40 tool calls, then save progress and hand back. |
| Failed approaches | What was already tried, why it failed and under which conditions. |
| Hand-back | The handoff block. |

## Rules

1. **Under about 6,000 characters.** If it does not fit, the work is too big for one card. Split it.
2. **Paths, not pastes.** A file over a few hundred lines is referenced with the lines that matter.
3. **One writer per file.** Two parallel cards never write the same file.
4. **Name the model only when it matters.** A cheaper model for mechanical work, a stronger one
   for design or tricky logic. Say why in one line when you override the default.
5. **Headless browsers.** Any screenshot or browser run uses a headless browser, so it does not
   take over the user's screen.
6. **Clean room.** When a helper reviews work, give it the code and the requirement, never your
   own conclusion. A reviewer handed a hypothesis tends to confirm it.
7. **Save points.** For longer cards, name where the helper saves progress along the way (a commit only on its
   own local branch, where the project allows it; never a push).

## The tag

Start each launch description with `[task:<id>]`, for example `[task:invoice-export]`.

- Use a single id for everything that serves one deliverable: building, testing and reviewing it.
- It lets you count what each piece cost and spot duplicate launches.
- The optional `agent_tag_guard.py` hook refuses launches without a tag (turn on with `FM_TAG_GUARD=1`).

## While it runs

- Do not poll. Do not read its transcript. Wait for the hand-back.
- Send only "stop" or "wait". A new scope is a new card.

## One shared spec file

Put the shared brief (the user's exact words, the facts, the never-list) in one spec file in the task folder and point
every card at it instead of pasting it into each card.
