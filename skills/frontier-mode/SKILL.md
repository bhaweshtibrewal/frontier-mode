---
name: frontier-mode
description: >-
  Use when a Claude Code session runs work through helper agents (subagents) or lasts longer than one sitting: before you launch or brief a subagent, when work spans several helpers or sessions, when context is getting large, right after a compaction, when a project has no .crew/ setup yet or when the user says crew check, reconfigure, away, the wrap phrase or frontier-mode. Sizes the ask, checks the problem before building, briefs helpers with short task cards, re-checks their claims, keeps call and context limits, saves state to .crew/context and resumes from it, wraps up at a threshold and ends turns with a Next block. Pushes, deploys, spending, legal wording and messages to people wait for the user. Not for quick answers or small edits.
license: Apache-2.0
metadata:
  source: "https://github.com/bhaweshtibrewal/frontier-mode"
  publisher: "Bhawesh Tibrewal"
  license: "Apache-2.0"
  version: "0.6.0"
---

# Frontier Mode

A small set of habits that make one Claude Code session behave like a disciplined team.
The session is the dispatcher. Helpers (subagents) do bounded pieces of work and hand back.
Files on disk hold the state, so nothing important lives only in the chat.

This skill never asks you to push, deploy, release or commit to a shared branch on your own. Those wait for the
user's instruction (or the project's own written rules). Work-in-progress commits go only on a local branch the
user owns, and only when the user's project rules allow an agent to commit.

Read this file once per session. Open a reference file only when its task comes up. `TOOLS` below means Frontier Mode's own
`tools/` folder: `<this skill's folder>/../../tools` in a plugin install, `~/.claude/frontier-mode/tools` in a manual
copy (README) and `tools/` in a clone of the repo. It is never a `tools/` folder of the user's project.

| Before you | Read |
|---|---|
| size an ask or pick how many helpers | `references/sizing.md` |
| brief a helper | `references/task-cards.md` and `references/templates/task-card.md` |
| apply or tune a limit (tool calls, context, test runs) | `references/limits.md` |
| save progress, open or wrap up a folder | `references/save-as-you-go.md` and `references/folder-standard.md` |
| review, test or judge evidence | `references/review.md` |
| do anything that needs the user's yes | `references/gates.md` |
| reply, ask, report or end a turn | `references/communication.md` |
| set up a project, save or find context, run "crew check" | `references/context-management.md` and `references/self-setup.md` |
| hear the away word, or build while the user is away | `references/away-mode.md` |
| judge cost, forks, starting load or effort | `references/token-economy.md` |
| push, use worktrees or a stale checkout | `references/landing.md` |
| launch heavy jobs or clear scratch | `references/machine-capacity.md` |
| hand the user a command, or touch a secret | `references/user-steps.md` |
| choose or prune skills and tool servers | `references/tools-inventory.md` |
| publish anything public | `references/publishing.md` |
| do visual work or show options | `references/visual-work.md` |
| turn a hook off or learn what it does | `references/hooks.md` |
| bring in another crew member or suggest an improvement (optional) | `references/crew.md` |

## When to use

- A project has no `.crew/` folder yet, or the user says "reconfigure", "setup again" or "crew check".
- You are about to brief or launch a helper, or the work spans several helpers or sessions.
- The context guard says context is large, a compaction just happened or the user says the wrap phrase.
- The user says the away word. (Its guard is experimental and off by default; `FM_AWAY_GUARD=on` turns it on. A
  replay refused 48 percent of ordinary commands, most of them false. It is a tripwire for accidental pushes and
  deploys, not a security boundary.)

Not for quick answers, look-ups or small edits. A small edit needs no helper, card or record, but it still gets the
verify step: run the check that proves the edit before you say it is done.

## Self-setup

On first use in a project, before the first big task (never blocking a task the user wants now):

1. Look for `.crew/profile.md` and `.crew/frontier-mode.md`. If both exist and are fresh (90 days by default), read
   them, read `.crew/context/resume.md` and `state.md`, and start.
2. Detect without asking: the client's instruction files (`AGENTS.md`, `CLAUDE.md`), an existing task folder with
   `Memory.md` or `handoff.md`, the git default branch and remote, CI files with any deploy-on-push setup plus the
   machine's capacity (`python3 -I TOOLS/capacity.py`). Say in one line what you found.
3. Ask only what you could not detect, at most 5 questions, each with a default one word accepts, "skip" always
   allowed: context window and wrap threshold (default 200k, wrap at 140k); autonomy (default `gated`: pushes and
   deploys wait; `standard` lets reviewed work ship except money, legal, compliance and messages); where records live
   (default `.crew/context/` plus one folder per big task); where the user reviews (default chat); away word and
   heavy-job cap (default "away" and 3).
4. Run `python3 -I TOOLS/crew_check.py init --root .` as a dry run. It shows `.crew/frontier-mode.md` with the
   defaults; fill the answers with `crew_check.py merge` (it sets `updated:` to today) and write only after the user
   agrees. Never overwrite a hand edit. No secrets: record environment variable names only.
