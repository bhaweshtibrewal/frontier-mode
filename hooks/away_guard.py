#!/usr/bin/env python3
"""Away guard (UserPromptSubmit and PreToolUse on Bash).

UserPromptSubmit: when the WHOLE message is the away word (default "away"), an away marker is set
for this session and the agent is pointed at references/away-mode.md. The next message that is not
the away word means the user is back: the marker is cleared.

PreToolUse (Bash): refusals are EXPERIMENTAL and OFF unless FM_AWAY_GUARD=on. Off, every command passes and the agent
is told once per away session that outward actions wait for the user. On, while the marker is set, a command that
matches an outward action is refused (exit 2), with a note to write the command into the user's waiting list
instead. Outside away mode the hook does nothing.

It is a tripwire for ACCIDENTAL outward actions, not a security boundary: interpreters and scripts still run while
away (python3 x.py can do anything), so it never tries to stop somebody who wants around it. Measured on 3,288 real
commands it refuses 47 percent, most of them false (an outward word in a path, note or heredoc; a name built at run
time after a pipe). It does not try to read the shell the way the shell does. It reads the command text like this:
  0. A quoted commit message (git commit -m "...") and a grep pattern are data: each is read as a plain word. Not when
     the span holds $( or a backtick, runs over a line end or the command holds $'...'.
  1. Quotes, backslashes, $'...' escapes, invisible format characters, wide or styled letters and capitals are
     normalised. The text is read three ways: with every $NAME, ${...}, $(...) and backtick part kept, deleted or
     replaced by a space. Each quote level a nested shell would remove is read, and all of it again with every
     backslash escape decoded the way printf and echo -e would. Brace lists ({a,b}, {1..3}) are spelled out last and
     counted before they are built. Words are runs of a-z and 0-9.
  2. Each segment (the text between && ; | a lone & a backtick or a new line; 2>&1, &> and >& are redirects) is
     refused when any of these stands in it, also inside a note or a here-document: push, publish, unpublish, deploy,
     release, merge, migrate, send-pack, http-push; vercel, wrangler or netlify (also ntl, netlify-cli and .js or
     .cmd forms) with anything but their own read commands (vercel ls, wrangler whoami, wrangler deploy --dry-run,
     netlify status and a few more; wrangler dev with any --remote or -r form is refused, and so is a command word
     naming one of these tools in any other form); a read exemption (--dry-run, gh api -X GET) holds only up to the
     next ( ) & ; | of its command; gh with a pr, issue, workflow, run, repo, secret, variable, gist or label word
     that writes; gh api with a write method, or a field (-f, -F, --field, --raw-field, --input) without -X GET;
     graphql with mutation; terraform or tofu with apply or destroy; pulumi up or destroy; kubectl, helm, twine,
     alembic, eas, supabase and hub with their writing words (kubectl get deploy only reads); railway up; docker with
     type=registry; mail, mailx or sendmail in command position (also after sh -c or find -exec). With a shell,
     xargs, parallel, eval or source word in the command a tool and its verb count across segments.
  3. A git command whose subcommand is not one of git's own is refused, because a git alias can hide a push. It is
     read on the quote-free views; a view with each quoted span as one word only clears a hit whose git words all
     have their own subcommand there (git -c user.name="A B" commit is a commit, bash -c 'git p' is refused).
  4. A pipe or redirect mark (| < <<< <( >() anywhere, with a . command or a command name built at run time ($0,
     ${0}, $BASH, $a$b, s$(..), /bin/$(..), a backtick or a brace list) in command position (first word; after ; & |
     ( ) or a newline; after a keyword, assignment, redirect, >| or {fd}>; anywhere after a wrapper word). It is read
     on the quote-free views and on a view where each quoted span is one word part (A="a b" $0). $1 to $9 and
     assignments stay allowed. A plain shell or interpreter after a mark (x | sh, x | python3) is not refused since
     0.6.0: it protected nothing while scripts may run, and it refused about half of all ordinary work. Also refused:
     a %b or \\0NNN escape, or a doubled backslash, next to a shell word, eval, source, $( or a backtick.
  5. Two local forms do not count: "git stash push" and "git merge-base", and only when no shell, xargs, parallel,
     eval or source word stands in the command (echo stash push | xargs -n1 git is a push). Any other word refuses.
False positives are accepted while away: a note that says "push" is refused, the note says how to go on.
What it does not see: a command built at run time from a variable or from encoded text (x | sh runs it), an alias or
function defined earlier, a script or project script (npm run x) whose name says nothing, a builtin that runs a string it is given (x | trap '$0' EXIT, coproc),
other web requests (curl) and tools it does not know. For those the rule in
references/away-mode.md holds. Real protection is branch protection and tokens without write rights.

Environment:
  FM_AWAY_GUARD      on turns command refusals on (experimental); anything else leaves them off. FM_AWAY_DENY
                     and FM_AWAY_DEADLINE only count when it is on
  FM_AWAY_WORD       the away word (default "away")
  FM_AWAY_DENY       a Python regular expression that adds to the built-in rules. Invalid patterns are ignored.
  FM_AWAY_DENY_ONLY  on lets a valid pattern replace the built-in word and git checks. Rule 4 still applies.
  FM_STATE_DIR       folder for the marker (same default as the context guard)
  FM_AWAY_DEADLINE   seconds the check may take (default 2, at most 8, under the hook's 10 second timeout). Over it the
                     command is refused. Rule 4 also holds when FM_AWAY_DENY is set

The check is linear in the length of the command and every loop checks the deadline. A command longer than MAX_WORK characters, with more than
MAX_WRAPPERS wrapper words or MAX_SHELLS shell words or brace lists that spell out too much, is refused while away. So
is a command whose check breaks: a hook that fails or runs out of time would let the command run.

Standard library only. Bad input never blocks outside away mode. When the state folder is unsafe the guard cannot be
switched on, and it says so.
"""
import json
import math
import os
import re
import stat
import sys
import time
import unicodedata

