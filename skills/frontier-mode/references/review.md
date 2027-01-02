# Review and quality

Review exists to catch real problems, not to perform diligence.
Too many reviewers on ordinary work costs time and tokens and rarely finds more.

## The lean path (ordinary work)

1. **Builder checks.** The builder runs the tests covering its change, plus type checking. Unchecked work goes back
   without a review.
2. **One independent reviewer.** Someone who did not build it looks once. Start a fresh helper for each review so it
   carries no old context. Hand it the diff as a file, the files it touches, the goal and the threat model. Leave out
   the builder's summary of why it is fine: the reviewer judges the code.
3. **Specialist only on trigger.** Add exactly the review the change needs:
   - security review when it touches auth, secrets, input handling or permissions
   - legal review when it changes legal or policy words
   - accessibility review when it changes interactive UI
   - one browser QA run when it changes what a user sees
4. **One fix round.** Approve it, or return it a single time with notes. No audit of an audit. A required check that
   still fails after the round stays open: it is reported as failing, never accepted. The rest goes to a fresh,
   smaller card with the failed approach recorded.
5. **Preview, then ship.** Ordinary work can be shown as a local preview before the review lands, labelled as a
   preview. It is pushed or delivered only after the review and its fix round.

## The full path (never lean)

Money, legal wording, security-sensitive code and migrations keep their full checks:

- tests and type check
- a specialist reviewer who sees the code and the threat model, never the author's conclusion
- a rollback plan for every migration
- a second look after the fix

## Findings format

One line per finding, most serious first:

```text
FILE:LINE | severity | problem | fix
```

Severity is `Critical` (blocks), `Major` (ships only with the owner's yes) or `Minor` (ships, logged as a follow-up).
A review that finds nothing writes `none`. A review is not graded by how many findings it has.

## Second opinions

When a second opinion is wanted, use one more independent, read-only reviewer with the same brief. Never feed it the
first reviewer's findings, and never review the review.

## Evidence

- Derive conclusions from evidence. A passing test proves only what it checks.
- Treat any knowledge base, research report or vendor doc as a claim to check. Reject anything that
  conflicts with known facts, basic maths or what the project's data shows. Say why.
- When the user gives a list, do the whole list. Say which items could not be done and why.
- Deliver exactly what was asked. Do not add unrequested proof runs or extra reviews.
- A helper's handoff is a claim. Re-run its check before you report it, and compare the changed paths with its card.
- For a defect, the regression test fails on the old code and passes on the fix. Evidence belongs to the revision it
  was taken on: a later relevant change means running the check again.

## Pushing

Push only when the user asked for it in this task or the project's own written rules allow it.
An unreviewed commit never rides along with reviewed ones. Every pushed commit passed the builder's own checks and its
review. A Critical finding blocks the push.

## Definition of done

Done means the ask is met in full, checks passed with evidence quoted (commands and counts, or the live page or source
line), the record is saved and anything that needs the user is on the waiting list. A supplied list is the floor: never
report a reduced or partial version as done; give the honest remaining work instead. Public product wording comes from
the live product's own words.
