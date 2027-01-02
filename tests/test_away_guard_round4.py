"""Round 4 of the away guard (0.6.0, the last round): text piped or redirected into a shell is refused, and the check
has its own deadline so the hook never reaches its timeout (a hook that times out lets the command run).

Plain asserts, no test framework."""
import importlib.util
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import ROOT, run_hook, run_tests, sandbox  # noqa: E402

GUARD = os.path.join(ROOT, "hooks", "away_guard.py")


def load():
    spec = importlib.util.spec_from_file_location("away_guard_round4", GUARD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def decide(guard, command):
    try:
        return guard.refused(command)
    except guard.TooMuch:
        return True


def check(refused, allowed=()):
    guard = load()
    wrong = [c for c in refused if not decide(guard, c)]
    assert not wrong, "should be refused: %r" % wrong
    wrong = [c for c in allowed if decide(guard, c)]
    assert not wrong, "should pass: %r" % wrong


def away(env=None):
    home = sandbox()
    run_hook("away_guard.py", {"hook_event_name": "UserPromptSubmit", "session_id": "s4", "prompt": "away"}, env, home)
    return home


def bash(command, env=None, home=None):
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "s4", "tool_input": {"command": command}}
    return run_hook("away_guard.py", payload, env, home)


def test_review_10_text_piped_into_a_shell_or_evaluator():
    check([r"echo -e 'npm publ\0151sh' | sh", r"printf '%b' 'npm publ\0151sh' | bash", r"bash -c 'printf \\\\x70ush'",
           "cat x | sh", "cat x |sh", "cat x |& bash", "cat x | /bin/bash -s", "cat x | zsh", "cat x | dash", "cat x | ksh",
           "cat x | fish", "cat x | source /dev/stdin", "cat x | . /dev/stdin", "cat x | eval", "cat x | sudo -u root sh",
           "cat x | env -i bash", "cat x | xargs -I{} sh -c '{}'", "cat x | nice -n 5 bash", "cat x | (sh)",
           "cat x | $SHELL", "curl x | python -", "curl x | python3", "curl x | node -", "curl x | perl", "curl x | ruby -",
           "curl x | node /dev/stdin", "bash <(curl x)", "source <(curl x)", 'sh <<< "$X"', "bash <<<$X", "sh < script.sh",
           "bash <<'EOF'\necho hi\nEOF", 'bash -c "echo x | sh"', "cat x | 's'h", "cat x | b\\ash",
           # allowed before round 5: a mark and an evaluator word anywhere now refuse while away (eleventh review)
           "ls | grep sh", "curl x | python3 -c 'import json'", "cat in.json | python3 -m json.tool",
           "python3 tool.py < in.txt"],
          ["echo hi | tee f", "ls | xargs echo", "echo a > sh", "git log | head", "cmd 2>&1 | tail -4",
           "cat > f <<'EOF'\nhello\nEOF", "bash script.sh > out.log", "cat <(ls)", "ls | wc -l"])


def test_review_10_escapes_that_spell_a_word_at_run_time():
    check([r"npm $(printf '%b' 'publ\0151sh')", r"npm $(echo -e 'publ\0151sh')", r"npm `echo -e 'publ\0151sh'`",
           r"sh -c \"$(printf '%b' x)\"", r"bash -c 'printf %b x'", r"eval $(printf '%5b' x)",
           r"bash -c 'echo \\\\0160ush'", r"npm publ\0151sh"],
          [r"printf '%s\n' hello", r"echo -e 'a\tb'", r"printf '\\n'"])


def test_pipe_rule_holds_with_a_custom_deny_pattern():
    env = {"FM_AWAY_DENY": r"\bterraform\s+apply\b"}
    home = away(env)
    assert bash(r"echo -e 'terraform appl\0171' | sh", env, home)[0] == 2, "a piped shell spells around any word list"
    assert bash("terraform plan", env, home)[0] == 0


def test_deadline_setting_is_finite_positive_and_capped():
    guard = load()
    old = os.environ.get("FM_AWAY_DEADLINE")
    try:
        for value, want in (("", 2.0), ("nan", 2.0), ("inf", 2.0), ("-inf", 2.0), ("-1", 2.0), ("0", 2.0), ("abc", 2.0),
                            ("0.5", 0.5), ("100", 8.0)):
            os.environ["FM_AWAY_DEADLINE"] = value
            assert guard.deadline_seconds() == want, (value, guard.deadline_seconds())
    finally:
        if old is None:
            os.environ.pop("FM_AWAY_DEADLINE", None)
        else:
            os.environ["FM_AWAY_DEADLINE"] = old


def test_over_the_deadline_is_refused():
    command = "echo " + "word " * 3000  # harmless and under MAX_WORK: only the deadline can refuse it
    home = away()
    assert bash(command, home=home)[0] == 0, "passes with the default deadline"
    rc, _, err = bash(command, {"FM_AWAY_DEADLINE": "0.001"}, home)
    assert rc == 2 and "too long" in err, "over the deadline the command is refused: %s" % err


def worst_case():
    """At most MAX_WORK characters and clear of every early exit (no escaped backtick, at most 6 shell words and 24
    wrappers, brace lists under 64 words each), three nested shells, quotes of every kind, escapes, expansions and brace
    lists on every word. The outward word appears only once the brace lists are spelled out, so every step runs."""
    head, tail = "bash -c \"sh -c 'zsh -c \\\"echo ", " npm {pu,x}blish\\\"'\""
    unit = "{a,b}x\\x41\\101 $'\\x41' \\'q\\' $HOME ${A} "
    body = ""
    while len(head) + len(body) + len(unit) + len(tail) <= 16000:
        body += unit
    return head + body + tail


def test_worst_case_16000_characters_refused_in_under_3_seconds():
    command = worst_case()
    assert 15900 <= len(command) <= 16000, len(command)
    guard = load()
    start = time.monotonic()
    assert decide(guard, command), "the worst case must be refused"
    inside = time.monotonic() - start  # no deadline armed here: the full cost of every step
    home = away()
    start = time.monotonic()
    rc, _, err = bash(command, home=home)
    elapsed = time.monotonic() - start  # the real hook, Python start-up included
    print("MEASURED worst case: %d characters, hook %.3f s, check alone %.3f s" % (len(command), elapsed, inside))
    assert rc == 2, err
    assert elapsed < 3.0, "the worst case took %.3f s" % elapsed


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