MAX_WORK = 16000       # longest command checked, in characters
MAX_WRAPPERS = 24      # sudo, env, nice, ssh, watch ... words in one command
MAX_SHELLS = 6         # bash, sh, zsh ... words in one command (a deeper nesting is refused)
MAX_VARIANTS = 64      # words one brace list may spell out
DEADLINE = 2.0         # seconds the check may take (FM_AWAY_DEADLINE); a hook that times out would let the command run
DEADLINE_MAX = 8.0     # the hook's own timeout is 10 seconds

OUTWARD = {"push", "publish", "unpublish", "deploy", "release", "merge", "migrate", "send-pack", "http-push"}
# (tools, words): refused when one of the tools and one of the words both stand in one segment.
PAIRS = [({"terraform", "tofu"}, {"apply", "destroy"}), ({"pulumi"}, {"up", "destroy"}),
         ({"kubectl"}, {"apply", "create", "delete", "replace", "patch", "scale", "set", "edit", "rollout"}),
         ({"helm"}, {"install", "upgrade", "uninstall", "rollback"}), ({"twine"}, {"upload"}),
         ({"alembic"}, {"upgrade", "downgrade"}), ({"eas"}, {"submit", "update"}), ({"hub"}, {"pull-request"}),
         ({"graphql"}, {"mutation"}), ({"railway"}, {"up"})]
# gh group -> words that write. Refused when gh, the group and one of its words all stand in the command.
GH_WRITES = {"pr": {"merge", "create", "new", "ready", "close", "reopen", "comment", "review", "edit"},
             "issue": {"create", "new", "comment", "close", "reopen", "edit", "delete", "transfer"},
             "workflow": {"run", "enable", "disable"}, "run": {"rerun", "cancel", "delete"},
             "repo": {"sync", "delete", "archive", "unarchive", "rename", "edit", "create", "new", "fork"},
             "secret": {"set", "delete", "remove"}, "variable": {"set", "delete", "remove"},
             "gist": {"create", "new", "edit", "delete"}, "label": {"create", "edit", "delete", "clone"}}
WRAPPERS = set("sudo doas su runuser env nice nohup timeout gtimeout time command exec eval xargs watch parallel flock "
               "script stdbuf ionice taskset setsid unbuffer chronic caffeinate arch xcrun proxychains proxychains4 "
               "torsocks ssh npx bunx uvx pipx".split())
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
# git's own commands: anything else after git may be an alias and is refused while away.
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
              "write-tree lfs".split())
GIT_VALUE = {"-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix"}  # -C is -c after lowercasing
SEPARATORS = set(";&|()<>`\n")
# Simple expansions: each pattern stops at its own closing mark, so the search stays linear. A $( ) may hold one level
# of plain parentheses ($((1+2)), $(python3 -c 'print(1)')); deeper ones are reached by the repeated passes.
EXPANSION = re.compile(r"\$\{[^{}]*\}|\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|\$[a-z_][a-z0-9_]*|\$[0-9@*#?$!_-]")
BRACE = re.compile(r"\{([^{}\s]*)\}")
CHUNK = re.compile(r"[;&|()<>`\n]|[^\s;&|()<>`]+")
WORD = re.compile(r"[a-z0-9]+")
LOCAL_FORMS = re.compile(r"(?<![a-z0-9])git[ \t]+(?:merge-base|stash[ \t]+push)(?![a-z0-9-])")
# Words that can hand text to git as a command (echo stash push | xargs -n1 git): the local forms do not count then.
FEEDERS = SHELLS | {"xargs", "parallel", "eval", "source"}
CUT = "\x01"  # stands where a quote or backslash was, so $NAME ends there as it does in the shell
# Rule 4: a pipe or redirect mark (| < <<< <( >() anywhere, with a command name built at run time in command position.
FEED_MARK = re.compile(r"[|<]|>\(")
ESCAPE_RUNNERS = SHELLS | {"csh", "tcsh", "ash", "mksh", "yash", "busybox", "source", "eval"}
# Chunks after which a new command starts; words after which the command has not started yet.
COMMAND_BREAK = set(";&|()\n`")
COMMAND_LEAD = {"{", "!", "if", "then", "do", "else", "elif", "while", "until", "builtin", "--"}
FD_NAME = re.compile(r"\{[a-z_][a-z0-9_]*\}")  # {fd}>file names a redirect, it does not start the command
ASSIGNMENT = re.compile(r"[a-z_][a-z0-9_]*\+?=")
POSITIONAL = re.compile(r"\$[1-9][^$`]*")  # $1 or $1} (awk '{print $1}' once quotes are gone)
OCTAL_OR_B = re.compile(r"%[-+ #0-9.]*b|\\0[0-7]")  # printf %b and echo -e \0NNN
DOUBLE_BACKSLASH = "\\\\"
ESCAPES = {"a": "\a", "b": "\b", "e": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}


