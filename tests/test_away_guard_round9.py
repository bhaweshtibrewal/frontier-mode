"""Round 9 of the away guard. Plain asserts, no test framework."""
import os
import runpy
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import HOOKS, run_hook, run_tests, sandbox  # noqa: E402
from test_away_guard_round8 import bash, prompt  # noqa: E402


def test_outward_commands():
    home = sandbox()
    run_hook("away_guard.py", prompt("away"), home=home)
    for command in ("railway up", "docker buildx build --output type=registry .",
                    "docker buildx build -o type=registry .", "docker buildx build --push .",
                    "sendmail -t < report.txt", "echo hello | mail -s hi team",
                    "mailx -s hello team", "git push"):
        rc, _, err = run_hook("away_guard.py", bash(command), home=home)
        assert rc == 2 and "Refused" in err, command
    for command in ("railway status", "docker build .", "echo mail mailx sendmail",
                    "docker buildx build . && echo -o type=registry"):
        assert run_hook("away_guard.py", bash(command), home=home)[0] == 0, command


def test_custom_pattern():
    home = sandbox()
    run_hook("away_guard.py", prompt("away"), home=home)
    env = {"FM_AWAY_DENY": "publish"}
    assert run_hook("away_guard.py", bash("git push"), env, home)[0] == 2
    assert run_hook("away_guard.py", bash("echo prepublish"), env, home)[0] == 2
    env["FM_AWAY_DENY_ONLY"] = "on"
    assert run_hook("away_guard.py", bash("git push"), env, home)[0] == 0
    assert run_hook("away_guard.py", bash("echo publish"), env, home)[0] == 2


def test_state_init_failure_guard_off():
    path = os.path.join(HOOKS, "away_guard.py")
    with patch.dict(os.environ, FM_STATE_DIR="relative", FM_AWAY_GUARD="off"):
        with patch("os.getcwd", side_effect=OSError("missing directory")) as cwd:
            try:
                runpy.run_path(path, run_name="__main__")
            except SystemExit as exc:
                assert exc.code == 0
            else:
                raise AssertionError("expected hook exit")
            assert cwd.called


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
