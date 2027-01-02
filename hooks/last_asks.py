#!/usr/bin/env python3
"""Last asks (Stop and UserPromptSubmit).

Stop: when the reply that ends a turn hands the user commands or questions, they are written to one
small per-session file. Commands are fenced blocks marked as shell (bash, sh, shell, zsh, console); an
unmarked or other fence is a sample, not a command. Questions are the "Next (you):" line with its list
and lines ending in "?" near the end of the reply (the last CLOSING_LINES lines of prose, no headings or
quotes). A reply with neither leaves the file as it was. A reply whose Next (you) says nothing or none
clears it: nothing waits on the user any more.

UserPromptSubmit: when the WHOLE message is the reprint word (default "again"), the saved file is
shown to the user word for word and the prompt is not sent on, so no new reasoning is spent. With no
saved file the message passes through as normal.

Environment:
  FM_LAST_ASKS       set to 0 to turn the hook off
  FM_AGAIN_WORD      the reprint word (default "again")
  FM_STATE_DIR       folder for the per-session file (same default as the context guard)

The state folder must be a private real directory of this user (0700, not a symlink); files are
written with O_NOFOLLOW and mode 0600. Standard library only. Fails open.
"""
import json
import os
import re
import stat
import sys

TAIL_BYTES = 2 * 1024 * 1024
MAX_SAVED = 8000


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


def asks_path(session_id):
    name = "".join(ch for ch in str(session_id or "") if ch.isalnum() or ch in "-_")[:80]
    return os.path.join(STATE_DIR, "asks-" + (name or "default") + ".md")


def last_text(data):
    text = data.get("last_assistant_message")
    if isinstance(text, str) and text.strip():
        return text
    path = data.get("transcript_path")
    if not (isinstance(path, str) and os.path.isfile(path)):
        return ""
    size = os.path.getsize(path)
    start = max(0, size - TAIL_BYTES)
    with open(path, "rb") as fh:
        fh.seek(start)
        lines = fh.read().decode("utf-8", errors="replace").splitlines()
    if start > 0 and lines:
        lines = lines[1:]
    for raw in reversed(lines):
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(obj, dict) or obj.get("type") != "assistant" or obj.get("isSidechain"):
            continue
        parts = (obj.get("message") or {}).get("content") or []
        if isinstance(parts, str):
            return parts
        joined = "\n".join(b["text"] for b in parts
                           if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
        if joined.strip():
            return joined
    return ""


FENCE = re.compile(r"```(?:bash|sh|shell|zsh|console)[ \t]*\n(.*?)```", re.S)
ANY_FENCE = re.compile(r"```[^\n]*\n.*?```", re.S)
CLOSING_LINES = 8
NOTHING = re.compile(r"(?i)^\W*next \(you\):\W*(nothing|none)\b[^?]*$")


def extract(text):
    """Commands and questions handed to the user as Markdown (empty when there are none)."""
    commands = [m.group(1).rstrip() for m in FENCE.finditer(text) if m.group(1).strip()]
    lines = [line.strip() for line in ANY_FENCE.sub("", text).splitlines() if line.strip()]
    questions, closing = [], len(lines) - CLOSING_LINES
    for idx, s in enumerate(lines):
        label = re.match(r"(?i)^(?:[-*]\s*)?(?:\*\*)?next \(you\):(?:\*\*)?\s*(.*)$", s)
        if label:
            if not re.match(r"(?i)\W*(nothing|none)?\W*$", label.group(1)):
                questions.append(s)
            for item in lines[idx + 1:]:
                if not re.match(r"^([-*]|\d+[.)])\s+\S", item):
                    break
                questions.append(item)
        elif s.endswith("?") and len(s) > 3 and idx >= closing and not s.startswith(("#", ">", "|")) and s not in questions:
            questions.append(s)
    if not commands and not questions:
        return ""
    out = []
    if commands:
        out.append("Commands waiting on you:")
        out.extend("```\n%s\n```" % c for c in commands)
    if questions:
        out.append("Open questions:")
        out.extend(questions)
    text = "\n".join(out)
    return text if len(text) <= MAX_SAVED else text[:MAX_SAVED] + "\n[cut here: %d more characters are in the reply above]" % (
        len(text) - MAX_SAVED)


def nothing_waits(text):
    return any(NOTHING.match(line.strip().replace("*", "")) for line in text.splitlines())


def on_stop(data):
    text = last_text(data)
    saved = extract(text)
    if not saved and nothing_waits(text):
        path = asks_path(data.get("session_id"))
        if safe_state_dir() and os.path.lexists(path):
            os.remove(path)  # removes a planted link itself, never its target
        return 0
    if not saved or not safe_state_dir(create=True):
        return 0
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(asks_path(data.get("session_id")), flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(saved + "\n")
    return 0


def on_prompt(data):
    word = (os.environ.get("FM_AGAIN_WORD", "") or "again").strip().lower()
    prompt = data.get("prompt")
    if not isinstance(prompt, str) or prompt.strip().lower().rstrip(" .!?") != word:
        return 0
    path = asks_path(data.get("session_id"))
    if not safe_state_dir() or os.path.islink(path) or not os.path.isfile(path):
        return 0
    with open(path, encoding="utf-8") as fh:
        saved = fh.read().strip()
    if not saved:
        return 0
    print(json.dumps({"decision": "block", "reason": "Last asks, reprinted word for word:\n" + saved}))
    return 0


def main():
    if os.environ.get("FM_LAST_ASKS", "1") == "0":
        return 0
    data = json.loads(sys.stdin.read() or "{}")
    if not isinstance(data, dict):
        return 0
    event = data.get("hook_event_name")
    if event == "Stop":
        return on_stop(data)
    if event == "UserPromptSubmit":
        return on_prompt(data)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 0
    sys.exit(code)