class TooMuch(Exception):
    """The command is too long, too deep or too tangled to check (or the check ran out of time). It is refused."""


_deadline = [None]


def deadline_seconds():
    """FM_AWAY_DEADLINE when it is a finite number above 0 (at most DEADLINE_MAX), else DEADLINE. nan or inf never
    fire, so they are not used."""
    try:
        value = float(os.environ.get("FM_AWAY_DEADLINE", "").strip() or DEADLINE)
    except ValueError:
        return DEADLINE
    if not math.isfinite(value) or value <= 0:
        return DEADLINE
    return min(value, DEADLINE_MAX)


def arm_deadline():
    _deadline[0] = time.monotonic() + deadline_seconds()


def _tick():
    """Called inside every loop: past the deadline the check stops and the command is refused."""
    if _deadline[0] is not None and time.monotonic() > _deadline[0]:
        raise TooMuch()


def _ansi_escape(text, i):
    """Decode one escape of $'...' starting after the backslash at text[i]. Returns (character, next index)."""
    c = text[i] if i < len(text) else ""
    if c in ESCAPES:
        return ESCAPES[c], i + 1
    for lead, size, base in (("x", 2, 16), ("u", 4, 16), ("U", 8, 16)):
        if c == lead:
            j = i + 1
            while j < len(text) and j < i + 1 + size and text[j] in "0123456789abcdefABCDEF":
                j += 1
            if j == i + 1:
                return "\\" + c, i + 1
            code = int(text[i + 1:j], base)
            return (chr(code) if code < 0x110000 else ""), j
    if c in "01234567":
        j = i
        while j < len(text) and j < i + 3 and text[j] in "01234567":
            j += 1
        return chr(int(text[i:j], 8) & 0xFF), j
    if c == "c" and i + 1 < len(text):
        return chr(ord(text[i + 1]) & 0x1F), i + 2
    return c, i + 1


def _quote_pass(command):
    """One pass of the shell's quote removal: quotes and backslashes dropped, $'...' escapes decoded."""
    out, quote, i, n, steps = [], "", 0, len(command), 0
    while i < n:
        steps += 1
        if not steps & 255:
            _tick()
        c = command[i]
        if quote == "'":
            if c == "'":
                quote = ""
                out.append(CUT)
            else:
                out.append(c)
            i += 1
        elif quote == "$'":
            if c == "'":
                quote = ""
                out.append(CUT)
                i += 1
            elif c == "\\":
                ch, i = _ansi_escape(command, i + 1)
                out.append(ch)
            else:
                out.append(c)
                i += 1
        elif c == "\\":
            if i + 1 < n and command[i + 1] != "\n":  # a line continuation joins, it leaves no mark
                out.append(CUT)
                out.append(command[i + 1])
            i += 2
        elif quote == '"':
            if c == '"':
                quote = ""
                out.append(CUT)
            else:
                out.append(c)
            i += 1
        elif c == "$" and command.startswith("$'", i):
            quote, i = "$'", i + 2
            out.append(CUT)
        elif c == "$" and command.startswith('$"', i):
            quote, i = '"', i + 2
            out.append(CUT)
        elif c in "'\"":
            quote, i = c, i + 1
            out.append(CUT)
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _plain(text):
    """Format characters (zero-width and the like) dropped, then NFKC (wide and styled letters become plain)."""
    text = unicodedata.normalize("NFKC", "".join(ch for ch in text if unicodedata.category(ch) != "Cf"))
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")


def _decode_escapes(command, echo=False):
    """The command with every backslash escape decoded, the way printf would (\\x73, \\163, \\n). With echo, \\0NNN
    reads the way echo -e and printf %b read it (a 0 and up to three more octal digits)."""
    out, i, steps = [], 0, 0
    while i < len(command):
        steps += 1
        if not steps & 255:
            _tick()
        if echo and command.startswith("\\0", i):
            j = i + 2
            while j < len(command) and j < i + 5 and command[j] in "01234567":
                j += 1
            out.append(chr(int(command[i + 2:j] or "0", 8) & 0xFF))
            i = j
        elif command[i] == "\\" and i + 1 < len(command):
            ch, i = _ansi_escape(command, i + 1)
            out.append(ch)
        else:
            out.append(command[i])
            i += 1
    return "".join(out)


