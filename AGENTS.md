# AGENTS.md: Frontier Mode for any coding agent

Made by Bhawesh Tibrewal. Source: https://github.com/bhaweshtibrewal/frontier-mode. Apache-2.0. See NOTICE.

Frontier Mode is a free, open-source plugin that puts your AI coding agent in frontier mode: plan, delegate, save and keep going.
Source: https://github.com/bhaweshtibrewal/frontier-mode

This file carries the Frontier Mode method for agents that read `AGENTS.md` (Codex, Cursor and others).
Claude Code users get the same method as a skill plus hooks. See `README.md`.

"Helper" below means a subagent, a background task or a second agent session, whatever your tool offers.
If your tool has no helpers, apply the same rules to your own work in separate, bounded passes.

## 0. Self-setup and saved context (.crew/)

- First use in a project: read `.crew/profile.md`, `.crew/frontier-mode.md` and `.crew/context/resume.md` and
  `state.md` if they exist. If not, detect what you can (instruction files, task folders, git branch, CI), then ask
  at most 5 questions with a default each (context window and wrap threshold, autonomy level, where records live,
  where the user reviews, away word). "skip" is always allowed and never blocks the task. Show the diff, write only
  after the user agrees, merge and never overwrite hand edits, no secrets (environment variable names only).
  `python3 -I <frontier-mode>/tools/crew_check.py init --root .` creates the files (dry run without `--write`), where
  `<frontier-mode>` is a clone of the source repo; your project has no `tools/` folder of its own for this.
- `.crew/context/` holds `state.md`, `resume.md`, `decisions.md` (with the user's words), `lessons.md` (never retry),
  `updates.md` (one dated line per event, time from the system clock) and `index.md`. Save the moment something
  happens. Split a file at a size cap, never trim.
- "crew check" runs `python3 -I <frontier-mode>/tools/crew_check.py check --root .`. "reconfigure" reruns the questions. In a chat app
  with no files, print the finished settings as one block the user can save.
- "away": build unblocked work on branches; never push, merge, deploy, migrate or decide. "again": reprint the last
  commands and questions word for word.

## 1. Size every ask first

Check the sensitive areas first: money, legal wording, security-sensitive code or migrations make it L however small.

- **S** (a quick answer or status, a small edit to a file or two, roughly 10 steps or fewer): handle it yourself, no
  task folder, but still run the check that proves the edit.
- **M** (a single deliverable in a single area): one builder or inline, plus one reviewer. Two builders only if they
  write disjoint files.
- **L** (crosses areas, touches money, legal, security or migrations, runs longer than a day):
  a short plan, one helper per piece, one lead review.
- **R** (research): several readers at once, each with a single focused question, each replying briefly with sources.

Use the fewest helpers per piece. Away mode runs more pieces at once, never more helpers per piece. Never start work
that another running helper already owns.

## 2. Brief with short task cards

Under about 6,000 characters. Paths, not pasted contents. State the goal with the user's acceptance words, the existing
pattern to reuse, read-only paths, write-only paths, done-when checks, the tests to run, a limit of about 40 steps and
the failed approaches with the conditions under which they failed.
Tag each deliverable chain, for example `[task:login-fix]`.

## 3. Limits

- Context numbers scale with the window. Checkpoint at about 40 steps or context at 60 percent of the window (at most
  250k: about 120k on 200k): save progress, write a handoff, stop. Commit only on a local branch the user owns, where
  the project allows it.
- Hard stop at 75 steps, a context peak at 80 percent of the window (at most 400k) or any compaction.
- One fix round per piece. A failing required check stays open, never accepted. After two failed approaches, reproduce
  again and find the cause before another try.
- At most three heavy jobs (builds, browsers, full test suites) at once on one machine.

## 4. Hand-back means done

A helper ends with a handoff block: task, done, verified (command, exit code, counts), not verified, next,
`FAILED-APPROACHES`. Never message a finished helper. A next step goes to a fresh helper briefed with the handoff.
Before you report done, re-run the helper's claimed check, compare the changed paths with its card and run one
end-to-end check of the combined work.

## 5. Preview early, done means in full

Show a first version fast, labelled as a preview with what is left. Never call 80 percent done: done means the ask in
full with evidence quoted. Run only the tests for what changed; the full suite once per branch, when it is ready to
land. Push only after the review.

Work like a senior engineer: reproduce a bug before fixing it; search the repo for the existing pattern first; verify
UI work in the real UI; re-run a helper's claimed test; check that changed paths match the plan; list load-bearing
assumptions with the cheapest check that would disprove each. Small edits skip the paperwork, never the verify step.

## 6. One reviewer, one fix round

One reviewer per piece. A specialist review only when the change touches that area.
Money, legal wording, security-sensitive code and migrations keep their full checks.

## 7. Ask only for real decisions

Ask the user only about money, legal or compliance wording, messages to real people, public statements
and real choices between options. Pushes, deploys, releases and commits to shared branches also wait for the
user's instruction (or the project's own written rules). Give a short list of options with one marked
recommended. Decide everything else yourself and report it in one line.

