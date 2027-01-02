#!/usr/bin/env python3
"""Away guard (UserPromptSubmit and PreToolUse on Bash).

UserPromptSubmit: when the WHOLE message is the away word (default "away"), an away marker is set
for this session and the agent is pointed at references/away-mode.md. The next message that is not
the away word means the user is back: the marker is cleared.

PreToolUse (Bash): while the marker is set, commands that push, merge, publish, deploy, release, migrate or
apply are refused (exit 2), with a note to write the command into the user's waiting list instead. Every part of
the command line is read: each line, each side of && ; |, $(...), bash -c "...", options before the word.

Where a command holds $(...), backticks, a here-document or $'...', a second look takes the whole text without its quotes, so
nothing hides in them. It can refuse a harmless text that only mentions such a command. The note then says how to go on.

It is a seat belt against mistakes, not a wall against somebody who wants around it.
gh commands that open, merge, close or comment on a pull request or issue, start a workflow, sync or delete a repo or
set a secret are refused too. So is every gh api call that is not surely a read (a graphql query written out in the
command, starting with query or {, without a mutation and without anything the shell fills in, is a read). A git alias
is looked up in the repository the command uses (-C, --git-dir, --work-tree, -c and each cd target); when that can not
be known, an unknown git subcommand is refused. An alias set in the same command (git -c alias.x=push, git config
alias.x push, alias p='git push') counts. Wrappers (sudo, env, env -S, xargs, find -exec, watch,
stdbuf, su -c, bash -c) and text piped into a shell are read too. What it does not see: a command in a variable or in
encoded text, a shell alias or function defined earlier, a gh alias defined earlier, a script whose name does not say
deploy, release, publish or migrate, other web requests (curl) and a tool it does not know. For those the rule in
references/away-mode.md holds, not this guard.

Environment:
  FM_AWAY_GUARD      set to 0 to turn the hook off
  FM_AWAY_WORD       the away word (default "away")
  FM_AWAY_DENY       a Python regular expression that replaces the built-in list of refused commands. A pattern
                     that is not valid is not used: the built-in list stays on
  FM_STATE_DIR       folder for the marker (same default as the context guard)

Each check has a budget (work, nesting, depth and time). A command that needs more, or that breaks the check, is refused
while away: a hook that runs out of time would let the command run.

Standard library only. Bad input never blocks. When the state folder is unsafe the guard cannot be switched on, and it
says so.
"""
import json
import os
import re
import shlex
import subprocess
import stat
import sys
import time

WORDS = re.compile(r"\b(?:(?:un)?publish|deploy|release|migrate|db[\s:_-]push)\b", re.I)
# Tools that publish or deploy: refused when one of WORDS stands anywhere behind them.
TOOLS = set("npm pnpm yarn bun npx bunx cargo twine poetry uv gem gh wrangler vercel fly flyctl firebase netlify supabase "
            "prisma alembic rails rake knex flyway drizzle-kit serverless sls sam cdk gcloud aws az heroku railway eas "
            "fastlane make just mvn gradle gradlew manage.py artisan".split())
# Tools whose first word decides.
VERBS = {"git": {"push", "merge", "send-pack", "http-push"}, "hub": {"push", "merge", "pull-request", "release"}, "terraform": {"apply", "destroy"}, "tofu": {"apply", "destroy"},
         "pulumi": {"up", "destroy"}, "docker": {"push"}, "docker-compose": {"push"}, "podman": {"push"}, "podman-compose": {"push"}, "gem": {"push"}, "drizzle-kit": {"push"},
         "kubectl": {"apply", "create", "delete", "replace", "patch", "scale", "set", "edit", "rollout"},
         "helm": {"install", "upgrade", "uninstall", "rollback"}}