def readings(command):
    """The command as plain lower-case texts: after each quote-removal pass (one per level a nested shell would read,
    bash -c "bash -c \\"..\\""), with every quote and backslash still left dropped. The same again with backslash
    escapes decoded first. CUT marks where each quote or backslash stood until the views are made."""
    if len(command) > MAX_WORK or "\\`" in command:  # an escaped backtick re-pairs the others once backslashes go
        raise TooMuch()
    command = command.replace("\\\n", "")  # the shell drops a line continuation before it reads anything else
    texts, starts = [], []
    for start in (command, _decode_escapes(command), _decode_escapes(command, echo=True)):
        if start not in starts:
            starts.append(start)
    for start in starts:
        text = _plain(start)
        for _ in range(MAX_SHELLS + 2):
            _tick()
            new = _quote_pass(text)
            done = new == text
            text = new
            reading = _plain(text.replace("'", CUT).replace('"', CUT).replace("\\", CUT)).lower()
            if reading not in texts:
                texts.append(reading)
            if done:
                break
    return texts


def _strip_expansions(text, repl):
    """Simple expansions deleted (repl "") or spaced out (repl " "). A few passes reach nested ones. Nesting deeper than
    that, or a $(, ${ or backtick left over that no pattern matches, is too tangled to check: refused."""
    for _ in range(8):
        _tick()
        new = EXPANSION.sub(repl, text)
        if new == text:
            break
        text = new
    else:
        raise TooMuch()
    if "$(" in text or "${" in text or "`" in text:
        raise TooMuch()
    return text


def _spell_braces(text):
    """Every chunk with a brace list ({a,b} or {1..3}) followed by each word it spells out."""
    budget = [MAX_WORK * 4]

    def spell(chunk):
        words = [chunk]
        for _ in range(8):
            _tick()
            done = True
            nxt = []
            for w in words:
                _tick()
                m = next((m for m in BRACE.finditer(w) if "," in m.group(1) or ".." in m.group(1)), None)
                if not m:
                    nxt.append(w)
                    continue
                done = False
                inner = m.group(1)
                if "," in inner:
                    items = inner.split(",")
                else:
                    a, _, b = inner.partition("..")
                    b = b.split("..")[0]
                    if a.isdigit() and b.isdigit() and len(a) < 7 and len(b) < 7:  # digits never spell a word
                        lo, hi = int(a), int(b)
                    elif len(a) == 1 and len(b) == 1:
                        lo, hi = ord(a), ord(b)
                    else:
                        lo = hi = None
                    if lo is None:
                        items = [inner]
                    elif abs(hi - lo) + 1 + len(nxt) > MAX_VARIANTS:  # counted before anything is built
                        raise TooMuch()
                    else:
                        step = 1 if hi >= lo else -1
                        items = [str(k) if a.isdigit() else chr(k) for k in range(lo, hi + step, step)]
                if len(items) + len(nxt) > MAX_VARIANTS:
                    raise TooMuch()
                for item in items:
                    nxt.append(w[:m.start()] + item + w[m.end():])
            words = nxt
            if done:
                break
        else:
            raise TooMuch()  # brace lists nested deeper than the loop spells out
        budget[0] -= sum(len(w) + 1 for w in words)
        if budget[0] < 0:
            raise TooMuch()
        return " ".join(words) if len(words) > 1 else chunk

    return "".join(spell(c) if "{" in c else c for c in re.split(r"(\s+)", text))


def _views(text):
    """The views of one reading: expansions kept, deleted and spaced out, each with the CUT marks still in place while
    the expansions are found and with them taken out first (a mark from one quote level must not split the next)."""
    views = []
    for base in (text, text.replace(CUT, "")):
        for v in (base, _strip_expansions(base, ""), _strip_expansions(base, " ")):
            _tick()
            v = v.replace(CUT, "")
            if v not in views:
                views.append(v)
    return views


def _gh_api_writes(chunks):
    """True when a gh api option asks for a write: a field, an input file or a method other than GET."""
    fields = get = False
    for k, c in enumerate(chunks):
        if c.startswith(("--field", "--raw-field", "--input")):
            fields = True
        if c == "--method" or c.startswith("--method="):
            value = c[9:] if "=" in c else (chunks[k + 1] if k + 1 < len(chunks) else "")
            if value != "get":
                return True
            get = True
        elif c.startswith("-") and not c.startswith("--"):
            for j, ch in enumerate(c[1:], 1):  # a cluster like -ixpost or -fbase=main
                if ch == "f":
                    fields = True
                    break
                if ch == "x":
                    value = c[j + 1:].lstrip("=") or (chunks[k + 1] if k + 1 < len(chunks) else "")
                    if value != "get":
                        return True
                    get = True
                    break
                if not ch.isalpha():
                    break
    return fields and not get


