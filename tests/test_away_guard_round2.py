"""Regression tests for the second and third automated reviews of the away guard. Each test failed on 4ca57ae first.
Since round 3 (0.6.0) some commands these tests allowed are refused while away; each such line says so."""
import importlib.util
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import HOOKS, ROOT, run_hook, run_tests, sandbox  # noqa: E402

GUARD = os.path.join(ROOT, "hooks", "away_guard.py")
# The guard's own git lookups must not see the machine's git config, so the results do not depend on the machine.
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def load():
    spec = importlib.util.spec_from_file_location("away_guard_round2", GUARD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(refused, allowed, cwd=None):
    guard = load()
    guard.CWD = cwd  # not read since round 3; kept so the old calls stay the same

    def decide(c):
        try:
            return guard.refused(c)
        except guard.TooMuch:  # too long or too deep: the hook refuses
            return True
    wrong = [c for c in refused if not decide(c)]
    assert not wrong, "should be refused: %r" % wrong
    wrong = [c for c in allowed if decide(c)]
    assert not wrong, "should pass: %r" % wrong


def git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="test-user", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="test-user", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True, text=True, env=env)


def new_repo():
    repo = sandbox()
    git(repo, "init", "-q", "-b", "main")
    return repo


def timed(code, limit=3.0):
    """Run a snippet against the guard in a child process with a hard time limit. A timeout is a failure."""
    prog = ("import importlib.util, json, sys, time\n"
            "spec = importlib.util.spec_from_file_location('g', %r)\n"
            "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n" % GUARD) + code
    try:
        proc = subprocess.run([sys.executable, "-I", "-c", prog], capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        raise AssertionError("the check did not finish within %.0f s" % limit)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout


# 1 --------------------------------------------------------------------------------------------------------------

def test_shell_option_clusters_with_o_take_the_next_word():
    check(["bash -euo pipefail -c 'git push'", "sh -eo errexit -c 'git push'", "bash -eou pipefail -c 'git push'",
           "zsh -o pipefail -O extglob -c 'git push'", "bash +o posix -ec 'git push'", "fish --command 'git push'",
           "fish --command='git push'"],
          ["bash -euo pipefail -c 'echo ok'", "bash -euo pipefail script.sh", "sh -eo errexit -c 'ls -la'"])


# 2 --------------------------------------------------------------------------------------------------------------

def test_git_alias_is_looked_up_in_the_repository_the_command_uses():
    aliased, plain = new_repo(), new_repo()
    git(aliased, "config", "alias.pu", "push")
    git(aliased, "config", "alias.lg", "log --oneline")
    check(["git -C %s pu" % aliased, "git --git-dir=%s/.git pu" % aliased, "git --git-dir %s/.git pu" % aliased,
           "cd %s && git pu" % aliased, "(cd %s; git pu origin main)" % aliased,
           "git -C /nonexistent/x pu", 'cd "$D" && git pu', "cd - && git pu", "env -C %s git pu" % aliased,
           "GIT_DIR=%s/.git git pu" % aliased,
           "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.p GIT_CONFIG_VALUE_0=push git p",
           "git --config-env=alias.p=CMD p", 'git -C "$R" pu',
           # allowed before round 3: every git subcommand that is not git's own is refused while away now
           "git -C %s lg" % aliased, "git -C %s pu" % plain, "git pu", "cd %s && git lg" % aliased],
          ["git -C %s status" % aliased, "cd %s && git status" % plain], cwd=plain)


# 3 --------------------------------------------------------------------------------------------------------------

def test_shell_alias_keeps_its_tail_words():
    repo = new_repo()
    git(repo, "config", "alias.g", "!git")
    check(["git -c alias.p='!git' p push", "git -c ALIAS.P='!git' p push origin", "git g push",
           "git config alias.q '!git'; git q push", "git config set alias.q '!git' && git q push",
           # allowed before round 3: an alias is refused while away, whatever it stands for
           "git -c alias.p='!git' p status", "git g log", "git -c alias.st=status st -s"],
          ["git status -s", "git log"], cwd=repo)


# 4 --------------------------------------------------------------------------------------------------------------

def test_graphql_only_as_a_literal_read_query():
    check(["gh api graphql -f query=", "gh api graphql -f query='   '", 'gh api graphql -f query="$Q"',
           "gh api graphql -f query=$Q", "gh api graphql -f id=1", "gh api graphql -F query=@-",
           'gh api graphql -f query="query A {a} $(cat m.graphql)" -f operationName=M',
           "gh api graphql -f query=`cat q`", "gh api graphql -f query='subscription { x }'",
           "gh api graphql --raw-field query='mutation { x }'", "gh api graphql --input -",
           # allowed before round 3: every gh api field refuses while away now, a graphql read too
           "gh api graphql -f query='query($id:ID!){node(id:$id){id}}' -f id=1",
           "gh api graphql -f query='{ viewer { login } }'", 'gh api graphql -f query="query { viewer { login } }"',
           "gh api graphql -F owner=a -f query='query($owner:String!){user(login:$owner){id}}'",
           'gh api graphql -f query="query(\\$id:ID!){node(id:\\$id){id}}"'],
          ["gh api repos/a/b/pulls", "gh api -X GET repos/a/b/issues"])


# 5 --------------------------------------------------------------------------------------------------------------

def test_wrappers_that_run_a_shell_string():
    check(["watch 'git push'", "watch -n 5 'git push origin main'", "parallel 'git push' ::: a",
           "parallel git ::: push", "flock /tmp/l 'git push'", "flock /tmp/l -c 'git push'",
           "flock --command='git push' /tmp/l", "script -qc 'git push' /dev/null", "script -q -c 'git push' /dev/null",
           "script --command='git push' /dev/null", "su --command='git push'", "su -c'git push'", "su -lc 'git push'",
           "runuser -u me -- sh -c 'git push'"],
          ["watch -n 2 ls", "watch 'git status'", "flock /tmp/l -c 'make test'", "script -q /dev/null",
           "parallel echo ::: a b", "su me -c 'ls'"])


# 6 --------------------------------------------------------------------------------------------------------------

def test_long_wrapper_chains_finish_fast_and_refuse():
    out = timed("cases = [' '.join(['sudo env nice'] * 400) + ' git push', ' '.join(['sudo env nice'] * 400) + ' ls',\n"
                "         ' '.join(['ssh h sudo env'] * 60) + ' ls',\n"
                "         ' '.join(['watch timeout 5 nohup'] * 100) + ' ls']\n"
                "q = 'git push'\n"
                "for _ in range(9):\n"
                "    q = 'bash -c ' + json.dumps(q)\n"
                "cases.append(q)\n"
                "for c in cases:\n"
                "    t = time.monotonic()\n"
                "    try:\n"
                "        r = g.refused(c)\n"
                "    except g.TooMuch:\n"
                "        r = True\n"
                "    print(r, round(time.monotonic() - t, 3))\n")
    for line in out.splitlines():
        verdict, seconds = line.split()
        assert verdict == "True", "a long chain must be refused: %s" % out
        assert float(seconds) < 1.0, "a long chain must be checked in under 1 s: %s" % out


def test_short_wrapper_chains_are_still_read_correctly():
    check(["sudo env nice git push", "nohup timeout 5 sudo -u me git push", "sudo env nice sudo git push"],
          ["sudo env nice ls", "nohup timeout 5 sudo -u me git status", "sudo env nice sudo ls"])


def test_work_cap_refuses_instead_of_letting_through():
    guard = load()
    guard.MAX_WORK = 30
    try:
        guard.refused("; ".join("echo %d" % i for i in range(100)))
        raise AssertionError("the work cap was not applied")
    except guard.TooMuch:
        pass


def test_depth_limit_refuses_instead_of_letting_through():
    q = "ls"
    for _ in range(9):
        q = "bash -c " + json.dumps(q)
    check([q], ["bash -c " + json.dumps("bash -c " + json.dumps("ls"))])


def test_a_check_that_breaks_refuses_while_away():
    guard = load()
    home = sandbox()
    guard.STATE_DIR = os.path.join(home, "state")
    os.makedirs(guard.STATE_DIR, 0o700)
    open(guard.marker_path("s1"), "w").close()

    def broken(command, depth=0):
        raise RecursionError("too deep")
    guard.refused = broken
    os.environ["FM_AWAY_GUARD"] = "on"  # refusals are off by default since 0.6.0
    payload = {"tool_name": "Bash", "session_id": "s1", "tool_input": {"command": "ls"}}
    try:
        assert guard.on_bash(payload) == 2, "an error in the check must refuse while away"
    finally:
        os.environ.pop("FM_AWAY_GUARD", None)


# 7 --------------------------------------------------------------------------------------------------------------

def test_container_push_behind_unknown_global_options():
    check(["podman --tmpdir /tmp/x push img", "podman --storage-opt a=b push img", "docker --context x push img",
           "docker -H tcp://x push img", "docker --debug push img", "podman --remote push img",
           "podman --new-option v push img", "docker --future=1 push img",
           "docker build -t push .", "docker run push"],  # allowed before round 3: the word push anywhere refuses
          ["docker build -t web .", "podman --tmpdir /tmp/x ps", "docker --context x images",
           "podman --storage-opt a=b build -t img ."])


# the hook itself ------------------------------------------------------------------------------------------------

def run_hook_timed(payload, home, limit):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FM_", "CLAUDE_", "XDG_"))}
    env.update(HOME=home, FM_STATE_DIR=os.path.join(home, "state"), FM_AWAY_GUARD="on")
    start = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, "-I", os.path.join(HOOKS, "away_guard.py")], input=json.dumps(payload),
                              capture_output=True, text=True, timeout=limit, env=env, cwd=home)
    except subprocess.TimeoutExpired:
        raise AssertionError("the hook did not finish within its %.0f s timeout" % limit)
    return proc.returncode, time.monotonic() - start


def test_hook_finishes_under_its_timeout_for_a_10_kb_command():
    with open(os.path.join(HOOKS, "hooks.json")) as fh:
        timeouts = [h["timeout"] for group in json.load(fh)["hooks"]["PreToolUse"] if group.get("matcher") == "Bash"
                    for h in group["hooks"] if "away_guard" in h["command"]]
    limit = float(timeouts[0])
    home = sandbox()
    run_hook("away_guard.py", {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "away"}, home=home)
    chain = " ".join(["sudo env nice"] * 800) + " git push"
    plain = "echo " + "word " * 2000
    script = "\n".join("git status && echo line %d | grep -c x" % i for i in range(300))
    for command, expected in ((chain, 2), (plain, 0), (script, 0)):
        assert len(command) >= 10000, len(command)
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "s1", "cwd": home,
                   "tool_input": {"command": command}}
        rc, seconds = run_hook_timed(payload, home, limit)
        assert rc == expected, "exit %d for a %d character command (expected %d)" % (rc, len(command), expected)
        assert seconds < limit / 2, "took %.1f s, too close to the %.0f s timeout" % (seconds, limit)


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
