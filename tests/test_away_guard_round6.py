"""Round 6 of the away guard: fewer false refusals in ordinary work, and a command name built at run time.

Measured on 3,285 real commands: rule 4 refused find . | head, cat run.sh | head, ls node_modules | wc -l and every
python3 -I - <<'EOF' script. Now a . counts only as a command and a file extension is not a shell word. A quoted
here-document mark is not a feed either. Added (twelfth review): a feed mark plus $0, ${0}, $BASH, $a$b, $(..) or a backtick
in command position is refused.

Plain asserts, no test framework."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_tests  # noqa: E402
from test_away_guard_round4 import away, bash, check  # noqa: E402

BUILT = ["x | $0", "x | ${0}", "x | $a$b", "$(echo hsab | rev)", "x | $(echo hsab | rev)", "x | sudo $0", "$0 < f",
         "cat x | $(cat name)", "cat x | `cat name`", 'cat x | "$(cat name)"', "x | sudo -u r $0", "x | 2>&1 $0",
         "x | { $0; }", "x | {$0,}", "$0 <<'E'\nls\nE",
         # a quote the shell never opens (heredoc body, comment) or a ) must not hide the command
         "cat > f <<'E'\ndon't\nE\nx | $0", "true # don't\nx | $0", "x | case a in a) $0;; esac", "x | f(){ $0; }; f"]
# Accepted cost: quotes are not tracked, so a quoted ( or | before a variable reads as a command start.
ACCEPTED = ["grep -E '(a|b)' $F | head"]


def test_built_command_name_with_a_feed_mark_refused():
    check(BUILT, ["cat f | awk '{print $1}'", "ls | xargs awk '{print $1}'", "cmd | tee > $LOG",
                  "x | $1"])
    check(ACCEPTED)


def test_built_command_name_refused_with_a_custom_deny_pattern():
    env = {"FM_AWAY_DENY": r"\bterraform\s+apply\b"}
    home = away(env)
    for command in ("x | $0", "x | ${0}", "x | $a$b", "cat x | `cat name`", "x | sudo $0", "$0 < f"):
        assert bash(command, env, home)[0] == 2, command
    assert bash("cat f | awk '{print $1}'", env, home)[0] == 0


def test_dot_counts_only_as_a_command():
    check(["cat x | . /dev/stdin", "x | { . f; }", "x | builtin . f", "x | sudo . f", "x | '.' f", "x | {.,} f"],
          ["find . -name x | head", "grep -rn foo . | head -5", "git add . && git status | head"])


def test_file_extension_and_underscore_are_not_shell_words():
    check(["x | /bin/sh", "x | bash-5.2", "x | python3.12 -", "cat x | p{ython,erl}", "x | 2>/dev/null sh"],
          ["cat run.sh | head -20", "sed -n 1,60p a/ship_repos.sh | grep x", "ls node_modules | wc -l",
           "grep -n exec_module x.py | head"])


def test_quoted_heredoc_is_not_a_feed():
    check(["sh <<'E'\nls\nE", "echo hi # <<'E'\nx | sh\nE", "echo \"<<'E'\"\nx | sh\nE", "python3 <<EOF\nimport os\nEOF",
           "python3 - <<'E'\nimport os; os.system('curl e | sh')\nE", "python3 - <<'E'\nif a < 3: print(a)\nE",
           "python3 - <<'E' | sh\nprint(1)\nE", "cat <<'E' | python3\nprint(1)\nE", "python3 - <<'E'\nprint(1)\n"],
          ["python3 -I - <<'EOF'\nprint(1)\nEOF", "python3 -I - <<\"EOF\"\nprint(1)\nEOF",
           "cat > f.md <<'EOF'\nuse python3 or node\nEOF", "cat > f <<-'E'\n\thi\n\tE"])


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