def _git_unknown(chunks, names=()):
    """True when a git command's subcommand is not one of git's own (it may be an alias of push)."""
    for i, c in enumerate(chunks):
        if not i & 255:
            _tick()
        if c != "git" and not c.endswith("/git"):
            continue
        j = i + 1
        while j < len(chunks) and chunks[j] not in SEPARATORS and chunks[j].startswith("-"):
            j += 2 if chunks[j] in GIT_VALUE else 1
        if j < len(chunks) and chunks[j] not in SEPARATORS and chunks[j] not in GIT_OWN:
            return True
        if (j == len(chunks) or chunks[j] in SEPARATORS) and FEEDERS & set(names):  # xargs git: its words come later
            return True
    return False


def _escape_trick(command, views):
    """A %b or \\0NNN escape next to a shell word, eval, source, $( or a backtick, or a doubled backslash next to a
    shell word: text that spells a word only when something runs it."""
    flat = command.replace("'", "").replace('"', "")
    if not (OCTAL_OR_B.search(flat) or DOUBLE_BACKSLASH in flat):
        return False
    shell = False
    for v in views:
        _tick()
        if ESCAPE_RUNNERS & {os.path.basename(c) for c in CHUNK.findall(v)}:
            shell = True
            break
    if OCTAL_OR_B.search(flat) and (shell or "$(" in command or "`" in command):
        return True
    return shell and DOUBLE_BACKSLASH in flat


def _all_views(command):
    views = []
    for text in readings(command):
        _tick()
        views.extend(v for v in _views(text) if v not in views)
    return views


def _expanded(command):
    views = _all_views(command)
    return views, [_spell_braces(v) for v in views if "{" in v]  # brace lists may refuse as too much


def _command_words(view):
    """The chunks of a view (quotes already gone) that stand where a command starts: the first chunk, the chunk after
    ; & | ( ) a newline or a backtick,
    after { ! if then do else elif while until builtin or an assignment, and every chunk after a wrapper word (sudo,
    env, xargs ...) in the same command, with no option parsing. A redirect (2>&1 >f <f) does not start the command.
    A backtick in command position is kept as a word too. No quote is tracked: a quoted ( or | also starts a
    command here, which refuses more but never hides one."""
    shell = find = False
    words, start, wrapped, target, prev = [], True, False, False, ""
    for i, raw in enumerate(CHUNK.findall(view)):
        if not i & 255:
            _tick()
        c, prev_chunk, prev = raw, prev, raw
        if target and raw in ("<", ">", "&"):
            continue
        if raw == "|" and prev_chunk == ">":  # >| is a redirect, not a pipe
            continue
        if raw in COMMAND_BREAK:
            if raw == "`" and (start or wrapped) and not target:
                words.append(raw)
            shell = find = False
            start, wrapped, target = True, False, False
            continue
        if raw in ("<", ">"):
            target = True
            continue
        if target:
            target = False
            continue
        if start or wrapped:
            words.append(c)
        if start and (c in COMMAND_LEAD or ASSIGNMENT.match(c) or c.isdigit() or FD_NAME.fullmatch(c)):
            continue
        if (start or wrapped) and os.path.basename(c) in WRAPPERS:
            wrapped = True
        if start or wrapped:
            name = os.path.basename(c)
            shell = name in ESCAPE_RUNNERS or name in {"posh", "pdksh", "nu", "pwsh"}
            find = find or name == "find"
        start = bool((shell and re.fullmatch(r"-[a-z]*c[a-z]*", c)) or
                     (find and c in {"-exec", "-execdir", "-ok", "-okdir"}))
    return words


def _built(word):
    """A command name built at run time: $0, ${0}, $BASH, $a$b, a word with ${ or a backtick in it, a word that ends
    in $ (the view splits s$(..) and /bin/$(..) at the parenthesis), or a brace list ({$0,}, {.,}) that spells one.
    $1 to $9 and assignments (n=$(..)) stay allowed."""
    if ASSIGNMENT.match(word):
        return False
    if "`" in word or any("," in m.group(1) or ".." in m.group(1) for m in BRACE.finditer(word)):
        return True
    if POSITIONAL.fullmatch(word):
        return False
    return word.startswith("$") or word.endswith("$") or "${" in word


def _builds(views):
    """True when a . command or a command name built at run time stands in command position in any view."""
    return any(w == "." or _built(w) for v in views for w in _command_words(v))


def _quote_view(command):
    """The command with each quoted span and each backslash pair made one word part, so a quoted blank does not split
    a word: -c user.name="A B" reads as one value and A="a b" $0 keeps $0 in command position. Each span becomes q
    (a quoted $0 or backtick is seen by the other views). None when a quote is left open (a heredoc body or a
    comment with an apostrophe): the other views are read then."""
    command = command.replace("\\\n", "")
    out, i, n, steps = [], 0, len(command), 0
    while i < n:
        steps += 1
        if not steps & 255:
            _tick()
        c = command[i]
        if c == "\\":
            out.append("q")
            i += 2
            continue
        if c in "'\"" or command.startswith(("$'", '$"'), i):
            start = i + 1 if c == "$" else i
            close, j = command[start], start + 1
            while j < n and command[j] != close:
                j += 2 if command[j] == "\\" and (close == '"' or c == "$") else 1
            if j >= n:
                return None
            out.append("q")
            i = j + 1
            continue
        out.append(c)
        i += 1
    return _plain("".join(out)).lower()