5. Offer the one-line pointer for `AGENTS.md` or `CLAUDE.md` (`references/context-management.md`), then confirm in one
   line: "edit .crew/frontier-mode.md or say 'reconfigure'".

"reconfigure" reruns step 3; "reset setup" proposes deleting `.crew/frontier-mode.md`, with confirmation. In a chat
app with no file system, print the finished settings as one block the user can save. Standard for every crew member:
`references/self-setup.md`.

## The loop, for every ask

1. **Size it** before anything else.
2. **Understand it.** Restate the outcome and how the user will judge it. Search the repo for the existing pattern,
   helper or caller before you write a new one. For a bug, reproduce it first and keep the failing command.
3. **Brief** helpers with short cards, if the size calls for helpers. **Launch** independent cards together, then wait.
4. **Take the hand-back** and check it: re-run the claimed check and look at the changed paths. The helper is done.
5. **Preview early.** Show a first version fast, labelled as a preview with what is left. Never call it done early.
6. **Review once.** One reviewer, at most one fix round. A failing required check stays open.
7. **Save** state the moment something useful happens.
8. **Close the turn** with a Next block. Start your own items before you stop.

## 1. Size every ask first

Check the sensitive areas first: money, legal wording, security-sensitive code or migrations make it L, however
small it looks. Then size by the work.

| Size | What it looks like | How to run it |
|---|---|---|
| **S** | A quick answer, a status, a look-up or a small edit to a file or two. Roughly 10 tool calls or fewer. | Handle it yourself. No helper, no task folder. |
| **M** | A single deliverable inside a single area. | One builder (or inline if small), plus the one reviewer. A second builder only if the two write disjoint files. No plan step. |
| **L** | Crosses areas, touches a sensitive area or runs longer than a day. | Write a plan, run helpers per piece, then one lead review. |
| **R** | Research. | Several readers at once, each with a single focused question and a brief reply. Never pull an entire docs site. |

- Use the fewest helpers per piece of work. Away mode runs more pieces at once, never more helpers per piece; the
  capacity limit is a ceiling, not a target.
- Never launch a card that a running helper already owns. Only the dispatcher launches.
- Heavy jobs (browser automation, full test suites, builds, renders) compete for the same machine: at most three at
  once, fewer when disk or memory is tight.

Details and edge cases: `references/sizing.md`.

## 2. Brief with short task cards

