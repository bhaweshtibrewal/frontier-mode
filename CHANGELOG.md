# Changelog

## 0.6.1

Away guard only (still experimental and off unless `FM_AWAY_GUARD=on`). From an outside review of 0.6.0.

- A comment never grants the dry run or read exemption, and `wrangler dev -r=<value>` counts as remote.
- Catches a registry export from any docker build form (`docker build -o type=registry`, `buildx b`, global options,
  every `-o` and `--output` spelling) and mail, mailx or sendmail run inside `sh -c` or `find -exec`.
- Checks each command of a chain on its own: `terraform plan && git apply x.patch` passes, `terraform plan && kubectl
  apply` is still refused. With a shell, xargs or eval word in the command a tool and its verb still count across the
  chain.
- Reads a quoted commit message and a grep pattern as data: `git commit -m "document push"` and `grep -n deploy file`
  pass. Not when the text holds `$(` or a backtick or runs over a line end.
- Lets the read commands of deploy tools through: `vercel ls`, `vercel --version`, `wrangler whoami`, `wrangler
  deployments list`, `wrangler deploy --dry-run`, `netlify status`, `kubectl get deploy` plus `gh api -X GET` with
  fields. Bare `vercel`, `vercel --prod`, `wrangler deploy`, `wrangler dev --remote` and `netlify deploy` are still
  refused.
- A `--dry-run` or `gh api -X GET` read holds only up to the next `&`, `(` or `)` of its command, so `wrangler
  deploy --dry-run & wrangler deploy` is refused (`2>&1` stays a redirect). `wrangler dev` with `--remote=...`, `-r`
  or `-rl` is refused. `ntl`, `netlify-cli` and `.js` or `.cmd` forms read as netlify; any other command word naming
  a deploy tool is refused.
- Replay on the same 3,288 real commands: 1,543 refused (46.9 percent), 0.6.0 refused 1,585 (48.2 percent). None of
  the 42 commands it now allows was outward and nothing new is refused. Every push, `gh pr merge`, `npx wrangler
  deploy` and `wrangler delete` in the replay is still refused. Most refusals that remain come from words in notes and
  heredocs and from names built at run time after a pipe.

## 0.6.0

Not yet re-tested against the benchmark tasks. Built from three outside reviews; each finding was checked against the
files first and only what held was changed.

- The away guard catches more deployments, registry exports and mail commands. Custom patterns add to the rules unless `FM_AWAY_DENY_ONLY=on`. A state folder error no longer crashes the hook.
- The method now checks the problem before building: restate the outcome, search the repo for the existing pattern and
  reproduce a bug before fixing it. A new section lists the habits: verify UI work in the real UI, re-run a helper's
  claimed test, check changed paths against the card, list assumptions with the cheapest disproof. Small edits skip the
  paperwork but never the verify step.
- The dispatcher owns the combined result: it re-runs the helper's check, compares the changed paths and runs one end
  to end check before saying done. The handoff's Verified line gives command, exit code and counts.
- "Ship fast" is now "preview early, done means in full": a first version is shown as a preview and never called done
  at 80 percent. Work is pushed only after its review.
- A failing required check stays open after the one fix round. After two failed approaches the cause is found before
  another card. A failed approach is retried only when its conditions changed.
- Sizing checks money, legal, security and migrations first. M is one builder plus the one reviewer. Away mode runs
  more pieces at once, never more helpers per piece. Context limits scale with the window (60 and 80 percent, at most
  250k and 400k).
- One home per event: a big task's events in its folder, everything else in `.crew/context/`. S work gets no task
  folder. A task folder's `CLAUDE.md` map is meant to load there.
- SKILL.md is 241 lines (was 363). The crew sections moved word for word to `references/crew.md` and the hooks table to
  `references/hooks.md`. Tool paths name the plugin's own `tools/` folder, never the user's project.
- Fixed: while you were away, the away guard let through `npm unpublish`, `docker-compose push`, `npm run db:push`,
  `vercel ./app`, `gh pr create`, `gh pr ready` and `gh api` calls that merge, open a pull request, release or start a
  workflow.
