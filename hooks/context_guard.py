#!/usr/bin/env python3
"""Context guard (UserPromptSubmit, PostToolUse and PreToolUse on Agent or Task).

Reads the current context size from the session transcript. The first time it reaches the
wrap-up threshold, it tells the agent to save its state and then keep working. It re-arms
once the context falls well below the threshold again (after a compaction).

On PreToolUse for a helper launch it can also refuse two costly launches (exit 2, reason on stderr):
  - a fork (subagent_type "fork") while the context is above FM_FORK_MAX, because a fork carries
    the whole parent history
  - any helper launch above FM_BLOCK_AT unless a resume point was written in the last
    FM_MARKER_TTL_MIN minutes: .crew/context/resume.md, or handoff.md in the session folder or a task folder up to
    two levels below it. An untouched template (placeholders in <...> or the crew_check starter text) does not count.

Set the client's auto-compact window ABOVE FM_WRAP_AT (wrap at about 75 percent of it) so state is
saved before any compaction.

Environment:
  FM_CONTEXT_GUARD   set to 0 to turn the hook off
  FM_WRAP_AT         tokens that trigger the wrap-up (default 140000)
  FM_REARM_AT        tokens below which the guard re-arms (default 60 percent of FM_WRAP_AT)
  FM_CONTEXT_BLOCK   set to 0 to turn off the two launch refusals only
  FM_FORK_MAX        largest context a fork may start from (default 70 percent of FM_WRAP_AT)
  FM_BLOCK_AT        context above which helper launches need a fresh resume point (default 0 = off)
  FM_MARKER_TTL_MIN  minutes a written resume point counts as fresh (default 30)
  FM_STATE_DIR       folder for the small per-session marker. Default: $XDG_STATE_HOME/frontier-mode
                      when XDG_STATE_HOME is an absolute path, else ~/.local/state/frontier-mode.

The state folder is created with mode 0700. Before any marker is read, written or removed, the
folder must be a real directory (not a symlink) owned by the current user with no group or other
write bit; otherwise the hook stays silent. Markers are written with O_NOFOLLOW and mode 0600.

Standard library only. Fails open: any error prints nothing and exits 0.
"""
import json
import os
import re
import stat
import sys

TAIL_BYTES = 2 * 1024 * 1024


def _int_env(name, default):
    """A whole number. 300000, 300,000, 300_000 and 300k are the same. Anything else: the default."""
    raw = re.sub(r"(?<=\d)[,_ ](?=\d{3})", "", os.environ.get(name, "").strip().lower())
    m = re.fullmatch(r"(\d+)(k?)", raw)
    return int(m.group(1)) * (1000 if m.group(2) else 1) if m else default


WRAP_AT = _int_env("FM_WRAP_AT", 140000)
REARM_AT = _int_env("FM_REARM_AT", int(WRAP_AT * 0.6))
FORK_MAX = _int_env("FM_FORK_MAX", int(WRAP_AT * 0.7))
BLOCK_AT = _int_env("FM_BLOCK_AT", 0)
MARKER_TTL_MIN = _int_env("FM_MARKER_TTL_MIN", 30)


def _state_dir():
    explicit = os.environ.get("FM_STATE_DIR", "").strip()
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    xdg = os.environ.get("XDG_STATE_HOME", "").strip()
    base = xdg if os.path.isabs(xdg) else os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "frontier-mode")


STATE_DIR = _state_dir()


def last_context_tokens(path):
    """Input plus cache tokens of the last main-thread assistant message, or None."""
    size = os.path.getsize(path)
    start = max(0, size - TAIL_BYTES)
    with open(path, "rb") as fh:
        fh.seek(start)
        lines = fh.read().split(b"\n")
    if start > 0 and lines:
        lines = lines[1:]  # first line may be cut in the middle
    for raw in reversed(lines):
        if b'"usage"' not in raw:
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        total = _main_thread_tokens(obj)
        if total:
            return total
    return None


USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def _main_thread_tokens(obj):
    """Prompt-side tokens of one transcript record, or 0 when it is not a main-thread reply."""
    if not isinstance(obj, dict):
        return 0
    if obj.get("isSidechain") or obj.get("type") != "assistant":
        return 0  # helper traffic and user records do not count
    message = obj.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if not isinstance(usage, dict):
        return 0
    return sum(int(usage[k]) for k in USAGE_KEYS if isinstance(usage.get(k), (int, float)))


def safe_state_dir(create=False):
    """True when STATE_DIR is a private real directory of this user (created 0700 when asked)."""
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
        return False  # a symlink or a file is refused
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        return False
    if st.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        return False
    return True


def write_marker(path, text):
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)


def marker_path(session_id):
    name = "".join(ch for ch in str(session_id or "") if ch.isalnum() or ch in "-_")[:80]
    return os.path.join(STATE_DIR, "wrapped-" + (name or "default"))


