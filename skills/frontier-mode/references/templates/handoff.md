# Handoff block template

Every helper ends with this block. The dispatcher reads it, re-runs its Verified checks and compares the changed paths
with the card before reporting done.

```
HANDOFF
- Task: [task:<id>] <one line>
- Done: <what changed: paths, commits>
- Verified: <each check as command, exit code and counts>
- Not verified: <what was not checked>
- Next: <the next step, or "none">
- FAILED-APPROACHES: <what did not work, why and under which conditions, or "none">
```

# handoff.md (folder file) template

```
# Handoff

## Resume here
<The single next step, and the file or command to start from.>

## Open items
- <item>: <state>

## How to verify
- <command or check>

## Techniques worth keeping
- <the trick that was slow to discover>

## Failed approaches
- <what not to retry, and why>
```
