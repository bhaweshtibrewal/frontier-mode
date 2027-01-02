"""Review 17 of the away guard: a comment never grants an exemption, -r=<value> counts as remote."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_hook, run_tests, sandbox  # noqa: E402
from test_away_guard_round8 import bash, prompt  # noqa: E402


def test_comment_and_short_remote_values():
    home = sandbox()
    run_hook("away_guard.py", prompt("away"), home=home)
    for command in ("wrangler deploy # --dry-run", "wrangler dev -r=true", "wrangler dev -r=1", "wrangler dev -lr=true",
                    "wrangler dev --name '#x' --remote", "wrangler dev \\#x --remote",
                    "gh api repos/a/b/issues -f title=x # -X GET"):
        assert run_hook("away_guard.py", bash(command), home=home)[0] == 2, command
    for command in ("wrangler deploy --dry-run", "wrangler dev", "wrangler dev -r=false", "wrangler dev --local",
                    "gh api -X GET repos/a/b/issues -f state=open"):
        assert run_hook("away_guard.py", bash(command), home=home)[0] == 0, command


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