def wrap_text(tokens):
    k = lambda n: "%dk" % int(round(n / 1000.0))
    return (
        "[frontier-mode context guard] Context is at about %s tokens (wrap-up threshold %s). "
        "Run the wrap-up now, then KEEP WORKING on the task:\n"
        "1. For every task folder touched this session, update Memory.md (Current state) and add a dated "
        "entry at the top of updates.md. If the project has .crew/context/, update state.md and updates.md there too.\n"
        "2. Write the resume point in handoff.md (and .crew/context/resume.md when present): the next step, open "
        "items, paths and how to verify.\n"
        "3. Save work in progress. Commit only on a local branch the user owns and only where the project's "
        "rules allow it. Never push or deploy as part of a wrap-up.\n"
        "4. Do not stop and do not ask the user to open a new session. Continue the task right after the "
        "wrap-up. After any later compaction, start again from Memory.md and handoff.md."
        % (k(tokens), k(WRAP_AT))
    )


TEMPLATE_LINES = {"# resume point", "# handoff", "the exact next step, the files to open first and how to verify."}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}


def _written(path):
    """True when the file holds at least one real line: not a heading, not a <placeholder>, not starter text."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read(20000)
    except OSError:
        return False
    for line in text.splitlines():
        s = line.strip().lstrip("-* ").strip()
        if not s or s.startswith("#") or s.lower() in TEMPLATE_LINES or re.fullmatch(r"(?:[\w ]+:\s*)?<[^>]*>\.?", s):
            continue
        return True
    return False


def _resume_candidates(cwd):
    yield os.path.join(cwd, ".crew", "context", "resume.md")
    yield os.path.join(cwd, "handoff.md")
    seen = 0
    for top in sorted(os.listdir(cwd)):
        first = os.path.join(cwd, top)
        if top in SKIP_DIRS or top.startswith(".") or not os.path.isdir(first) or os.path.islink(first):
            continue
        yield os.path.join(first, "handoff.md")
        for sub in sorted(os.listdir(first))[:200]:
            seen += 1
            second = os.path.join(first, sub)
            if seen > 2000:
                return  # a huge tree: stop looking rather than slow the session
            if sub not in SKIP_DIRS and not sub.startswith(".") and os.path.isdir(second) and not os.path.islink(second):
                yield os.path.join(second, "handoff.md")


def fresh_resume_point(cwd):
    """True when a written resume file was saved in the last MARKER_TTL_MIN minutes (see the module note)."""
    if not (isinstance(cwd, str) and os.path.isdir(cwd)):
        return False
    import time
    now = time.time()
    for path in _resume_candidates(cwd):
        try:
            if now - os.path.getmtime(path) <= MARKER_TTL_MIN * 60 and _written(path):
                return True
        except OSError:
            continue
    return False


def launch_check(data, tokens):
    """Reason to refuse a helper launch, or None."""
    if os.environ.get("FM_CONTEXT_BLOCK", "1") == "0":
        return None
    if data.get("tool_name") not in ("Agent", "Task"):
        return None
    args = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    k = lambda n: "%dk" % int(round(n / 1000.0))
    if str(args.get("subagent_type", "")).strip().lower() == "fork" and FORK_MAX and tokens > FORK_MAX:
        return ("[frontier-mode context guard] Refused: a fork carries this session's whole history (about %s "
                "tokens, fork limit %s). Brief a fresh helper with a short task card instead." % (k(tokens), k(FORK_MAX)))
    if BLOCK_AT and tokens > BLOCK_AT and not fresh_resume_point(data.get("cwd")):
        return ("[frontier-mode context guard] Refused: context is about %s tokens (launch limit %s). Write the "
                "resume point first (.crew/context/resume.md or handoff.md), then launch again." % (k(tokens), k(BLOCK_AT)))
    return None


def main():
    if os.environ.get("FM_CONTEXT_GUARD", "1") == "0":
        return 0
    data = json.loads(sys.stdin.read() or "{}")
    if not isinstance(data, dict):
        return 0
    event = data.get("hook_event_name")
    path = data.get("transcript_path")
    if event not in ("UserPromptSubmit", "PostToolUse", "PreToolUse"):
        return 0
    if not (isinstance(path, str) and os.path.isfile(path)):
        return 0
    tokens = last_context_tokens(path)
    if tokens is None:
        return 0
    if event == "PreToolUse":
        reason = launch_check(data, tokens)
        if reason:
            sys.stderr.write(reason + "\n")
            return 2
        return 0
    marker = marker_path(data.get("session_id"))
    if tokens < REARM_AT:
        if safe_state_dir() and os.path.lexists(marker):
            os.remove(marker)  # removes a planted link itself, never its target
        return 0
    if tokens < WRAP_AT:
        return 0
    if not safe_state_dir(create=True):
        return 0  # unsafe state folder: stay silent rather than warn every turn
    if os.path.lexists(marker):
        return 0
    write_marker(marker, str(tokens))
    out = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": wrap_text(tokens)}}
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 0
    sys.exit(code)