# Options that take the next word as their value, so that word is not the verb.
TAKES_VALUE = {"git": {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"},
               "hub": {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"},
               "kubectl": {"-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user", "-s", "--server"},
               "helm": {"-n", "--namespace", "--kube-context", "--kubeconfig"},
               "docker": {"-H", "--host", "-c", "--context", "-l", "--log-level", "--config"}, "gh": {"-R", "--repo"},
               "podman": {"-c", "--connection", "--log-level", "--url", "--identity", "--root", "--runroot", "--storage-driver",
                          "--cgroup-manager", "--events-backend", "--module", "--ssh"},
               "docker-compose": {"-f", "--file", "-p", "--project-name", "--env-file", "--profile", "--project-directory"},
               "make": {"-C", "-f", "--directory", "--file", "--makefile"},
               "alembic": {"-c", "--config", "-n", "--name", "-x"}, "wrangler": {"-c", "--config", "-e", "--env", "--cwd"},
               "supabase": {"--workdir", "--profile"}, "vercel": {"-S", "--scope", "-t", "--token", "--cwd"}}
# Tools of the list above that publish or migrate under a word of their own. It has to be the first word behind the tool.
OWN_WORDS = {"twine": r"upload", "alembic": r"upgrade|downgrade", "wrangler": r"(?:d1 )?migrations? apply|rollback",
             "supabase": r"migrations? (?:up|down)", "eas": r"submit|update", "vercel": r"promote|rollback"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
RUNNERS = SHELLS | {"source", ".", "python", "python3", "node", "ruby", "perl", "php", "deno", "tsx", "ts-node"}
WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "nice", "timeout", "gtimeout", "xargs", "caffeinate", "doas",
            "then", "do", "else", "if", "elif", "while", "until", "!", "{", "npx", "bunx", "uvx", "pipx", "stdbuf", "watch",
            "parallel", "flock", "ionice", "taskset", "setsid", "unbuffer", "chronic", "arch", "xcrun", "script",
            "proxychains", "proxychains4", "torsocks", "su", "runuser"}
# gh subcommands that push, merge, publish, change a live setting or speak to other people.
GH_WRITES = {"pr": {"merge", "create", "new", "ready", "close", "reopen", "comment", "review", "edit"},
             "issue": {"create", "new", "comment", "close", "reopen", "edit", "delete", "transfer"},
             "workflow": {"run", "enable", "disable"}, "run": {"rerun", "cancel", "delete"},
             "repo": {"sync", "delete", "archive", "unarchive", "rename", "edit", "create", "new", "fork"},
             "secret": {"set", "delete", "remove"}, "variable": {"set", "delete", "remove"},
             "gist": {"create", "new", "edit", "delete"}, "label": {"create", "edit", "delete", "clone"}}
# Git commands of its own: an alias can not take their names, so they are never looked up.
GIT_OWN = set("status log diff add commit show branch checkout switch fetch pull rebase stash reset restore rev-parse worktree "
              "tag remote config init clone cherry-pick blame grep ls-files describe clean mv rm cherry rev-list merge-base "
              "show-ref for-each-ref submodule bisect reflog apply am format-patch gc notes revert shortlog help version "
              "ls-remote cat-file hash-object update-index sparse-checkout maintenance archive bundle check-attr "
              "check-ignore check-mailmap checkout-index column commit-graph commit-tree count-objects credential "
              "diff-files diff-index diff-tree difftool fast-export fast-import fsck get-tar-commit-id hook index-pack "
              "interpret-trailers ls-tree mailinfo mailsplit merge-file merge-index merge-tree mergetool mktag mktree "
              "multi-pack-index name-rev pack-objects pack-refs patch-id prune prune-packed range-diff read-tree repack "
              "replace request-pull rerere show-branch show-index stage stripspace symbolic-ref unpack-file "
              "unpack-objects update-ref update-server-info var verify-commit verify-pack verify-tag whatchanged "
              "write-tree".split())
CWD = None  # the session's folder, set from the hook input, where git aliases are looked up
SCRIPT = re.compile(r"(?:^|[-_.])(?:deploy|release|publish|migrate)(?:$|[-_.])", re.I)
NOT_LIVE = re.compile(r"(?:^|[-_.])(?:test|tests|spec|check|dry|preview)(?:$|[-_.])", re.I)
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1")
# Wrappers that hand a text to a shell: watch 'git push', parallel, flock -c, script -qc, su --command=.
SHELL_STRING = {"watch", "parallel", "flock", "script", "su", "runuser"}
PARALLEL_SEPS = {":::", "::::", ":::+", "::::+"}
# Marks a $ that the shell expands (outside single quotes), so a value like "$Q" is never read as literal text.
EXP = "\x00"
# One check may do this much work and no more. More than that is refused, never let through (a hook that runs out of
# time lets the command run).
MAX_WORK = 20000
MAX_NEST = 150
MAX_DEPTH = 6
MAX_LOOKUPS = 40
DEADLINE_SECONDS = 4.0
RUN = {}


class TooMuch(Exception):
    """The check needs more work than it may do. The command is refused."""


def _step():
    RUN["work"] = RUN.get("work", 0) + 1
    if RUN["work"] > MAX_WORK or time.monotonic() > RUN.get("deadline", float("inf")):
        raise TooMuch()


def drop_texts(command):
    """The command without the text of its here-documents, unless a shell reads that text."""
    out, waiting = [], None
    for line in command.replace("\\\n", " ").split("\n"):
        if waiting:
            if line.strip() == waiting[0]:
                waiting = None
            elif waiting[1]:
                out.append(line)
            continue
        out.append(line)
        m = HEREDOC.search(line)
        if m:
            waiting = (m.group(2), re.search(r"\b(?:%s|ssh)\b" % "|".join(SHELLS), line) is not None)
    return "\n".join(out)


def segments(command):
    """The parts of a command line that each start a program. Quoted text stays in its part."""
    parts, cur, quote, i = [], "", "", 0
    while i < len(command):
        c = command[i]
        if c == "\\" and quote != "'":
            cur += command[i:i + 2]
            i += 2
            continue
        if quote != "'" and (c == "`" or command.startswith("$(", i)):
            parts.append(cur + quote)
            cur, i = "", i + (1 if c == "`" else 2)
            continue
        if quote:
            quote = "" if c == quote else quote
            cur += c
        elif c in "'\"":
            quote = c
            cur += c
        elif c in ";&|\n()":
            parts.append(cur)
            cur = ""
        elif c == "#" and (not cur or cur[-1].isspace()):
            end = command.find("\n", i)
            i = len(command) if end < 0 else end
            continue
        else:
            cur += c
        i += 1
    return [p for p in parts + [cur] if p.strip()]


def _mark(part):
    """The text with EXP before every $ the shell would expand."""
    out, quote, i = [], "", 0
    while i < len(part):
        c = part[i]
        if c == "\\" and quote != "'":
            out.append(part[i:i + 2])
            i += 2
            continue
        if quote:
            if c == quote:
                quote = ""
            elif c == "$" and quote == '"':
                out.append(EXP)
        elif c in "'\"":
            quote = c
        elif c == "$":
            out.append(EXP)
        out.append(c)
        i += 1
    return "".join(out)


def words_of(part):
    part = _mark(part)
    try:
        return shlex.split(part)
    except ValueError:
        return part.replace('"', " ").replace("'", " ").split()


def verb(tool, args):
    """The words behind a tool without its leading options."""
    i = 0
    while i < len(args) and (args[i].startswith("-") or args[i].isdigit()):  # a number belongs to an option: make -j 4 deploy
        i += 2 if args[i] in TAKES_VALUE.get(tool, ()) else 1
    return args[i:]


def own_word(tool, args):
    said = " ".join(w for w in verb(tool, args) if not w.startswith("-"))
    return tool in OWN_WORDS and "--local" not in args and re.match(r"(?:%s)\b" % OWN_WORDS[tool], said, re.I) is not None


# English words too, so inside a sentence they say nothing. At the start of a part they still count.
COMMON_WORDS = {"make", "just", "gem", "bun", "fly", "sam", "rails", "source", ".", "command", "exec", "time", "nice", "then", "do",
                "else", "if", "elif", "while", "until", "!", "{", "eval", "env"}


# Shell text that can carry a command inside quotes or move the quotes themselves.
CAN_HIDE = re.compile(r"\$\(|`|<<|[<>]\(|\$['\"{]|\|\s*(?:\S*/)?(?:sudo\s+)?(?:%s|xargs|parallel|eval|source)\b"
                      % "|".join(SHELLS))


def mentioned(command):
    """True when a guarded command stands anywhere in the text, also inside quotes, here-documents and $(...)."""
    text = re.sub(r"\$(?=[\"'])|\$\{\w*\}", "", command.replace("\\\n", " "))  # $'git' and ${X}git are git
    text = re.sub(r"[\"'\\]", "", text)
    known = TOOLS | set(VERBS) | RUNNERS | WRAPPERS | {"eval", "ssh"}
    for part in re.split(r"[\n;&|()`{}<>]+", text):
        _step()
        words = part.split()
        while words and re.match(r"^[A-Za-z_]\w*\+?=", words[0]):
            words = words[1:]
        for i, w in enumerate(words):
            tool = os.path.basename(w).lower()
            if i == 0 and tool in ("make", "just"):  # "Make the deploy notes shorter" is a sentence, "make deploy" is not
                if WORDS.search(" ".join(verb(tool, words[1:])[:1])):
                    return True
            elif i == 0:
                if (tool in known or "/" in w) and _refused_part(words, 0):
                    return True
            elif tool in COMMON_WORDS or tool not in known:
                continue
            elif tool in TOOLS and tool not in VERBS and tool != "gh":
                if WORDS.search(" ".join(verb(tool, words[i + 1:])[:2])) or own_word(tool, words[i + 1:]):
                    return True
            elif tool in VERBS or tool == "gh":
                if _refused_part(words[i:], 0):
                    return True
    return False


def refused(command, depth=0):
    """True when one part of the command line changes something shared or live. A check that needs more work than
    MAX_WORK, nests deeper than MAX_DEPTH or runs past its deadline refuses (TooMuch at the top)."""
    if depth == 0 or not RUN:
        _begin(command)
    if depth == 0:
        if CAN_HIDE.search(command) and mentioned(command):
            return True
    if depth > MAX_DEPTH:
        return True  # nested deeper than any real command: refused, never let through
    key = ("t", command, depth)
    if key not in RUN["memo"]:
        _step()
        RUN["memo"][key] = any(_refused_part(words_of(part), depth) for part in segments(drop_texts(command)))
    return RUN["memo"][key]


def _begin(command):
    """A fresh budget, memo and folder list for one check."""
    RUN.clear()
    RUN.update(work=0, nest=0, memo={}, lookups={}, defined={}, deadline=time.monotonic() + DEADLINE_SECONDS,
               subst=re.search(r"\$\(|`", command) is not None, dirs=_cd_dirs(command))


def _refused_part(words, depth):
    if not RUN:
        _begin(" ".join(words))
    _step()
    key = ("w", tuple(words), depth)
    memo = RUN["memo"]
    if key in memo:
        return memo[key]
    RUN["nest"] = RUN.get("nest", 0) + 1
    try:
        if RUN["nest"] > MAX_NEST:
            raise TooMuch()
        memo[key] = _refused_words(words, depth)
    finally:
        RUN["nest"] -= 1
    return memo[key]


def _cd_dirs(command):
    """Every folder the command may run git in: the session's folder and each cd or pushd target. None when a
    target can not be known from the text (a variable, cd -, env -C): then a git alias can not be looked up."""
    base = CWD if CWD and os.path.isdir(CWD) else os.getcwd()
    dirs = [base]
    if re.search(r"(?:^|[\s;&|(])(?:env\b[^;&|\n]*\s(?:-C|--chdir)|-execdir\b)", command):
        return None
    for m in re.finditer(r"(?:^|[\s;&|(){}`])(?:cd|pushd)(?:[ \t]+([^\s;&|()]+))?", command):
        target = (m.group(1) or "~").strip("'\"")
        if re.search(r"[$`*?\\]", target) or target.startswith("-") or len(dirs) > 8:
            return None
        target = os.path.expanduser(target)
        dirs += [target] if os.path.isabs(target) else [os.path.join(d, target) for d in dirs]
    return list(dict.fromkeys(os.path.normpath(d) for d in dirs))


def _shell_strings(args):
    """The texts a shell-string wrapper hands to a shell: each argument with a space, -c TEXT, -qcTEXT, --command=TEXT."""
    out = []
    for i, w in enumerate(args):
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if w.startswith("--command="):
            out.append(w.split("=", 1)[1])
        elif w == "--command":
            out.append(nxt)
        elif re.match(r"^-[A-Za-z]*c", w):
            rest = w[w.index("c") + 1:]
            out.append(rest or nxt)
        if re.search(r"\s", w):
            out.append(w)
    return [t for t in out if t.strip()]


def _refused_words(words, depth):
    assigns = []
    while words and re.match(r"^[A-Za-z_]\w*\+?=", words[0]):
        assigns.append(words[0])
        words = words[1:]
    if not words:
        return False
    tool, args = os.path.basename(words[0]).lower(), words[1:]
    tail = " ".join(args)
    if tool in TOOLS and (WORDS.search(tail) or own_word(tool, args)):
        return True
    if re.match(r"python[\d.]*$", tool):  # python3 -I -m twine upload is twine upload
        lead = next((i for i, w in enumerate(args) if w == "-m" or not w.startswith("-")), len(args))
        if args[lead:lead + 1] == ["-m"]:
            return _refused_part(args[lead + 1:], depth)
    if tool in WRAPPERS:
        if tool in SHELL_STRING:  # watch 'git push', su -c 'git push', script -qc 'git push', flock x -c 'git push'
            if any(refused(t, depth + 1) for t in _shell_strings(args)):
                return True
            if tool == "parallel":  # parallel git ::: push runs git push
                args = [w for w in args if w not in PARALLEL_SEPS]
            if refused(" ".join(shlex.quote(w) for w in args), depth + 1):
                return True
        if tool == "env":  # env -S 'git push' splits its text into a command
            for i, w in enumerate(args):
                text = args[i + 1] if w in ("-S", "--split-string") and i + 1 < len(args) else (
                    w.split("=", 1)[1] if w.startswith("--split-string=") else w[2:] if w.startswith("-S") else "")
                if text and refused(text, depth + 1):
                    return True
        known = TOOLS | set(VERBS) | RUNNERS | WRAPPERS | {"eval", "ssh"}
        # Every place a program can start: sudo -u git git push starts at the second git. The first start that is a
        # wrapper itself scans everything behind it, so the scan stops there (linear, not exponential).
        for i, w in enumerate(args):
            name = os.path.basename(w).lower()
            if name in known or SCRIPT.search(name):
                if _refused_part(args[i:], depth):
                    return True
                if name in WRAPPERS:
                    return False
        return False
    if tool == "find":  # find . -exec git push \;
        for i, w in enumerate(args):
            if w in ("-exec", "-execdir", "-ok", "-okdir"):
                end = next((j for j in range(i + 1, len(args)) if args[j] in (";", "+")), len(args))
                if _refused_part(args[i + 1:end], depth):
                    return True
        return False
    if tool == "alias":  # alias p='git push'; p
        return any(refused(w.split("=", 1)[1], depth + 1) for w in args if "=" in w)
    if tool == "eval":
        return refused(tail, depth + 1)
    if tool == "ssh":
        return any(refused(" ".join(args[i:]), depth + 1) for i in range(1, len(args)))
    if tool in ("docker", "podman") and _container_push(tool, args):
        return True
    rest = verb(tool, args)
    first = rest[0].lower() if rest else ""
    if first in VERBS.get(tool, ()):
        return True
    if tool in ("git", "hub") and _git_alias_refused(tool, args, rest, depth, assigns):
        return True
    if tool in ("uv", "poetry") and first == "run":
        return _refused_part(verb(tool, rest[1:]), depth)
    if tool == "git" and first in ("subtree", "lfs") and rest[1:2] == ["push"]:
        return True
    if tool in ("docker-compose", "podman-compose") and "push" in args:
        return True  # options that take a value are many, so push anywhere behind the tool counts
    if tool in ("docker", "podman") and first == "compose" and "push" in rest:
        return True
    if tool == "gh" and first == "api":
        return _gh_api_write(rest[1:])
    if tool == "gh" and first == "alias" and rest[1:2] == ["set"]:  # gh alias set m 'pr merge'
        said = [w for w in verb("gh", rest[2:]) if not w.startswith("-")]
        body = said[1] if len(said) > 1 else ""
        return refused(body[1:] if body.startswith("!") else "gh " + body, depth + 1) if body else False
    if tool == "gh" and first in GH_WRITES:
        sub = verb("gh", rest[1:])  # gh pr -R a/b merge 5
        return bool(sub) and sub[0].lower() in GH_WRITES[first]  # a pull request or comment speaks to other people
    if tool == "vercel" and ("--prod" in args or not set(args) & {"--version", "-v", "--help", "-h"} and (
            not rest or rest[0] == "." or "/" in rest[0])):
        return True  # vercel and vercel ./app deploy
    if tool in ("npm", "pnpm", "yarn", "bun") and first in ("exec", "dlx", "x"):
        return _refused_part(["npx"] + rest[1:], depth)
    if tool in RUNNERS:
        if tool in SHELLS:
            lead, start = 0, None
            while lead < len(args) and args[lead].startswith(("-", "+")) and args[lead] not in ("--", "-", "+"):
                w = args[lead]
                if w.startswith("--"):  # --rcfile file, fish --command 'git push', --command='git push'
                    if w.startswith("--command") and start is None:
                        start = lead + (0 if "=" in w else 1)
                    lead += 2 if w in ("--rcfile", "--init-file", "--command") else 1
                    continue
                if w[0] == "-" and "c" in w[1:] and start is None:
                    start = lead + 1
                lead += 1 + w[1:].count("o") + w[1:].count("O")  # -euo pipefail: each o or O takes the next word
            if start is not None:  # bash -c -- 'git push', bash -ce 'git push', bash -euo pipefail -c 'git push'
                texts = [w.split("=", 1)[1] if w.startswith("--command=") else w for w in args[start:] if w != "--"]
                if any(refused(t, depth + 1) for t in texts):
                    return True
        if first == "manage.py" or first.endswith("/manage.py"):
            return WORDS.search(tail) is not None
        if first == "artisan":
            return WORDS.search(tail) is not None
        return _live_script(rest[0]) if rest else False
    return _live_script(words[0])


GH_API_VALUE = {"--method", "--field", "--raw-field", "--input", "--header", "--jq", "--template", "--hostname", "--cache",
                "--preview"}
GH_API_SHORT_VALUE = set("XfFHqtp")


def _gh_api_write(args):
    """Every gh api call that is not surely a read, while away. Reads: GET or HEAD, or no method and no body.
    A graphql query is a read when its text is in the command and holds no mutation. Options are read the way gh
    reads them: -X=POST, -XPOST, -iXPOST, -fbase=main."""
    method, values, body, endpoint, i = "", [], False, "", 0
    while i < len(args):
        w = args[i]
        name, value = w, None
        if w.startswith("--"):
            name, _, value = w.partition("=") if "=" in w else (w, "", None)
            if name in GH_API_VALUE and value is None:
                value, i = (args[i + 1] if i + 1 < len(args) else ""), i + 1
        elif w.startswith("-") and len(w) > 1:
            name = ""
            for k, ch in enumerate(w[1:], 1):
                if ch in GH_API_SHORT_VALUE:
                    name, value = "-" + ch, w[k + 1:]
                    value = value[1:] if value.startswith("=") else value
                    if not value and k + 1 == len(w):
                        value, i = (args[i + 1] if i + 1 < len(args) else ""), i + 1
                    break
        elif not endpoint:
            endpoint = w
        if name in ("-X", "--method"):
            method = (value or "").strip().upper()
        elif name in ("-f", "-F", "--field", "--raw-field"):
            values.append((name, value or ""))
            body = True
        elif name == "--input":
            values.append((name, "@" + (value or "")))
            body = True
        i += 1
    if method in ("GET", "HEAD") or (not method and not body):
        return False
    if endpoint.strip("/") == "graphql" and method in ("", "POST"):
        return not _literal_query(values)
    return True


def _literal_query(values):
    """A graphql call is a read only when its query is literal text in the command: it starts with query or {, holds
    no mutation and nothing the shell fills in ($ outside single quotes, $(...) or backticks). No query, an empty one or
    one read from a file (-F query=@file, --input) is not."""
    if RUN.get("subst") or any(n == "--input" or (n in ("-F", "--field") and "@" in v) for n, v in values):
        return False
    queries = [v.split("=", 1)[1] for n, v in values if v.split("=", 1)[0] == "query" and "=" in v]
    if not queries:
        return False
    for q in queries:
        text = q.strip()
        if not text or not (text.startswith("{") or re.match(r"query\b", text)):
            return False
        if "mutation" in text.lower() or EXP in text or "`" in text:
            return False
    return True


DOCKER_BOOL = {"-D", "--debug", "--tls", "--tlsverify", "-v", "--version", "--help"}


def _container_push(tool, args):
    """docker and podman push. Their global options are many and change, so an option this list does not know may
    take the next word as its value: push right behind it, or behind its possible value, is refused."""
    takes, i = TAKES_VALUE.get(tool, set()), 0
    while i < len(args):
        w = args[i]
        if not w.startswith("-"):
            return w.lower() == "push"
        if w in takes:
            i += 2
        elif "=" in w or w in DOCKER_BOOL:
            i += 1
        else:  # unknown: the next word is the verb or this option's value
            i += 1
            if i < len(args) and not args[i].startswith("-"):
                if args[i].lower() == "push":
                    return True
                i += 1
    return False


GIT_PASS = {"-C", "--git-dir", "--work-tree", "-c"}
UNRESOLVED = object()


def _git_alias(tool, name, args, assigns):
    """The text of a git alias, looked up in the same repository and config the command uses: its -C, --git-dir,
    --work-tree and -c alias./include. options, in the session's folder and in each folder the command cds to.
    "" when there is no such alias. UNRESOLVED when it can not be known: an environment setting that changes git's
    config or repository, --config-env, a value the shell fills in, a folder that is not known, a lookup that fails or
    runs out of time. An alias set earlier in the same command (git config alias.p push) counts."""
    if tool != "git" or not re.match(r"^[A-Za-z0-9][\w.-]*$", name) or name in GIT_OWN:
        return ""
    if name.lower() in RUN.get("defined", {}):
        return RUN["defined"][name.lower()]
    if any(a.startswith("GIT_") for a in assigns) or RUN.get("dirs") is None:
        return UNRESOLVED
    opts, i = [], 0
    while i < len(args) and args[i].startswith("-"):
        w, nxt = args[i], args[i + 1] if i + 1 < len(args) else ""
        flag, _, attached = w.partition("=")
        if flag == "--config-env" or EXP in w or (w in GIT_PASS and EXP in nxt):
            return UNRESOLVED
        if w in GIT_PASS:
            if w != "-c" or re.match(r"(?:alias|include|includeif)\.", nxt, re.I):
                opts += [w, nxt]
            i += 2
            continue
        if flag in ("--git-dir", "--work-tree") and attached:
            opts.append(w)
        i += 2 if w in TAKES_VALUE["git"] else 1
    found = ""
    for folder in RUN["dirs"]:
        key = (folder, tuple(opts), name)
        if key not in RUN["lookups"]:
            left = RUN["deadline"] - time.monotonic()
            if len(RUN["lookups"]) >= MAX_LOOKUPS or left <= 0.2 or not os.path.isdir(folder):
                return UNRESOLVED
            try:
                out = subprocess.run(["git"] + opts + ["config", "--get", "alias." + name], capture_output=True,
                                     text=True, timeout=min(3.0, left - 0.1), cwd=folder, stdin=subprocess.DEVNULL)
                RUN["lookups"][key] = out.stdout.strip() if out.returncode == 0 else (
                    "" if out.returncode == 1 else UNRESOLVED)
            except (OSError, ValueError, subprocess.SubprocessError):
                RUN["lookups"][key] = UNRESOLVED
        value = RUN["lookups"][key]
        if value is UNRESOLVED:
            return UNRESOLVED
        found = found or value
    return found


def _alias_refused(body, tail, depth):
    rest = " ".join(shlex.quote(w) for w in tail)
    if body.startswith("!"):  # a shell alias: !git push, and !git with the words behind it (git p push)
        return refused(body[1:] + " " + rest, depth + 1)
    return refused("git " + body + " " + rest, depth + 1)


def _git_alias_refused(tool, args, rest, depth, assigns=()):
    """git -c alias.p=push p, git config alias.p push, and an alias already in the git config."""
    first = rest[0] if rest else ""
    i = 0
    while i < len(args) - 1:
        if args[i] == "-c" and args[i + 1].lower().startswith("alias.") and "=" in args[i + 1]:
            name, body = args[i + 1][6:].split("=", 1)
            tail = rest[1:] if first.lower() == name.lower() else []
            if _alias_refused(body, tail, depth):
                return True
        i += 1
    if first == "config":
        said = [w for w in rest[1:] if not w.startswith("-")]
        said = said[1:] if said[:1] == ["set"] else said  # git config set alias.p push
        if said and said[0].lower().startswith("alias.") and len(said) > 1:
            RUN.setdefault("defined", {})[said[0][6:].lower()] = said[1]
            if _alias_refused(said[1], [], depth):
                return True
    if not first:
        return False
    if depth > 3:  # an alias inside an alias inside an alias: refused unless git itself owns the word
        return tool == "git" and first not in GIT_OWN and re.match(r"^[A-Za-z0-9][\w.-]*$", first) is not None
    body = _git_alias(tool, first, args[:len(args) - len(rest)], assigns)
    if body is UNRESOLVED:
        return True
    return bool(body) and _alias_refused(body, rest[1:], depth)


def _live_script(path):
    name = os.path.basename(path)
    return bool(SCRIPT.search(name)) and not NOT_LIVE.search(name)


def _state_dir():
    explicit = os.environ.get("FM_STATE_DIR", "").strip()
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    xdg = os.environ.get("XDG_STATE_HOME", "").strip()
    base = xdg if os.path.isabs(xdg) else os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "frontier-mode")


STATE_DIR = _state_dir()


def safe_state_dir(create=False):
    if create and not os.path.lexists(STATE_DIR):
        os.makedirs(os.path.dirname(STATE_DIR) or ".", exist_ok=True)
        try:
            os.mkdir(STATE_DIR, 0o700)
        except FileExistsError:
            pass
    try:
        st = os.lstat(STATE_DIR)
    except OSError:
        return False
    if not stat.S_ISDIR(st.st_mode):
        return False
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        return False
    return not (st.st_mode & (stat.S_IWGRP | stat.S_IWOTH))


def marker_path(session_id):
    name = "".join(ch for ch in str(session_id or "") if ch.isalnum() or ch in "-_")[:80]
    return os.path.join(STATE_DIR, "away-" + (name or "default"))


def on_prompt(data):
    word = (os.environ.get("FM_AWAY_WORD", "") or "away").strip().lower()
    prompt = data.get("prompt")
    if not isinstance(prompt, str):
        return 0
    marker = marker_path(data.get("session_id"))
    if prompt.strip().lower().rstrip(" .!") == word:
        if not safe_state_dir(create=True):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": (
                "[frontier-mode] The away guard could NOT be switched on: its state folder is not private to this user "
                "(FM_STATE_DIR). No command is refused. Tell the user, and follow references/away-mode.md by hand.")}}))
            return 0
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
        os.close(os.open(marker, flags, 0o600))
        text = ("[frontier-mode] Away mode is on. Follow references/away-mode.md: build every unblocked item "
                "on its own branch or worktree, never push, merge to a shared branch, deploy, migrate, change a "
                "live setting or take an open decision. Refused actions go into the one waiting list. When the "
                "user is back, report: landed, waiting on the user, next.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))
    elif prompt.lstrip().startswith("<task-notification>"):
        return 0  # a finished background job is not the user coming back
    elif safe_state_dir() and os.path.lexists(marker):
        os.remove(marker)
    return 0


def on_bash(data):
    if data.get("tool_name") != "Bash":
        return 0
    marker = marker_path(data.get("session_id"))
    if not (safe_state_dir() and os.path.lexists(marker)):
        return 0
    global CWD
    CWD = data.get("cwd") if isinstance(data.get("cwd"), str) else None
    args = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    command = args.get("command")
    if not isinstance(command, str):
        return 0
    own = os.environ.get("FM_AWAY_DENY", "")
    try:
        deny = re.compile(own, re.I) if own else None
    except re.error:
        deny = None
    if deny:
        hit = deny.search(command) is not None
    else:
        try:
            hit = refused(command)
        except TooMuch:
            sys.stderr.write("[frontier-mode away guard] Refused while the user is away: this command is too complex to "
                             "check in time. Split it into smaller commands, or add it to the waiting list for the user.\n")
            return 2
        except Exception:  # a check that breaks refuses while away, it never lets the command through
            sys.stderr.write("[frontier-mode away guard] Refused while the user is away: the check could not read this "
                             "command. Split it into smaller commands, or add it to the waiting list for the user.\n")
            return 2
    if hit:
        sys.stderr.write("[frontier-mode away guard] Refused while the user is away: this command changes "
                         "something shared or live. Add it to the waiting list for the user instead. If the command only "
                         "mentions it in a text, write that text with the file tool (git commit -F file) and run it again.\n")
        return 2
    return 0


def main():
    if os.environ.get("FM_AWAY_GUARD", "1") == "0":
        return 0
    data = json.loads(sys.stdin.read() or "{}")
    if not isinstance(data, dict):
        return 0
    event = data.get("hook_event_name")
    if event == "UserPromptSubmit":
        return on_prompt(data)
    if event == "PreToolUse":
        return on_bash(data)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 0
    sys.exit(code)
