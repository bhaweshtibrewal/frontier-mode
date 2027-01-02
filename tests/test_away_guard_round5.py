"""Round 5 of the away guard: the pipe and redirect parser is gone. While away, a command that holds | < <<< <( or >(
anywhere AND a shell or evaluator word anywhere is refused. No segments, no command position.

Plain asserts, no test framework."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_tests  # noqa: E402
from test_away_guard_round4 import away, bash, check  # noqa: E402


def test_review_11_bypasses_of_the_round_4_parser():
    # Round 7: plain shell and interpreter words after a mark pass; brace lists, $SHELL and . still refuse.
    check(["x | p{ython,erl}", "x | b{a,}s{h,}", "cat x | $SHELL", "cat x | . /dev/stdin"],
          ["python3 < f", "python3 <<EOF\nimport os\nEOF", "x | { bash; }", "echo x > >(sh)", "x | exec bash",
           "ls | grep x", "cmd 2>&1 | tail -4", "cat > f <<'EOF'\nhello\nEOF", "bash script.sh > out.log",
           "python3 tool.py > out.txt", "cat <(ls)", "echo a > sh", "ls | wc -l", "./run.sh"])


def test_brace_list_refused_with_a_custom_deny_pattern():
    env = {"FM_AWAY_DENY": r"\bterraform\s+apply\b"}
    home = away(env)
    for command in ("cat x | p{ython,erl}", "cat x | b{a,}s{h,}"):
        assert bash(command, env, home)[0] == 2, command
    assert bash("ls | grep x", env, home)[0] == 0
    assert bash("python3 < f", env, home)[0] == 0
    assert bash("terraform plan", env, home)[0] == 0


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
