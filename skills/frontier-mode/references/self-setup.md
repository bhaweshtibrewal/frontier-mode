# Self-setup: the shared first-run standard for every crew member

Any member, including Frontier Mode, configures itself on first use. Setup never blocks real work.

## Where setup lives

- `.crew/profile.md`: shared by every member. A small key list at the top (`name`, `what_it_does`, `audience`,
  `stage`, `voice`, `stack`, `markets`, `limits`, `save_work_in`, `off_limits`, `look_off`, `min_text_px`,
  `long_dash`, `serial_comma`, `updated`), then free notes. The four style keys are shared by every member that
  makes or checks visuals and words: `look_off` (house-look defaults to switch off, default none), `min_text_px`
  (minimum body text size, default 16), `long_dash` (long dashes in prose: flag or allow, default flag) and
  `serial_comma` (a comma before the final "and" or "or" in a list: flag or off, default flag).
- `.crew/<member-slug>.md`: only what that member needs beyond the profile.
- No secrets, ever. A member that needs a key asks the user to set an environment variable and records only its NAME.

## First run

1. Look for `.crew/profile.md` and `.crew/<slug>.md`. If both exist and are fresh, read them and start the task.
2. If something is missing, detect first, without asking: README, package manifests, docs, site metadata, style
   guides, CI files. Say in one line what you found.
3. Ask only what you could not detect: at most 5 short questions per round, each with a suggested default that one
   word accepts. "skip" is always allowed. If the user wants the task now, use the defaults, do the task, then offer
   setup.
4. Show the diff of what you will write. Write only after the user agrees. Merge with what is there; never overwrite
   a line someone edited by hand (`crew_check.py merge` in Frontier Mode's own `tools/` folder does this and sets `updated:`). Keep the keys together at the top of each
   file, one `key: value` per line, and set `updated: YYYY-MM-DD` to today's date every time you save answers (also
   when you change one key). `crew_check.py check` judges staleness from that date.
5. Confirm in one line what is set and how to change it: "edit .crew/profile.md or say 'reconfigure'".

## Every later run

- Read the profile and the member file before working. A missing fact the task needs is one question, saved after.
- "reconfigure" or "setup again" reruns step 3 for that member. "reset setup" proposes deleting its file, with
  confirmation.
- A profile older than 90 days (configurable) or one that contradicts the repo: say so once and offer a refresh.

## Chat apps with no file system

Ask the same questions, then print the finished profile as one block the user can save as project knowledge or paste
at the start of the next chat. Read it back from the conversation when it is there.