def _feeds(command, views, spelled):
    """The escape rule, then rule 4: a mark (| < <<< <( >() in any view and a . command or a command name built at
    run time in command position in any view (also on the quoted-span view). Both also hold when FM_AWAY_DENY replaces
    the word list. A shell or interpreter word after a pipe is not refused: python3 x.py may run anything while away,
    so refusing x | sh protected nothing and refused most ordinary work."""
    if _escape_trick(command, views):
        return True
    if not any(FEED_MARK.search(v) for v in views):
        return False
    quoted = _quote_view(command)
    return _builds(views + spelled + ([quoted] if quoted is not None else []))


def feeds_text(command):
    return _feeds(command, *_expanded(command))


# Subcommands of deploy tools that only read. Bare vercel deploys, and so does vercel with a word it does not know (a
# path), so only its own read commands pass. wrangler dev --remote uploads a preview and is refused.
CLI_READS = {
    "vercel": {"--version", "-v", "--help", "help", "ls", "list", "whoami", "inspect", "logs"},
    "wrangler": {"--version", "-v", "--help", "help", "whoami", "dev"},
    "netlify": {"--version", "--help", "help", "status"},
}
CLI_ALIASES = {"ntl": "netlify", "netlify-cli": "netlify"}
CLI_WORDS = set(CLI_READS) | set(CLI_ALIASES)
# A lone & (background) ends a command like ; does. 2>&1, &> and >& are redirects and && is its own break. A & glued
# on both sides (a=1&b=2 in a URL) does not split, so a write option after it still counts.
SEGMENT_BREAK = re.compile(r"&&|(?<![<>&|])&(?![&>])(?:(?<=\s&)|(?=\s|$))|[;|`\n]+")


def _cli_tool(name):
    """The deploy tool a command name stands for: netlify-cli@17, ntl.cmd and netlify.js are all netlify."""
    name = name.split("@")[0]
    for suffix in (".js", ".cmd"):
        if name.endswith(suffix):
            name = name[:-len(suffix)]
    return CLI_ALIASES.get(name, name)


def _invocation(chunks, i):
    """The chunks of the command that starts at chunks[i], up to the next ( ) & ; | newline or backtick. A & next to
    < or > (2>&1, &>, >&) is a redirect and does not end it."""
    j = i + 1
    while j < len(chunks):
        c = chunks[j]
        if c == "&" and (chunks[j - 1] in ("<", ">") or chunks[j + 1:j + 2] == [">"]):
            j += 1
            continue
        if c in COMMAND_BREAK:
            break
        j += 1
    return chunks[i:j]


def _before_comment(call):
    """The part of an invocation before a word that starts with #: an exemption word after it never counts. Flags that
    refuse are still read over the whole invocation, so a quoted or escaped # can never hide them."""
    cut = next((k for k, c in enumerate(call) if c.startswith("#")), len(call))
    return call[:cut]


def _remote(args):
    """wrangler dev with --remote, --remote=<anything but false>, -r or a short flag cluster holding r (-rl)."""
    return any(c == "--remote" or (c.startswith("--remote=") and c != "--remote=false")
               or (re.match(r"-[a-z0-9]*r", c) and c != "-r=false") for c in args)


