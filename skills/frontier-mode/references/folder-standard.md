# The folder standard: nine files

Any project or task folder that lives past a single session gets the same nine files.
The aim: someone arriving cold (a later session, a different tool, a new teammate) can learn
the purpose, the build, the hard constraints and the latest progress from the files alone.
No scrolling through old chats.

## The files

| File | Contains | Keep out |
|---|---|---|
| `CLAUDE.md` | A map from question to file, plus the handful of local pitfalls. It loads on its own when someone works in the folder, which is the intent. | Bulk content. Once it grows beyond a page or so, move material into the other eight. |
| `PRD.md` | The problem, the audience, the success measure and each non-goal with the reason behind it. | Feature lists. An unexplained non-goal tends to get reversed later. |
| `Architecture.md` | Layout of folders, interfaces between components, storage and release path. | Anything the source code already makes obvious. |
| `Rules.md` | Hard constraints, most of them added after a mistake. | Taste. Every entry should prevent a real, likely error. |
| `Phases.md` | Milestones reached and milestones planned. | Commit-level detail. |
| `Design.md` | Design tokens, recurring patterns, component and layout guidance. | Collections of screenshots. |
| `Memory.md` | A current-state section and a brief log of progress. | Long history. That belongs in `updates.md`. |
| `handoff.md` | How to pick the work back up: next action, methods, verification steps, hard-won tricks. | Status reporting. |
| `updates.md` | A running journal with the latest entry on top: work, decisions, issues, next actions. | Current state. Look in `Memory.md` for that. |

Templates for all nine: `templates/`.

## Easy to confuse

- **`Memory.md` or `updates.md`?** The first is a snapshot that fits on one screen. The second is the full trail.
- **`Rules.md` or `Architecture.md`?** One explains the design. The other warns about the tempting mistake.
- **`handoff.md` or `Architecture.md`?** One holds steps for the next session and goes stale. The other describes what stays true.

## Which folders qualify

Folders with a deliverable of their own that will be opened again: an app, a script collection,
a campaign, a repeating report. S work gets no folder; an M task that ends in one session keeps only its
`README.md` and `updates.md`.

Skip throwaway output and scratch space. Should it return, give it the full set then.

## Upkeep

1. Each wrap-up writes to `Memory.md` and to `updates.md`, always.
2. Edit the remaining seven only when something in them is no longer true.
3. When a decision flips, keep the old one with the reason it changed. Do not erase it.
4. Two `CLAUDE.md` files in one tree must each state which one governs what.
5. Assume the reader was not there. Spell out decisions and who made them.
6. At a size cap, break the file into parts. Do not cut content.

## Rule hygiene

A new standing rule goes in as one line in the file that loads, plus an automatic check where it can be checked.
Superseded text moves word for word to an unloaded archive with a one-line pointer. Re-measure about monthly; a rule
that did not move its metric becomes a mechanism (a hook or a check) or is archived.