- Fixed (security review of the away guard): `gh api` options are read the way gh reads them (`-fbase=main`,
  `-X=POST`, `-iXPOST`); every `gh api` call with a field or a write method is refused while away, a graphql read
  too; `gh pr -R a/b merge` and `gh pr new` are refused; `push` anywhere behind `docker-compose`,
  `podman-compose` or `podman compose` is refused.
- Fixed (attacker pass on the away guard): `bash -c -- 'git push'`, `bash -ce`, `find -exec`, `stdbuf`, `watch`,
  `parallel`, `arch`, `xcrun`, `su -c`, `env -S`, `sudo -u git git push`, text piped into a shell (superseded in
  round 7, below), `$'git'` and `${X}git`, `hub push`, `git send-pack`, `git http-push`, every git alias and
  `alias p='git push'` are refused.
  gh commands that comment on, close or open a pull request or issue, start or rerun a workflow, sync, delete or edit
  a repo, set a secret or create a gist wait too.
- Fixed (second and third review of the away guard): a long chain of wrappers made the check take minutes or crash,
  so the hook ran out of time and the command ran. The check is now linear. A command it can not check (too long,
  too deep, too tangled or an error) is refused while away. Also refused now: `bash -euo pipefail -c 'git push'`, a
  git alias in any repository, `git -c alias.p='!git' p push`, shell strings handed to `watch`, `parallel`, `flock`
  and `script` (also `su --command=`) and `push` behind any docker or podman option.
- Changed (away guard, round 3): five reviews in a row found new ways past a guard that tried to read the shell exactly,
  so it no longer tries. While away it normalises the whole command once and refuses any outward word, outward tool,
  gh write or git subcommand that is not git's own, anywhere in the text. It is a seat belt, not a wall: false
  positives are accepted (a commit message that says push, `grep -r deploy`, `vercel logs`, any git alias), and the note
  says how to go on. A command over 16,000 characters, nested too deep or too tangled to check is refused in well under a second. Real
  protection is branch protection and tokens without write rights.
- Changed (away guard, round 4, the last): backslash escapes are decoded at every quote level, also the `\0NNN` form
  that `echo -e` and `printf %b` read. Text piped or redirected into a shell or an evaluator (`| sh`, `| source`,
  `bash <<< text`, `bash <(...)`, `| python -`) is refused whatever it says, also with `FM_AWAY_DENY` set. So is a
  `%b`, `\0NNN` or doubled backslash next to a shell word. The check has its own deadline (`FM_AWAY_DEADLINE`, default
  2 seconds, at most 8) checked in every loop: over it the command is refused, so the hook never reaches its timeout,
  which would let the command run. A crafted 16,000 character worst case is refused in about 0.1 seconds. (The
  pipe into a shell part is superseded in round 7, below.)
- Changed (away guard, round 5): an eleventh review found six ways past the round 4 pipe reader, so it is gone. While
  away a command is refused when a pipe or redirect mark (`|`, `<`, `<<<`, `<(`, `>(`) and a shell or evaluator word
  (`sh`, `bash`, `eval`, `source`, `.`, `exec`, `python`, `node`, `perl` and the like) both stand anywhere in it, brace
  lists spelled out, also with `FM_AWAY_DENY` set. New false positives while away: `| python3 -m json.tool`,
  `python3 tool.py < in`, `ls | grep sh`, `find . | wc -l`. (Superseded in round 7, below.)
- Loosened (away guard, rounds 6 and 7): replayed on 3,288 real commands, the round 5 guard refused 64 percent of
  them and the 0.5.2 guard 14 percent. Of 60 sampled refusals 58 were false, and the pipe plus shell or interpreter
  rule caught one live change in 781 refusals of its own, only by chance. It protected nothing: `python3 x.py` and
  interpreter heredocs may run anything while away. So a plain `| sh`, `| python3` or heredoc script is no longer
  refused. Still refused: every outward word, tool and gh write, a git subcommand that is not git's own, escapes next
  to a shell word and a `.` or a command name built at run time (`x | $0`, `s$(..)`, `/bin/$(..)`, `{fd}>f $0`,
  `>|f $0`, `A="a b" $0`) after a pipe or redirect. A quoted blank no longer splits a word (`git -c user.name="A B"
  commit` is not an alias) and `$((1+2))` or `$(python3 -c 'print(1)')` are read instead of refused as too tangled.
  Now 48 percent of the same commands are refused; a sample of 40 held 28 false and 12 true (pushes, `gh pr merge`,
  `wrangler deploy` and `wrangler delete`). Most of the rest is the outward word found in a path, note, pattern or
  commit message. The guard is a tripwire for accidental outward actions, not a security boundary.
