"""Round 8 of the away guard (0.6.0): refusals are off by default and labelled experimental, and the git alias check
reads the quote-free views again (the fourteenth review).

A replay of 3,288 real commands refused 48 percent with refusals on, most of them false, so refusals need
FM_AWAY_GUARD=on. Saying the away word still turns away mode on. With refusals off every command passes and the agent
is told once per away session that outward actions wait for the user.

Plain asserts, no test framework."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_hook, run_tests, sandbox  # noqa: E402
from test_away_guard_round4 import check  # noqa: E402


def prompt(text):
    return {"hook_event_name": "UserPromptSubmit", "session_id": "s8", "prompt": text}


def bash(command):
    return {"hook_event_name": "PreToolUse", "session_id": "s8", "tool_name": "Bash", "tool_input": {"command": command}}


def test_default_off_allows_push_and_notes_once():
    home, off = sandbox(), {"FM_AWAY_GUARD": None}
    rc, out, _ = run_hook("away_guard.py", prompt("away"), off, home)
    assert rc == 0 and "Away mode is on" in out
    rc, out, err = run_hook("away_guard.py", bash("git push origin main"), off, home)
    assert rc == 0 and not err, err
    assert "guard is off" in out and "wait for the user" in out, out
    rc, out, _ = run_hook("away_guard.py", bash("git push origin main"), off, home)
    assert rc == 0 and out == "", "the note comes once per away session"
    run_hook("away_guard.py", prompt("back"), off, home)
    rc, out, _ = run_hook("away_guard.py", bash("git push"), off, home)
    assert rc == 0 and out == "", "no note when the user is back"
    run_hook("away_guard.py", prompt("away"), off, home)
    rc, out, _ = run_hook("away_guard.py", bash("ls"), off, home)
    assert rc == 0 and "guard is off" in out, "a new away session notes again"


def test_other_values_are_off():
    for value in ("", "0", "1", "yes", "true", "onn"):
        home, env = sandbox(), {"FM_AWAY_GUARD": value}
        run_hook("away_guard.py", prompt("away"), env, home)
        rc, _, _ = run_hook("away_guard.py", bash("git push"), env, home)
        assert rc == 0, value


def test_on_refuses_push():
    for value in ("on", " ON "):
        home, env = sandbox(), {"FM_AWAY_GUARD": value}
        run_hook("away_guard.py", prompt("away"), env, home)
        rc, out, err = run_hook("away_guard.py", bash("git push origin main"), env, home)
        assert rc == 2 and "Refused" in err and "guard is off" not in out, value


def test_review_14_git_alias_behind_quotes():
    check(["bash -c 'git p'", 'sh -c "git p"', "'git' p", "\\git p",
           "# it's a note\ngit p\n# don't run", "git -c user.name=\"A B\" commit; bash -c 'git p'"],
          ['git -c user.name="A B" commit -m x', "git -c user.name='A B' commit", "git status"])


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