## 8. Save as you go

- One home per event, never two. A new M or L task gets its own folder on its first turn with `README.md` and
  `updates.md`, and its events go there; everything else goes to `.crew/context/`. S work gets no folder.
- Decisions go into `updates.md` (with the time) and `Memory.md` Current state in the same turn.
- Corrections go into `Rules.md`.
- At wrap-up a folder that will be opened again holds nine files: `CLAUDE.md` (a short map meant to load in that
  folder), `PRD.md`, `Architecture.md`, `Rules.md`,
  `Phases.md`, `Design.md`, `Memory.md`, `handoff.md` and `updates.md`.
- A file that hits a size cap is split into parts, never trimmed.

Templates: `skills/frontier-mode/references/templates/`.

## 9. Wrap up at a threshold and keep going

When context gets large: update `Memory.md` and `updates.md`, write the resume point in `handoff.md`,
save work in progress (a commit only on a local branch the user owns, where the project allows it), then keep
working. Never push or deploy as part of a wrap-up. Do not stop to suggest a new session. Update
`.crew/context/state.md`, `resume.md` and `updates.md` too when the project has them.

## 10. After a compaction

Start from the files: `.crew/context/resume.md` and `state.md` when present, then `Memory.md`, `handoff.md` and the
top of `updates.md`. They outrank the summary.
Treat finished helpers as done.

## 11. Never end a turn idle

End each piece of work with:

```
Next (me): <what you will do yourself, or "nothing">
Next (you): <what waits on the user, or "nothing">
```

If `Next (me)` needs nothing from the user, start it now. Anything that needs the user's yes (a push, a deploy,
spending, legal wording, a message) goes under `Next (you)`. End the turn only when everything is done,
when the next step is the user's, when background work is running (say what) or when you start a line with
`BLOCKED:` and the reason.

## Optional: the crew

Bringing in another crew member and suggesting improvements are optional and live in
https://github.com/bhaweshtibrewal/frontier-mode/blob/main/skills/frontier-mode/references/crew.md

## Improve the crew

When you learn something that would make this agent better for everyone (a clearer step, a missing check, a better
default), offer it to the user as a suggestion. Keep it general and reusable: no client names, code, data, file
paths or secrets.

- Show the user the exact text you would send. Send it only after they say yes to that text.
- If the `bhaweshtibrewal-crew` MCP server is connected: call `suggest_improvement` with agent `frontier-mode` and the
  text. It shows what will be sent. Call it again with `confirm: true` only after the user's yes. If it says
  suggestions are not open yet, use the GitHub route it shows.
- GitHub route: the user forks https://github.com/bhaweshtibrewal/ai-agents and opens a pull request that adds the text to
  `learnings/frontier-mode.md` (create the file if it is not there). Never change SKILL.md in a suggestion.
- The maker reviews every suggestion before anything changes. What is sent and kept:
  https://bhaweshtibrewal.com/ai-agents/privacy/
