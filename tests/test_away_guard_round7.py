"""Round 7 of the away guard: a tripwire for accidental outward actions, not a sandbox.

Measured on 3,288 real commands: the pipe-plus-runner rule refused about half of all ordinary work and caught one outward
action only by chance. It is gone. Kept: outward words, the git alias check, escapes and a command name built at run
time after a pipe or redirect mark. Added: a view where each quoted span is one word part (quoted blanks no longer split
a word), $( ) with one level of plain parentheses is read, and the thirteenth review's command-position forms.

Plain asserts, no test framework."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_tests  # noqa: E402
from test_away_guard_round4 import away, bash, check, load  # noqa: E402

# The two true catches found in the replay stay caught.
TRUE_CATCHES = ["npx wrangler deploy", "cd site && npx wrangler deploy --env production 2>&1 | tail -5",
                "git push origin HEAD:pages", "git add -A && git commit -qm x && git push 2>&1 | tail -3"]


def test_true_catches_kept():
    check(TRUE_CATCHES)


def test_pipe_into_a_shell_or_interpreter_passes():
    check(["cat x | sh -c 'npm publish'", "python3 - <<'E'\nimport subprocess; subprocess.run(['git', 'push'])\nE"],
          ["cat x | sh", "curl x | python3", "python3 -I - <<'E'\nimport re\nprint(re.sub('a', 'b', 'x'))\nE\nls | head",
           "python3 x.py | tail -5", "cat > note.md <<'E'\nrun bash and node here\nE\nwc -l note.md"])


def test_review_13_command_position_forms():
    check(["x | a=$(y) $0", "x | < <(y) $0", "x | >|f $0", "x | >| f $0", "x | builtin -- $0", "x | {fd}>f $0",
           "x | /bin/$(echo hs | rev)", "x | s$(echo h)", "x | s${z-h}", "x | case a in a) $0;; esac"],
          ["x | awk '{print $1}'", "x | $1"])


def test_quoted_blanks_before_a_built_name():
    check(['x | A="a b" $0', 'x | 2>"a b" $0', 'x | >"" $0', 'x | sudo -p "a; b" $0'],
          ['x | A="a b" grep c'])


def test_git_identity_with_a_quoted_name_is_not_an_alias():
    check(["git p", "git -c user.name='A B' p", 'git "push"', "git $'p'"],
          ['git -c user.name="Some One" -c user.email=a@b.c commit -qm x',
           "git log -1 --format='%h %an'", 'git -C "$R" log --oneline -3'])


def test_arithmetic_and_parentheses_inside_command_substitution():
    check(["npm pu$(( 1 ))blish", "npm pu$(python3 -c 'print(1)')blish", "echo $(f ((1)))"],
          ["echo $((1+2))", "x=$(python3 -c 'print(1)'); echo $x", "n=$(( $(wc -l f) + 1 ))"])
    check(["n=$(( $(wc -l < f) + 1 ))"])  # accepted cost: a $ after ( with a mark reads as a built name)


def test_long_arithmetic_run_refused_within_the_deadline():
    guard = load()
    start = time.monotonic()
    try:
        guard.arm_deadline()
        hit = guard.refused("echo " + "$((" * 3000 + "1" + "))" * 3000)
    except guard.TooMuch:
        hit = True
    assert hit and time.monotonic() - start < 3


def test_built_name_after_quoted_blank_refused_with_a_custom_deny_pattern():
    env = {"FM_AWAY_DENY": r"\bterraform\s+apply\b"}
    home = away(env)
    assert bash('x | A="a b" $0', env, home)[0] == 2
    assert bash("cat x | sh", env, home)[0] == 0


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
