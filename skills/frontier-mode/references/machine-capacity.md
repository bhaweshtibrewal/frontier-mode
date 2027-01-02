# Machine capacity: how many heavy jobs at once

Heavy jobs (builds, full test suites, renders, browser runs) compete for one machine. Measure before launching.

```
builders = min(free cores,
               floor((available memory - reserve) / memory per builder),
               floor((free disk - floor) / disk per builder),
               cap)
```

`python3 -I TOOLS/capacity.py` (the plugin's `tools/` folder, two levels above the skill's folder) prints the number and what binds it. Defaults, all changeable:
`FM_MEM_RESERVE_GB` 4, `FM_BUILDER_GB` 2, `FM_DISK_FLOOR_GB` 10, `FM_BUILDER_DISK_GB` 3, `FM_CAP` 3.
Disk usually binds first. 0 or a DISK ALERT means launch nothing heavy and say so in one line.
The heavy job gate hook prints this line before heavy commands (warn only).

## Rules

- One full build at a time.
- One timing measurement at a time. A result taken on a loaded machine is labelled LOADED and is never a finding.
- Serialise headless browser screenshots with a lock directory (`mkdir` succeeds for one process only).

## Clearing scratch after a helper

- After a builder finishes, clear its regenerable scratch: temporary browser profiles, build caches in idle
  worktrees, preview staging.
- Check what depends on anything before deleting it. Never clean shared global caches while sessions run.
- Measure free disk before and after.
- If the permission system refuses a sweep, list it and hand the user the command (`references/user-steps.md`).