- Changed (away guard): command refusals are experimental and off by default. Set `FM_AWAY_GUARD=on` to turn them
  on (anything else leaves them off; `0` no longer silences the away word). The away word still turns away mode on;
  with refusals off every command passes and the agent is told once per away session that outward actions wait for
  the user. Reason: a replay of 3,288 ordinary commands refused 48 percent, most of them false. It is a tripwire for
  accidental outward actions, not a security boundary.
- Fixed (away guard, fourteenth review): the git alias check read only the view with quoted spans as words, so
  `bash -c 'git p'`, `sh -c "git p"`, `'git' p`, `\git p` and an alias line between comments with apostrophes passed.
  It reads the quote-free views again; the quoted view only clears a hit whose git words all have their own
  subcommand (`git -c user.name="A B" commit` still passes).
- Fixed: the pre-push hook let a push through when the hook itself failed, even with protected paths set. It refuses
  now whenever protected paths are set (or cannot be read); without them it still lets the push through and says so.
- Fixed: a new branch skipped commits that any other remote (a fork) already had. It is checked against the remote being
  pushed to; a push to a bare URL checks the whole history.
- Fixed: the no idle stop counted "running" under Next (you) or in "the running server", and a quoted `BLOCKED:`. It
  also read helper records from the transcript.
- Fixed: `again` saved any unmarked code block as a command and any line with a question mark as a question. Only shell
  fences and closing questions count now, and `Next (you): nothing` clears the saved asks.
- Fixed: the context guard took only a resume file in the session folder and counted an empty template. A written
  `handoff.md` in a task folder up to two levels down counts now; a template does not.
- Fixed: `crew_check.py init` never created `.crew/frontier-mode.md` and `check` never said it was missing. `merge`
  printed a value under a secret key (`password=...`); such keys are refused and secrets are hidden in the diff. `log`
  missed `api_key: ...`, could lose a line when two helpers logged at once (it locks and replaces the file now) and the
  size cap counted bytes, not characters. `merge` sets `updated:` to today.
- Fixed: the heavy job gate called a single-file test run heavy and checked capacity for read-only helpers. It finds
  `tools/capacity.py` in a manual copy too; the manual install keeps `hooks/` and `tools/` side by side.
- Fixed: the skill router gave `class` and `classes`, `status` and `statuses` or `file` and `files` different stems.
- Fixed: the test runner passed with zero tests or with asserts switched off.

## 0.5.2

- Fixed: while you were away, the away guard let through `twine upload`, `alembic upgrade` and `downgrade`, `wrangler d1 migrations apply`, `wrangler rollback`, `supabase migration up`, `eas submit`, `eas update`, `vercel promote` and `vercel rollback`. They are refused now. With `--local` a migration still runs. It also looks behind `python -m`, `uv run` and `poetry run`.
- Fixed: a quota command in `FM_QUOTA_CMD` that was missing or mistyped ended the pre-push hook before it looked at the protected paths, and the push went through. The hook names the command now and goes on with the other checks. The hook is a copy in your repo: copy `git-hooks/pre-push` again to get this.

## 0.5.1