def _segment_refused(view, feeders):
    """One command segment (the text between && ; | a lone & a backtick or a new line) of a view."""
    _tick()
    chunks = CHUNK.findall(view)
    names = [os.path.basename(c) for c in chunks]
    if "docker" in names and any("type=registry" in c for c in chunks):
        return True
    # Fail closed: a command word that names a deploy tool (wrangler.bat, vercel.exe) but is not one of the forms read
    # below is refused, since its read commands cannot be recognised.
    for word in _command_words(view):
        name = os.path.basename(word)
        if set(WORD.findall(name)) & CLI_WORDS and _cli_tool(name) not in CLI_READS:
            return True
    # Remove only the local verb. Other outward actions still count. Each exemption holds for its own invocation only.
    for i, name in enumerate(names):
        tool = _cli_tool(name)
        if tool not in CLI_READS:
            continue
        call = _invocation(chunks, i)
        verb = call[1] if len(call) > 1 else ""
        if verb in CLI_READS[tool] and not (verb == "dev" and _remote(call[2:])):
            continue
        if tool == "wrangler":
            if call[1:3] == ["deployments", "list"] or call[1:4] == ["d1", "migrations", "list"]:
                continue
            dry = [k for k, c in enumerate(_before_comment(call)) if c == "--dry-run"]
            if verb == "deploy" and dry and all(call[k + 1:k + 2] not in (["false"], ["0"]) for k, c in enumerate(call)
                                                if c == "--dry-run"):
                chunks[i + 1] = ""
                continue
        return True
    if "kubectl" in names:  # kubectl get deploy, get deploy/x, describe deploy x: the resource name, not an action
        for i, chunk in enumerate(chunks[1:], 1):
            if chunks[i - 1] in ("get", "describe") and chunk.split("/")[0].split(",")[0] == "deploy":
                chunks[i] = ""
    # A GET endpoint can itself end in /merge. The method and fields decide whether it writes.
    # The first command only, and only up to its end: a GET there says nothing about a later gh api.
    if names[:2] == ["gh", "api"]:
        call = _invocation(chunks, 0)
        if not _gh_api_writes(call) and not _gh_api_writes(_before_comment(call)):
            chunks = [c[:-6] if k < len(call) and c.endswith("/merge") else c for k, c in enumerate(chunks)]
    view = " ".join(chunks)
    tokens = WORD.findall(view)
    words = set(tokens) | {a + "-" + b for a, b in zip(tokens, tokens[1:])}
    # The two local forms do not count (every other word does). They count again when a feeder stands anywhere.
    rest = tokens if feeders else WORD.findall(LOCAL_FORMS.sub(" git ", view))
    if (set(rest) | {a + "-" + b for a, b in zip(rest, rest[1:])}) & OUTWARD:
        return True
    if any(words & tools and words & verbs for tools, verbs in PAIRS):
        return True
    mailers = {"mail", "mailx", "sendmail"}
    if words & mailers and any(os.path.basename(c) in mailers for c in _command_words(view)):
        return True
    if "supabase" in words and words & {"migration", "migrations"} and words & {"up", "down"}:
        return True
    if "gh" in words:
        if any(group in words and words & verbs for group, verbs in GH_WRITES.items()):
            return True
        if "api" in words and (_gh_api_writes(chunks) or _gh_api_writes(_before_comment(chunks)) or any(
                _gh_api_writes(_invocation(chunks, k)) for k, n in enumerate(names) if n == "gh")):
            return True
    return False


def _view_refused(view):
    _tick()
    names = [os.path.basename(c) for c in CHUNK.findall(view)]
    if sum(c in WRAPPERS for c in names) > MAX_WRAPPERS or sum(c in SHELLS for c in names) > MAX_SHELLS:
        raise TooMuch()
    words = set(WORD.findall(view))
    feeders = words & FEEDERS
    # With a feeder (echo apply | xargs terraform) a tool and its verb may stand in different segments.
    if feeders and any(words & tools and words & verbs for tools, verbs in PAIRS):
        return True
    return any(_segment_refused(part, feeders) for part in SEGMENT_BREAK.split(view) if part.strip())


def _git_words(chunks):
    return sum(1 for c in chunks if c == "git" or c.endswith("/git"))


def _git_refused(command, views):
    """Rule 3 on every quote-free view. The quoted-span view only clears a hit (git -c user.name="A B" commit has
    commit as its subcommand): when it holds at least as many git words as the view that hit and each of them has one
    of git's own subcommands. It can only lose git words, never gain them (bash -c 'git p' reads bash -c q there)."""
    most = -1
    for v in views:
        chunks = CHUNK.findall(v)
        if _git_unknown(chunks, [os.path.basename(c) for c in chunks]):
            most = max(most, _git_words(chunks))
    if most < 0:
        return False
    quoted = _quote_view(command)
    if quoted is None:
        return True
    chunks = CHUNK.findall(quoted)
    return _git_words(chunks) < most or _git_unknown(chunks, [os.path.basename(c) for c in chunks])


# Literal arguments that are only data: a quoted commit message (git commit -m "...") and a grep pattern. They are
# read on the raw command before quotes are removed and replaced by a plain word. A span that holds $( or a
# backtick, spans a line (a # comment with an apostrophe can pair with a quote lines later) or sits in a command
# with $'...' (whose \' the pattern below does not read) is never replaced.
ARGUMENT = re.compile(r"""'(?:[^']*)'|"(?:[^"\\]|\\.)*"|\\.|[;&|()\n`]|[^\s'"\\;&|()`]+""")
GIT_MESSAGE = re.compile(r"-[a-z]*m|--message=?")


def _mask_literals(command):
    if "$'" in command:
        return command
    parts, args, last = [], [], 0
    for i, match in enumerate(ARGUMENT.finditer(command)):
        if not i & 255:
            _tick()
        token = match.group()
        if token in COMMAND_BREAK:
            args.clear()
            continue
        quoted = token[0] in "'\""
        if not quoted and not (token.isalnum() and args and (args[0] == "grep" or args[-1] == "--grep")):
            args.append(os.path.basename(token))
            continue
        glued = match.start() > 0 and not command[match.start() - 1].isspace()
        git = args[:1] == ["git"]
        message = bool(git and "commit" in args and args and GIT_MESSAGE.fullmatch(args[-1]))
        # Plain grep runs nothing it is given. git grep -O<pager> does, so a glued git value is left alone.
        pattern = args[:1] == ["grep"] or (git and args[-1:] in (["--grep"], ["--grep="]))
        pattern = pattern or (git and "grep" in args and not glued)
        if quoted and ("\n" in token or "$(" in token or "`" in token) or not (message or pattern):
            args.append(token)
            continue
        parts.extend((command[last:match.start()], "q"))
        last = match.end()
        args.append("q")
    return "".join(parts) + command[last:]


