"""Shared helpers for the hook tests. Plain asserts, no test framework."""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(ROOT, "hooks")


def sandbox():
    """A temp folder used as HOME and as the state folder, so tests never touch real user files."""
    return tempfile.mkdtemp(prefix="fm-test-")


def run_hook(name, payload, env=None, home=None, raw=None):
    home = home or sandbox()
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("FM_", "CLAUDE_", "XDG_"))}
    clean["HOME"] = home
    clean["FM_STATE_DIR"] = os.path.join(home, "state")
    clean["FM_SKILL_DIRS"] = os.path.join(home, "no-skills")
    if name == "away_guard.py":  # setup for every away guard test: refusals on (off by default since 0.6.0)
        clean["FM_AWAY_GUARD"] = "on"
    clean.update(env or {})
    clean = {k: v for k, v in clean.items() if v is not None}  # None in env unsets a setting
    data = raw if raw is not None else json.dumps(payload)
    proc = subprocess.run([sys.executable, "-I", os.path.join(HOOKS, name)], input=data,
                          capture_output=True, text=True, timeout=30, env=clean, cwd=home)
    return proc.returncode, proc.stdout, proc.stderr


def transcript(folder, tokens_list, sidechain_last=None):
    """Write a small synthetic transcript. Each entry in tokens_list is one assistant message."""
    path = os.path.join(folder, "transcript.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "user", "message": {"role": "user", "content": "hello"}}) + "\n")
        for t in tokens_list:
            usage = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": t - 10}
            fh.write(json.dumps({"type": "assistant", "message": {"role": "assistant", "usage": usage,
                                 "content": [{"type": "text", "text": "ok"}]}}) + "\n")
        if sidechain_last is not None:
            usage = {"input_tokens": sidechain_last}
            fh.write(json.dumps({"type": "assistant", "isSidechain": True,
                                 "message": {"role": "assistant", "usage": usage}}) + "\n")
    return path


def run_tests(module_globals):
    """Run every test_ function. Zero tests, or asserts switched off (python -O), is a failure, never a pass."""
    if sys.flags.optimize:
        print("FAIL asserts are switched off (python -O): run without -O")
        return 1
    tests = sorted((k, v) for k, v in module_globals.items() if k.startswith("test_") and callable(v))
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("PASS", name)
        except Exception as exc:  # an error is a failure too, and the other tests still run
            failed += 1
            print("FAIL", name, "%s: %s" % (type(exc).__name__, exc))
    print("%d passed, %d failed" % (len(tests) - failed, failed))
    if not tests:
        print("FAIL no tests found")
        return 1
    return 1 if failed else 0
