# Away mode: keep building while the user is away

Away mode starts only when the user says the trigger word (`FM_AWAY_WORD`, default "away"). Never call ordinary
work an away run unless the user used the word. The away guard hook sets a marker and clears it when the user is back.

## While away

- Walk the project's backlog before going quiet. Anything that is not money, legal wording, a message to a person
  or the user's own click gets built, behind an off switch (a feature flag) where it touches live behaviour, or
  drafted as a spec plus one question.
- Run independent pieces side by side up to the capacity limit (`references/machine-capacity.md`), one builder per
  piece. The limit is a ceiling: more pieces at once, never more helpers for one piece.
- Each lane works on its own branch or worktree.
- Never push, merge into a shared branch, apply a live migration, change a live setting, take an open decision or
  mark anything verified live. The rule holds whatever the guard below lets through.
- A refused action becomes a written command in the one waiting list, with one line on what it does.

## The away guard: a seat belt, not a wall

While away, the away guard hook reads the whole shell command once. It first removes quotes, backslashes, `$'...'`
escapes, invisible characters and capitals. It also reads the text with every backslash escape decoded, as printf and
`echo -e` would. It refuses the command when any of these stands anywhere in the text:

- an outward word: push, publish, unpublish, deploy, release, merge, migrate, send-pack, http-push
- a tool whose job is outward: vercel, wrangler, netlify
- a gh write (`gh pr create`, `merge`, `ready`, `comment`; `gh workflow run`; `gh secret set`; `gh repo delete` or
  `edit`; and the like), a `gh api` call with a write method or a field (`-X POST`, `-f`, `--input`), a graphql mutation
- terraform or tofu apply, pulumi up, kubectl apply, helm upgrade, twine upload, alembic upgrade, eas submit and
  supabase migration up
- a git subcommand that is not one of git's own, because a git alias can hide a push
- a pipe or redirect mark (`|`, `<`, `<<<`, `<(`, `>(`) together with a shell or evaluator word (`sh`, `bash`, `eval`,
  `source`, `.`, `exec`, `python`, `node`, `perl`, `ruby`, `php`, `deno`, `bun`, `osascript` and the like), each
  anywhere, also when `FM_AWAY_DENY` replaces the word list. So `| python3 -m json.tool`, `python3 tool.py < in`,
  `ls | grep sh` and `find . | wc -l` wait too; `ls | grep x` and `cmd 2>&1 | tail` do not

Only two local forms do not count: `git stash push` and `git merge-base`, and only when nothing else outward stands in
the command and no shell, `xargs`, `parallel`, `eval` or `source` could hand those words to git. False positives are accepted while away: `git commit -m "push later"`, `grep -r deploy .`,
`cargo build --release`, `cat vercel.json` and a git alias such as `git lg` are refused too. To go on, write the text
with the file tool and pass the file (`git commit -F file`), use the file tools to read or search, run the command an
alias stands for or add the command to the waiting list. A command too long, too deeply nested or too tangled to check (a
`$((...))`, an escaped backtick) is refused as well, and so is one that breaks the check.
The check has its own deadline (`FM_AWAY_DEADLINE`, default 2 seconds, at most 8): a command it cannot finish in time
is refused, because a hook that runs out of time would let the command run.

It does not see a command built at run time from a variable or from encoded text, an alias or function defined earlier,
a script whose name says nothing, other web requests (`curl`) or a tool it does not know. Real protection is branch
protection on shared branches and tokens without write rights while you are away.

## The one waiting list

The user's waiting steps live in ONE list (`.crew/context/state.md`, section "Waiting on the user"). Name it once
when the user is back. `Next (you)` points to the list; it never restates it in every reply.

## On return

A short report, in this order: what landed (with paths and checks), what waits on the user (the list), what is next.