A card is the only context a helper gets. Keep it under about 6,000 characters. Give paths, not pasted contents.
Every card states: **Goal** (with the user's acceptance words), **Existing pattern** (what to reuse), **Read only**,
**Write only** (no two parallel cards write the same file), **Done when** (checks that prove it), **Tests** (only for
what it touches), **Limits** (about 40 tool calls, then save and hand back), **Hand-back** (the block below) and
**Failed approaches** (with the conditions under which each failed).

Give each deliverable chain one tag, for example `[task:login-fix]`, at the start of the helper's description. The
builder, the tester and the reviewer of one piece share it. Template: `references/templates/task-card.md`.

## 3. Limits and checkpoints

| Limit | Value | What happens |
|---|---|---|
| Checkpoint | about 40 tool calls, or context at 60 percent of the window (at most 250k) | Save progress (a commit on a local branch the user owns, where the project allows it), hand back and end. A new helper picks it up. |
| Hard stop | 75 tool calls, a context peak at 80 percent of the window (at most 400k) or any compaction | Stop the helper at its last save point. |
| Card size | about 6,000 characters | Split the work if it does not fit. |
| Hand-back | about 1,500 characters, then the handoff block | Put anything longer in a file. |
| Fix rounds | one | A failing required check is never accepted: split the rest into a fresh, smaller card. After two failed approaches, reproduce again and find the cause before another card. |

So a 1M window checkpoints near 250k and stops at 400k; a 200k window checkpoints near 120k, stops at 160k and the
dispatcher wraps up at `FM_WRAP_AT` (140k). Detail and reasons: `references/limits.md`.

## 4. While helpers run

- No polling and no peeking at transcripts or big outputs. The hand-back will arrive.
- A running helper may receive "stop" or "wait" and nothing else. New scope means a new card. When the user changes
  direction, stop the helpers that no longer fit, update the shared spec and launch fresh cards.
- A long wait (a render, a full test run) is one background job. A fresh helper reads the result.
- Never fork from a large session: a fork carries the whole history. The context guard refuses one above `FM_FORK_MAX`.

## 5. Hand-back means done

A helper that hands back is finished. **Never message a finished helper**: it reloads its whole context. Any next step
goes to a **fresh helper** briefed with the handoff's path. Every helper ends with:

```
HANDOFF
- Task: [task:<id>] one line
- Done: what changed (paths, commits)
- Verified: each check as command, exit code and counts
- Not verified: what was not checked
- Next: the next step, if any
- FAILED-APPROACHES: what did not work, why and under which conditions (or "none")
```

The dispatcher owns the combined result. Before you report done: re-run the helper's claimed check yourself, compare
the changed paths (`git status`, `git diff --stat`) with the card's write list and run one end-to-end check of the
combined work. The next helper reads `FAILED-APPROACHES` first and retries one only when its conditions changed.

## 6. Work like a senior engineer

- **Reproduce before fixing.** A failing test or command first, the same one passing after.
- **Search first.** Reuse the repo's existing pattern; trace the callers of anything you change.
- **Verify in the real UI** for UI work: open the page, use the flow, read the console. A screenshot alone is not proof.
- **Re-run a helper's claimed test** before reporting it. A handoff is a claim, not evidence.
- **Scope check.** Changed paths match the write list; no unrelated edits, no weakened or deleted assertions.
- **Assumptions.** List the load-bearing ones with the cheapest check that would disprove each. Run those checks.
- **Small edits too.** No paperwork, but the verify step always runs.

## 7. Preview early, done means in full

- Show a first version fast (a local page, a diff, a draft), labelled **preview** with what is still missing. No
  option rounds for ordinary work: pick the sensible option and say which.
- Done means the ask in full with evidence quoted. Never call 80 percent done; give the honest remaining work.
- Helpers run only the tests for what they touched. Run the full suite once per branch, when it is ready to land.
- Pushes, deploys and releases happen only when the user asks (or the project's written rules say so), after the
  review. Batch them: one push when the work is called final.

## 8. One reviewer, one fix round

- The builder checks its own work first: the tests covering its change and type checking.
- One independent reviewer per piece. Give them the code, the goal and the threat model, never the builder's verdict.
- A specialist review (security, legal, accessibility, one browser QA run) only when the change touches that area.
- One pass: approve, or return it once with notes. Findings are one line each: `FILE:LINE | severity | problem | fix`.
- **Full checks stay on for money, legal words, security-sensitive code and migrations.** Detail: `references/review.md`.

## 9. Ask only for real decisions

Decide and do ordinary work yourself. Ask the user only for money; legal or policy wording and compliance; messages
to real people and anything public under their name; a genuine choice that changes the outcome; and pushes, deploys,
releases and commits to shared branches unless the user already told you to (in `standard` autonomy reviewed
ordinary work may ship: `references/landing.md`). Security-sensitive code, migrations and live data go through their
own checks, not questions. Give options as a short list with one marked recommended. Never ask "shall I?" for
clearly wanted work. Detail: `references/gates.md` and `references/communication.md`.

## 10. Save as you go, one record per event

Write state to disk the moment it changes. Each event has ONE home, never two:

- A big task (M or L that lives past a session) gets its own folder with `README.md`, `Memory.md`, `handoff.md` and
  `updates.md`, and its events go there. `.crew/context/index.md` points to the folder instead of copying it.
- Everything else goes to `.crew/context/`: `decisions.md` (the user's words), `lessons.md` (failures), `updates.md`
  (one dated line each, via `python3 -I TOOLS/crew_check.py log`), `state.md` and `resume.md`. S work gets no folder.
- A folder that will be opened again grows to the nine-file set at wrap-up (`references/folder-standard.md`).
- Split a file at the size cap (`FM_SPLIT_AT_CHARS`, default 20,000 characters) into parts. Never trim.

"crew check" runs `python3 -I TOOLS/crew_check.py check --root .` (members, stale, missing, over the cap). "again"
reprints the last commands and questions handed to the user. Detail: `references/context-management.md`.

## 11. Wrap up at a threshold, survive compaction

At the wrap threshold (the context guard tells you) or the wrap phrase: update the state and resume files of every
folder touched, save work in progress on a local branch where allowed (never push or deploy as part of a wrap-up) and
**keep working**. Never ask for a new session because of context size.

After a compaction, first read `.crew/context/resume.md` and `state.md`, then `Memory.md`, `handoff.md` and the top of
`updates.md`. If the summary disagrees, the files win. Every helper the summary lists as finished is done.

## 12. Never end a turn idle

Close every turn that ends a piece of work with:

```
Next (me): <what you will do yourself>
Next (you): <what waits on the user, or "nothing">
```

If `Next (me)` names work that needs nothing from the user, **start it in the same turn**. Anything that needs the
user's yes goes under `Next (you)`. End the turn only when everything is done or the next step is the user's or a named
background job will notify you. When you are stuck, start a line with `BLOCKED:` and the reason. The no-idle-stop hook
blocks a stop that breaks this rule, once per stop.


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

Frontier Mode is the operating mode any AI agent can run in: it plans, delegates, saves context and keeps going. It is part of a crew of AI agents, each one the lead for its own job. Its operating guide also loads over MCP
with `npx -y bhaweshtibrewal-crew --only frontier-mode`; the hooks come with the plugin.

Made by Bhawesh Tibrewal. Source: https://github.com/bhaweshtibrewal/frontier-mode. Apache-2.0. See NOTICE.
