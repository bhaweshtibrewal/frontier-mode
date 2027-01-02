# Context management: how knowledge is saved, found and kept small

Frontier Mode owns the project's `.crew/` folder. Every crew member reads it; Frontier Mode creates it, keeps it
tidy and resumes from it. The rule underneath everything: the files on disk are the memory. The chat is not.

## The layout

```
.crew/
  profile.md            shared project facts (see self-setup.md)
  <member-slug>.md      answers one member needs beyond the profile
  frontier-mode.md      this skill's own settings (window, thresholds, autonomy level, review surface)
  context/
    index.md            what each file holds, plus any parts split at the cap
    state.md            current state: what is true now, what is in flight, who owns what (one screen)
    resume.md           the exact next step, the files to open first, how to verify
    decisions.md        dated decisions, newest first, with the user's own words and what each replaces
    lessons.md          what failed and why; never retried
    updates.md          one dated line per event, newest first
```

Create it with `python3 -I TOOLS/crew_check.py init --root . --write` (a dry run without `--write`). `TOOLS` is Frontier Mode's own `tools/` folder (SKILL.md says where it sits for a plugin, a manual
copy and a clone). It never
overwrites a file that exists.

## Save the moment it happens

| Event | Goes to |
|---|---|
| The user decides or instructs | `decisions.md` (their words, the time) and `state.md`, same turn |
| A helper hands back | one line in `updates.md`; its `FAILED-APPROACHES` line into `lessons.md` |
| Something failed | `lessons.md`: what, why, what to do instead |
| Before a long wait, and about every ten turns | `state.md` and `resume.md` |
| Anything else worth keeping | `updates.md` |

Take every time from the system clock (`date`, or `crew_check.py log`, which stamps it), never from an estimate.
Copy anything worth keeping out of scratch or temp space in the same turn. Never name a project file like a config
file the client loads on its own (for example a second `CLAUDE.md` deep in a notes folder) unless that is the intent.
A task folder's `CLAUDE.md` map (`folder-standard.md`) is such an intent: it is meant to load when someone works in
that folder, so it stays a short map and says which rules it adds to the root file.

One home per event, never two. An event of a big task goes to that task's folder (`references/folder-standard.md`);
everything else goes to `.crew/context/`, whose `index.md` points into the task folders instead of copying them, so a
new session finds its way in one read.

## Keep it small

- Split a file at a size cap (`FM_SPLIT_AT_CHARS`, default 20,000 characters) into parts, never trim it. List each
  part in `index.md` with one line on what it holds.
- `state.md` stays one screen. Older state moves to `updates.md`, word for word.
- A superseded decision stays in `decisions.md` marked superseded, with the reason and the date.

## Point every agent at it

On first run, offer to add one short pointer to the project's `AGENTS.md` or `CLAUDE.md` (show the lines, write only
after the user agrees):

```
Project setup and saved context live in .crew/. Read .crew/profile.md and .crew/context/resume.md first.
```

## Wrap-up and compaction

- At the wrap threshold (the context guard tells you) or when the user says the wrap phrase: update `state.md`,
  `resume.md` and `updates.md`, then KEEP WORKING. Never ask for a new session because of context size.
- Set the client's auto-compact window above the wrap threshold (wrap at about 75 percent of it), so state is saved
  before any compaction.
- Before a compaction the pre-compact hook asks the summary to keep the resume pointers. After it, the after-compact
  hook says: read `resume.md` and `state.md` first; if the summary disagrees, the files win.
- A new session starts the same way: `resume.md`, then `state.md`, then the newest lines of `updates.md`.

## "crew check"

When the user says "crew check" (or at the start of a session in a project with `.crew/`), run
`python3 -I TOOLS/crew_check.py check --root .` and report in a few lines:

- which members are set up, and which files are stale (older than `FM_STALE_DAYS`, default 90 days, by the
  `updated:` key or the file date)
- which context files are missing, and which are over the size cap
- empty profile keys a member will need

Offer to fix each gap; fix nothing without saying what changes.

## Merging, never overwriting

`crew_check.py merge FILE key=value ...` fills only missing or empty keys, prints the diff, reports conflicts and
writes only with `--write`. A value a person wrote is never replaced; a conflict is shown to the user instead. A value
that looks like a secret is refused: store the name of the environment variable, never its value.
