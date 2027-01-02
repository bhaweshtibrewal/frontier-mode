# Sizing: decide how to run an ask before you start it

Size every ask first. The size decides whether you work inline, launch one helper or run a plan.
Getting this wrong is the main source of waste: a big team for a small fix burns tokens,
and a single helper for a large cross-area change loses the thread.

## The four sizes

### S: small
- An answer, a status check, a read and report, a fix in one or two files.
- Under about 10 tool calls.
- **Run it inline.** A helper costs a fresh context load and a card. For small work that is pure overhead.

### M: medium
- A single deliverable inside a single area (for example a page, script, module or report).
- **One builder**, or inline if you have the room, plus the one independent reviewer (`review.md`).
- Two helpers only when their write paths do not overlap at all.
- No plan step. The card is the plan.

### L: large
- Crosses areas (front end plus back end plus data, say).
- Or touches money, legal wording, security-sensitive code or migrations.
- Or will take longer than a day.
- **Run the chain:** a short plan, then one helper per piece, then one lead review.
- The plan names exactly one owner per piece, the write paths of each piece and the order.

### R: research
- A question that needs reading before anyone builds.
- **Parallel readers**, each given a single tight question.
- Each reader returns a short answer (about 1,500 characters) with sources.
- Never ask a reader to fetch a whole documentation site. Point it at the page or the question.

## Rules that go with sizing

1. **Fewest helpers that do the job.** Each piece gets exactly one builder. Never run the same piece twice. Away mode
   runs more pieces at once, never more helpers per piece; the capacity limit is a ceiling, not a target.
2. **Check ownership.** Before launching, check that no running helper already owns that card.
3. **Only the dispatcher launches.** A helper cannot start its own helpers.
4. **Heavy jobs share one machine.** Browser automation, full test suites, builds and renders
   all compete for CPU, memory and disk. Run at most three heavy jobs at once.
   Run two or fewer when disk is low or the machine is swapping.
   If you have a capacity script, run it before launching heavy work.
5. **Independent cards launch together.** Send them in a single batch to run side by side.
6. **Size can change.** If an S turns out to be an M halfway through, stop and brief a helper
   rather than letting the inline work sprawl.

## Quick test

Ask these questions in this order. The first yes decides:

1. Does it touch money, legal wording, security-sensitive code or migrations? Then it is L, even a five-line change.
2. Is the main work reading rather than building? Then it is R.
3. Does it touch more than one area, or run longer than a day? Then it is L.
4. Will it take about 10 tool calls or fewer? Then it is S.

Everything else is M.

## Heavy work stays out of the dispatcher

Browser automation, dashboard rebuilds and any job over about 15 steps go to a fresh helper with a short card. Their
screenshots and output would otherwise stay in the dispatcher's history and be re-read on every later step.
