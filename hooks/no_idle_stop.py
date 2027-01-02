#!/usr/bin/env python3
"""No idle stop (Stop hook).

The skill asks every reply that ends a turn to close with a Next block:

    Next (me): <work the agent will do itself>
    Next (you): <what waits on the user>

If the "Next (me):" line lists real work, but the reply shows no sign that the work was started
and gives no honest blocker, this hook blocks the stop once and tells the agent to start it.
A plan on the screen is not progress.

The turn may end when:
  - the "Next (me):" line is missing, empty or says nothing / none / done
  - the Next (me) list, or the lines after it up to a "Next (you):" line, says the work is running
    ("is running", "running in the background", started, launched, in progress). Words under
    Next (you) never count, and "the running server" is not a job that runs.
  - a line starts with "BLOCKED:" (also right after a bullet or the Next (me) label). A quoted
    `BLOCKED:` inside a sentence does not count.
  - the hook already blocked once in this stop cycle (stop_hook_active)

Environment:
  FM_NO_IDLE         set to 0 to turn the hook off
  FM_SELF_LABELS     labels that open the agent's own list, separated by "|" (default "Next (me):";
                      add "|Me:" to also read a plain "Me:" line)

Standard library only. Fails open: any error lets the turn end.
"""
import json
import os
import re
import sys

TAIL_BYTES = 2 * 1024 * 1024  # read only the end of a long transcript

EMPTY = re.compile(r"^\W*(nothing|none|n/?a|done|no further work|-)?\W*$", re.I)
NEG = r"(?<!\bnot )(?<!\bnot yet )(?<!\bnever )(?<!n't )"
RUNNING = re.compile(NEG + r"\b(?:(?:is|are|now|still|already|keeps?|was|were)\s+running|running\s+(?:now|in the background|in a helper)|"
                     r"in the background|started|launched|in progress|kicked off|underway)\b|\(running\)|^\W*running\b", re.I | re.M)
BLOCKED = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?(?:Next \(me\):\s*(?:\*\*)?\s*)?BLOCKED:", re.M | re.I)
OTHER_LABEL = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?Next \((?!me\))[^)]*\):", re.I)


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
        lines = lines[1:]  # first line may be cut in the middle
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
        chunks = [blk["text"] for blk in parts
                  if isinstance(blk, dict) and blk.get("type") == "text" and isinstance(blk.get("text"), str)]
        joined = "\n".join(chunks)
        if joined.strip():
            return joined
    return ""


def self_items(text):
    """(items, tail) for the agent's own Next list, or None when there is no such list.

    tail is every line from the label up to the next "Next (you):" line, used for the running check."""
    labels = os.environ.get("FM_SELF_LABELS") or "Next (me):"
    alt = "|".join(re.escape(x.strip()) for x in labels.split("|") if x.strip())
    head = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?(?:%s)(?:\*\*)?\s*(.*)$" % alt, re.I)
    lines = text.splitlines()
    for idx in range(len(lines) - 1, -1, -1):
        m = head.match(lines[idx])
        if not m:
            continue
        items = [m.group(1).strip()]
        for nxt in lines[idx + 1:]:
            if re.match(r"^\s*([-*]|\d+[.)])\s+\S", nxt):
                items.append(nxt.strip())
            else:
                break
        own = []
        for line in lines[idx:]:
            if own and OTHER_LABEL.match(line):
                break
            own.append(line)
        return " ".join(i for i in items if i), "\n".join(own)
    return None


def main():
    if os.environ.get("FM_NO_IDLE", "1") == "0":
        return 0
    data = json.loads(sys.stdin.read() or "{}")
    if not isinstance(data, dict) or data.get("stop_hook_active"):
        return 0
    text = last_text(data)
    found = self_items(text) if text else None
    if found is None:
        return 0
    items, tail = found
    if EMPTY.match(items.replace("*", "")):
        return 0
    if BLOCKED.search(text) or RUNNING.search(tail):
        return 0
    print(json.dumps({
        "decision": "block",
        "reason": ("[frontier-mode no idle stop] Your Next (me) line lists work for you, but nothing is running. "
                   "Start it now with tool calls or a background helper. If it truly cannot start, write "
                   "'BLOCKED:' and the reason, then end the turn. A push, a deploy, spending, legal wording or a "
                   "message to a person is not yours to start: move it to Next (you) instead."),
    }))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 0
    sys.exit(code)
