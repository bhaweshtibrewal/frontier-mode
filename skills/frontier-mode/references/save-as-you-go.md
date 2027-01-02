# Save as you go

State that lives only in the chat is lost at the next compaction or the next session.
Write it to disk the moment it changes.

## One place per kind of event

| Event | Where it goes | When |
|---|---|---|
| A new M or L task starts | Its own folder with `README.md` and `updates.md` (S work gets none) | First turn |
| The user decides or instructs | A timed line in `updates.md` plus the state section of `Memory.md` | Same turn |
| A standing rule from the user | Also the project's rules file or memory | Same turn |
| You are corrected | `Rules.md` | Same turn |
| A helper commits or finishes | One line in `updates.md` | On hand-back |
| Something waits on the user | One list of open items, re-read each session | Same turn |
| Every ten or so turns | Bring `Memory.md` and the resume section of `handoff.md` up to date | Ongoing |
| Before any long wait | Same refresh | Before the wait |
| Context reaches the threshold | Full wrap-up, then keep working | When the guard fires |

## A folder per task

Each genuinely new task gets a folder of its own on its first turn, for example
`<project>/<area>/<task-name>-<date>/`. Work that extends an existing task stays in that task's folder.
The repo root `CLAUDE.md` holds only rules for the whole repo, never task history.

## Wrap-up

A wrap-up polishes files you have been writing all along. It should never be where saving starts.

1. For every folder touched: update `Memory.md` Current state and add a dated entry to `updates.md`.
2. Touch the other files only where they are now wrong (say a milestone landed or a new rule appeared).
3. Write the resume point in `handoff.md`.
4. Commit only on a local branch the user owns, and only where the project's rules allow it. Never push or
   deploy as part of a wrap-up. Notes alone never trigger a deploy.
5. Keep working.

## Compaction

Before a compaction, the files must already hold the resume point. After it, the after-compact hook
points the agent at `Memory.md`, `handoff.md` and the top of `updates.md` before anything else.
Those files outrank the summary.

## Caps

A file that reaches a size cap is split into parts with a pointer from the file that loads.
Never trim wording to make room.

## Small habits that prevent big losses

- Read the time from the system clock before writing any time into a record. Never estimate it.
- Copy anything worth keeping out of scratch or temp space in the same turn.
- Never name a project file like a config file the client loads on its own, unless that is the intent.
- The user's waiting steps live in one list, not repeated in every Next block.
- One home per event: a big task's events in its folder, everything else in `.crew/context/` (`context-management.md`).
  Never write the same event to both.