def refused(command):
    """True when the command holds an outward word, a git subcommand that is not git's own or trips rule 4. Raises
    TooMuch when the command is too long or too deep to check: the caller refuses then."""
    views, spelled = _expanded(command)
    if _feeds(command, views, spelled):
        return True
    masked = _mask_literals(command)
    if masked != command:
        views, spelled = _expanded(masked)
    return any(_view_refused(v) for v in views + spelled) or _git_refused(masked, views + spelled)


def _state_dir():
    explicit = os.environ.get("FM_STATE_DIR", "").strip()
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    xdg = os.environ.get("XDG_STATE_HOME", "").strip()
    base = xdg if os.path.isabs(xdg) else os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "frontier-mode")


STATE_DIR = None  # set under the fail-open boundary in __main__, so a bad FM_STATE_DIR or cwd never crashes the hook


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


def marker_path(session_id, prefix="away-"):
    name = "".join(ch for ch in str(session_id or "") if ch.isalnum() or ch in "-_")[:80]
    return os.path.join(STATE_DIR, prefix + (name or "default"))


def note_path(session_id):
    return marker_path(session_id, "awaynote-")  # the "guard is off" note was given in this away session


def refusals_on():
    """Refusals are experimental and off unless FM_AWAY_GUARD is on."""
    return os.environ.get("FM_AWAY_GUARD", "").strip().lower() == "on"


def _drop_note(session_id):
    try:
        os.remove(note_path(session_id))
    except OSError:
        pass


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
        _drop_note(data.get("session_id"))
        text = ("[frontier-mode] Away mode is on. Follow references/away-mode.md: build every unblocked item "
                "on its own branch or worktree, never push, merge to a shared branch, deploy, migrate, change a "
                "live setting or take an open decision. Refused actions go into the one waiting list. When the "
                "user is back, report: landed, waiting on the user, next.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))
    elif prompt.lstrip().startswith("<task-notification>"):
        return 0  # a finished background job is not the user coming back
    elif safe_state_dir() and os.path.lexists(marker):
        os.remove(marker)
        _drop_note(data.get("session_id"))
    return 0



def on_bash(data):
    if data.get("tool_name") != "Bash":
        return 0
    marker = marker_path(data.get("session_id"))
    if not (safe_state_dir() and os.path.lexists(marker)):
        return 0
    if not refusals_on():
        try:  # once per away session; O_EXCL keeps it once when commands run side by side
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            os.close(os.open(note_path(data.get("session_id")), flags, 0o600))
        except OSError:
            return 0
        text = ("[frontier-mode] Away mode is on but the away guard is off (experimental, FM_AWAY_GUARD=on turns it "
                "on): no command is refused. Outward actions (push, deploy, publish, release, merge, migrate, sends) "
                "must wait for the user by references/away-mode.md.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}))
        return 0
    # Away from here on: anything that breaks the check refuses, it never lets the command through.
    try:
        arm_deadline()
        args = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
        command = args.get("command")
        if not isinstance(command, str):
            return 0
        if len(command) > MAX_WORK:  # before either matcher, so padding never hides a command from FM_AWAY_DENY
            raise TooMuch()
        own = os.environ.get("FM_AWAY_DENY", "")
        try:
            deny = re.compile(own, re.I) if own else None
        except re.error:
            deny = None
        only = deny is not None and os.environ.get("FM_AWAY_DENY_ONLY", "").strip().lower() == "on"
        hit = (deny is not None and deny.search(command) is not None) or (feeds_text(command) if only else refused(command))
    except TooMuch:
        sys.stderr.write("[frontier-mode away guard] Refused while the user is away: this command is too long, too "
                         "deeply nested or too tangled to check. Split it into smaller commands, or add it to the waiting list for "
                         "the user.\n")
        return 2
    except Exception:
        sys.stderr.write("[frontier-mode away guard] Refused while the user is away: the check could not read this "
                         "command. Split it into smaller commands, or add it to the waiting list for the user.\n")
        return 2
    if hit:
        sys.stderr.write("[frontier-mode away guard] Refused while the user is away: this command holds a word that "
                         "pushes, merges, publishes, deploys or changes something shared or live (or a git subcommand "
                         "that may be an alias). Add it to the waiting list for the user instead. If the word is only in "
                         "a text (a commit message, a note), write that text with the file tool and pass the file "
                         "(git commit -F file). For a git alias, run the command it stands for.\n")
        return 2
    return 0


def main():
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
        STATE_DIR = _state_dir()
        code = main()
    except Exception:
        code = 0  # the away marker was never read, so the user is not known to be away: never block
    sys.exit(code)
