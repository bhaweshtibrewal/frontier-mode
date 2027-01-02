# Limits and checkpoints

Long runs degrade. Context fills, earlier instructions fade and a compaction drops detail.
These limits keep every run short enough to stay sharp. Tune the numbers to your model and window.

## The numbers

| Limit | Default | Action |
|---|---|---|
| Card size | about 6,000 characters | Split the work if it does not fit. |
| Planned card length | about 40 tool calls | A card that cannot finish in about 40 calls is two cards. |
| Checkpoint | about 40 calls, or context at 60 percent of the window (at most 250k) | At the next clean point: save progress (a commit on the helper's own local branch, where the project allows it), write the handoff, stop. A fresh helper continues. |
| Hard stop | 75 calls, a context peak at 80 percent of the window (at most 400k) or any compaction | Stop the helper at its last save point. |
| Hand-back length | about 1,500 characters, then the handoff block | Longer detail goes in a file the handoff points to. |
| Fix rounds | one | A failing required check stays open, never accepted. The rest goes to a fresh, smaller card. |
| Heavy jobs at once | three (two when disk or memory is tight) | Queue the rest. |
| Dispatcher wrap-up | the context guard threshold | Save state, then keep working. |

The context numbers scale with the window: a 1M window checkpoints near 250k and stops at 400k; a 200k window
checkpoints near 120k, stops at 160k and wraps up the dispatcher at 140k (70 percent). Set `FM_WRAP_AT` to match.

## Why each limit exists

- **Card size.** A long card is usually unclear work. The helper spends its budget reading.
- **40 calls.** Past this, helpers start to drift from the card and repeat themselves.
- **Hard stop on compaction.** A helper that compacted has lost detail it does not know it lost.
  Its next steps are guesses. A fresh helper with the handoff is cheaper and safer.
- **One fix round.** A second round usually means the card was wrong. Fix the card. Track attempts across the
  whole chain: after two failed approaches, reproduce again and find the cause before another card. A failed approach
  is retried only when its recorded conditions changed (a missing dependency installed, say).
- **Heavy jobs.** Builds and browsers on one machine slow each other down until tests time out
  for reasons unrelated to the code.

## Tests

- A helper runs the tests that cover its change (summary output only) and type checking.
- The full suite runs once per branch, when the branch is ready to land.
- When a test in untouched code fails on a timeout while the machine is busy, re-run it by itself
  once. Only a repeat failure counts.

## When a limit and a required check collide

The check wins. Split off whatever work is left into a new, smaller card. Limits never justify
skipping a required check.

## Wrap-up and the auto-compact window

Set the client's auto-compact window ABOVE `FM_WRAP_AT`: wrap at about 75 percent of the compact window, so state is
saved before any compaction. The context guard can also refuse a fork above `FM_FORK_MAX` and, when `FM_BLOCK_AT` is
set, a helper launch without a fresh resume point.

## Effort

Medium for small jobs, high by default, maximum only for security, money, legal, migrations, a new plan from scratch or
a bug that failed twice. Say a switch in one line.

## Completion notices understate size

A helper's completion notice reports only its latest segment. Judge a run's size from a meter that reads the session
logs (`token-economy.md`).