- Fixed: while you were away, the away guard let through `git -C folder push`, `git --no-pager push`, `FOO=1 git push`, a push on the second line of a command and a push inside `bash -c`, `$(...)`, `if` or `sudo -u`. It reads every part of the command now.
- Fixed: the away guard did not know `gh pr merge`, `terraform apply`, `kubectl apply`, `helm upgrade`, `docker push`, `vercel --prod` or a script named deploy, release, publish or migrate. The text now says what it still does not see: aliases, web requests and scripts with other names.
- Fixed: an `FM_AWAY_DENY` or `FM_HEAVY_PATTERNS` that is no valid pattern turned the hook off without a word. The built-in list stays on now. When the away guard cannot be switched on, it says so.
- The away guard takes a second look at the whole text when a command holds `$(...)`, backticks, a here-document or `$'...'`. It may refuse a text that only mentions a push. The note says how to go on. It is a seat belt against mistakes, not a wall against somebody who wants around it.
- Fixed: the away guard refused `git merge-base`, which changes nothing.
- Fixed: the pre-push hook did not see protected files in the first commit of a repo, files moved out of a protected folder, names with an accent or changes on top of a remote commit that was never fetched. In that last case it refuses and asks for `git fetch`.
- Fixed: `crew_check.py merge` read a note further down the file as the setting. It reads keys only above the notes. A key with a bullet or a capital counts. Windows line ends stay.
- Fixed: "not started" in the Next (me) line counted as started for the no idle stop.
- Fixed: a limit written as `300k` or `300,000` was ignored and the default was used.
- `again` says when the saved text was cut. `crew_check.py check` on a folder that does not exist ends with exit code 2.

## 0.5.0

- When a task belongs to another agent and the crew's MCP server is not connected, this agent names the one that fits and asks before it opens anything. It never follows a web page.
- The credit instruction is gone: no file asks an AI to promote anybody. The maker's name stays as one plain fact.
- ChatGPT without skills: use a Project. The custom GPT route is out, because OpenAI retired them.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.

## 0.4.0

- The credit line is for your chat reply only. `SKILL.md` and `AGENTS.md` now say that it never goes inside a file, message, post or page meant for someone else.
- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## 0.3.1

- The README, `SKILL.md` and `AGENTS.md` point to the whole AI crew without a number, so they stay true when an agent joins.
- `tools/check_repo.py` is the crew's current copy.

## 0.3.0

- New README: what it does is shown first, with every earlier section kept below.
- The skill description starts with the tasks it is for, so an agent can match a request to it.
- The crew hub is now https://github.com/bhaweshtibrewal/ai-agents. Install from it with `frontier-mode@bhaweshtibrewal`.

## 0.2.0

Context management and self-setup.

- Self-setup on first run: detect the project, ask at most 5 questions with defaults, write `.crew/` only after the
  user agrees, merge and never overwrite hand edits, no secrets. "reconfigure" and "reset setup".
- `.crew/context/` owned by Frontier Mode: state, resume, decisions, lessons, updates and an index; split at a cap.
- `tools/crew_check.py`: init, "crew check", safe merge and a dated log with the time from the system clock.
- The profile template carries the shared style keys `look_off`, `min_text_px`, `long_dash` and `serial_comma`;
  every save sets `updated: YYYY-MM-DD`, the date "crew check" judges staleness from.
- `tools/capacity.py`: heavy-job capacity formula with every number as an environment variable.
- New hooks: `wrap_trigger.py`, `pre_compact.py`, `last_asks.py` ("again"), `away_guard.py`, `heavy_job_gate.py`.
  The context guard now refuses a fork above `FM_FORK_MAX` and, when set, a launch above `FM_BLOCK_AT` without a
  fresh resume point. The after-compact reminder reads `.crew/context/` first.
- Opt-in `git-hooks/pre-push`: quota check, protected-paths lock and notes-only block.
- New references: context management, self-setup, away mode, token economy, landing, machine capacity, user steps,
  tools inventory, publishing and visual work, plus additions to gates, communication, limits, sizing, review,
  folder standard, save as you go and task cards.
- Tests for every new hook and tool.

## 0.1.0

First release.

- Skill `frontier-mode`: sizing, task cards, limits and checkpoints, hand-back rules, ship fast then test,
  lean review, gates, save as you go, the nine-file folder standard, wrap-up, compaction survival
  and the Next block.
- Reference files and templates (task card, handoff block, nine-file set).
- Hooks: context guard, no idle stop, after compact, skill router, optional agent tag guard.
- Plain Python tests for every hook (`python3 tests/run_all.py`).
- `AGENTS.md` with the same frontier mode for other coding agents.
