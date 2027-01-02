#!/usr/bin/env python3
"""Heavy job gate (PreToolUse on Bash and Agent). Warns only; never blocks.

Before a heavy command (build, full test suite, render, browser run) it prints the capacity line
from tools/capacity.py, and a warning when the machine has no room for another heavy job. A test run
that names one file or one test (pytest tests/test_a.py, vitest run a.test.ts, go test -run X) is not
heavy, nor are make help and make -n. Before a helper launch it warns only when capacity is 0, and never
for a read-only helper type (FM_LIGHT_AGENTS, default Explore, Plan, claude-code-guide, web-fetch).

tools/capacity.py is found next to hooks/ (the plugin and a clone) or inside the hook's own folder (a
manual copy of hooks and tools into one folder), or at FM_TOOLS_DIR.

Environment:
  FM_HEAVY_GATE      set to 0 to turn the hook off
  FM_HEAVY_PATTERNS  a Python regular expression of heavy commands (default: common build, test
                     suite, render and headless browser commands)
  FM_LIGHT_AGENTS    helper types that only read, separated by "|"
  FM_TOOLS_DIR       the folder that holds capacity.py, when it is somewhere else
  capacity variables (FM_MEM_RESERVE_GB, FM_BUILDER_GB, FM_DISK_FLOOR_GB, FM_BUILDER_DISK_GB, FM_CAP)

Standard library only. Fails open.
"""
import json
import os
import re
import subprocess
import sys

DEFAULT_HEAVY = (r"\b(npm|pnpm|yarn|bun)\s+(run\s+)?(build|test)\b|\bnext\s+build\b|\bvitest\s+run\b|"
                 r"\bpytest\b|\bcargo\s+(build|test)\b|\bgo\s+test\b|\bmake\b|\bgradle\b|\bmvn\b|"
                 r"\bplaywright\b|\bremotion\s+render\b|\bffmpeg\b|\bdocker\s+build\b")
SINGLE_TEST = re.compile(r"\b(?:pytest|vitest|jest|mocha|go\s+test|cargo\s+test|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test)\b.*"
                         r"(?:\s[^\s-]\S*\.(?:py|[cm]?[jt]sx?)\b|::|\s-k\s|\s-run\s|\s-t\s|--testNamePattern|--grep\s|\s\./\S+\b(?!/\.\.\.))")
LIGHT_MAKE = re.compile(r"^\s*make\s+(?:-n|--dry-run|--just-print|help|-h|--help)\b")
LIGHT_AGENTS = "Explore|Plan|claude-code-guide|web-fetch|statusline-setup"
HERE = os.path.dirname(os.path.abspath(__file__))


def capacity_script():
    places = [os.environ.get("FM_TOOLS_DIR", ""), os.path.join(os.path.dirname(HERE), "tools"), os.path.join(HERE, "tools")]
    for folder in places:
        if folder and os.path.isfile(os.path.join(folder, "capacity.py")):
            return os.path.join(folder, "capacity.py")
    return os.path.join(os.path.dirname(HERE), "tools", "capacity.py")


def is_heavy(command, pattern=None):
    heavy = pattern or re.compile(DEFAULT_HEAVY, re.I)
    parts = [p for p in re.split(r"&&|\|\||[;|\n]", command) if p.strip()]
    return any(heavy.search(p) and not SINGLE_TEST.search(p) and not LIGHT_MAKE.search(p) for p in parts)


def capacity(cwd):
    proc = subprocess.run([sys.executable, "-I", capacity_script(), "--json", "--path", cwd if os.path.isdir(cwd) else "."],
                          capture_output=True, text=True, timeout=8)
    return json.loads(proc.stdout)


def say(text):
    print(json.dumps({"systemMessage": text,
                      "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}))


def main():
    if os.environ.get("FM_HEAVY_GATE", "1") == "0":
        return 0
    data = json.loads(sys.stdin.read() or "{}")
    if not isinstance(data, dict) or data.get("hook_event_name") != "PreToolUse":
        return 0
    tool = data.get("tool_name")
    args = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) else "."
    if tool == "Bash":
        command = args.get("command")
        try:
            heavy = re.compile(os.environ.get("FM_HEAVY_PATTERNS", "") or DEFAULT_HEAVY, re.I)
        except re.error:
            heavy = re.compile(DEFAULT_HEAVY, re.I)  # a pattern that is not valid never turns the gate off
        if not (isinstance(command, str) and is_heavy(command, heavy)):
            return 0
        result = capacity(cwd)
        note = "[frontier-mode heavy job gate] capacity: %d heavy builder(s) now (bound by %s)." % (
            result["builders"], result["binding"])
        if result["builders"] == 0 or result.get("disk_alert"):
            note += " No room for another heavy job: wait for one to finish or free disk first."
        say(note)
    elif tool in ("Agent", "Task"):
        light = {x.strip().lower() for x in (os.environ.get("FM_LIGHT_AGENTS") or LIGHT_AGENTS).split("|") if x.strip()}
        if str(args.get("subagent_type", "")).strip().lower() in light:
            return 0  # a helper that only reads is not a heavy job
        result = capacity(cwd)
        if result["builders"] == 0 or result.get("disk_alert"):
            say("[frontier-mode heavy job gate] capacity is 0 (bound by %s). Launch no heavy helper now." % result["binding"])
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 0
    sys.exit(code)
