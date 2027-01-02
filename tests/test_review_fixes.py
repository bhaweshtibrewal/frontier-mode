"""Regression tests for the findings of the 0.6.0 outside reviews. Each test failed on 0.5.2 first."""
import importlib.util
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import ROOT, run_hook, run_tests, sandbox  # noqa: E402


def load(name, folder="hooks"):
    spec = importlib.util.spec_from_file_location(name + "_v06", os.path.join(ROOT, folder, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tool(name, *args, cwd=None):
    proc = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", name)] + list(args),
                          capture_output=True, text=True, timeout=60, cwd=cwd)
    return proc.returncode, proc.stdout, proc.stderr


# away guard ------------------------------------------------------------------------------------------------------

AWAY_REFUSED = ["npm unpublish my-pkg@1.0.0", "docker-compose push", "docker-compose -f prod.yml push web",
                "npm run db:push", "pnpm db:push", "vercel ./app", "vercel .",
                "gh api -X POST repos/a/b/merges -f base=main -f head=x", "gh api repos/a/b/merges -f base=main",
                "gh api --method PUT repos/a/b/pulls/5/merge", "gh api repos/a/b/pulls -f title=x -f head=y",
                "gh pr create --fill", "gh pr ready 5",
                # allowed before 0.6.0 round 3: an outward word or tool name anywhere now refuses while away
                "git --exec-path /tmp push", "gh api repos/a/b/pulls/5/merge", "gh api -X GET repos/a/b/pulls -f state=open",
                "vercel logs"]
AWAY_ALLOWED = ["gh api repos/a/b/pulls", "gh pr view 5", "gh pr list", "npm run db:studio", "docker-compose up -d", "docker-compose ps"]


def test_away_guard_closes_review_bypasses():
    guard = load("away_guard")
    wrong = [c for c in AWAY_REFUSED if not guard.refused(c)]
    assert not wrong, "allowed: %r" % wrong
    wrong = [c for c in AWAY_ALLOWED if guard.refused(c)]
    assert not wrong, "refused: %r" % wrong



# security round (SECURITY-REVIEW-away_guard.md and an attacker pass) -----------------------------------------------

def refused_and_allowed(refused, allowed):
    guard = load("away_guard")
    wrong = [c for c in refused if not guard.refused(c)]
    assert not wrong, "allowed: %r" % wrong
    wrong = [c for c in allowed if guard.refused(c)]
    assert not wrong, "refused: %r" % wrong


def test_away_guard_gh_api_short_flags_read_like_gh():
    refused_and_allowed(["gh api repos/a/b/merges -fbase=main -fhead=x", "gh api repos/a/b/merges -Fbase=main",
                         "gh api -X=POST repos/a/b/merges", "gh api -iXPOST repos/a/b/merges",
                         "gh api -i -X=post repos/a/b/pulls/5/merge", "gh api -p x -XPOST repos/a/b/dispatches",
                         "gh api -XGET repos/a/b/pulls -fstate=open"],  # a field refuses since round 3, also with GET
                        ["gh api -i repos/a/b", "gh api -XGET repos/a/b/pulls"])


def test_away_guard_gh_pr_subcommand_after_options_and_new():
    refused_and_allowed(["gh pr -R a/b merge 5", "gh pr --repo a/b merge 5", "gh pr --repo=a/b create --fill",
                         "gh pr new --fill"],
                        ["gh pr -R a/b view 5", "gh pr checks 5", "gh pr checkout 5"])


def test_away_guard_gh_api_refuses_every_write_but_graphql_reads():
    refused_and_allowed(["gh api -X POST repos/a/b/releases/123", "gh api -X PATCH repos/a/b/releases/123",
                         "gh api -X DELETE repos/a/b", "gh api -X PUT repos/a/b/contents/x.txt -f message=m",
                         "gh api repos/a/b/git/refs -f ref=refs/heads/x -f sha=1",
                         "gh api graphql -f query='mutation { mergePullRequest(input:{}) { clientMutationId } }'",
                         "gh api graphql --input q.json", "gh api graphql -F query=@q.graphql",
                         # since round 3 every gh api field refuses while away, a graphql read too
                         "gh api graphql -f query='query { viewer { login } }'",
                         "gh api graphql -F id=5 -f query='query($id:Int){x}'"],
                        ["gh api repos/a/b/issues --paginate -q '.[].title'", "gh api -H 'Accept: x' repos/a/b/pulls"])


def test_away_guard_compose_push_anywhere_behind_the_tool():
    refused_and_allowed(["podman-compose -f prod.yml push web", "podman-compose --project-name x push",
                         "docker-compose --ansi never push", "podman compose -f x.yml push",
                         "podman --log-level debug push x", "podman --connection x compose push",
                         "docker-compose up push-svc"],  # the word push anywhere refuses since round 3
                        ["podman compose up", "podman-compose -f prod.yml up -d"])


def test_away_guard_wrappers_quoting_and_aliases():
    refused_and_allowed(["bash -c -- 'git push'", "bash -ce 'git push'", "find . -exec git push \\;", "stdbuf -oL git push",
                         "watch git push", "parallel git push ::: a", "echo 'git push' | bash", "echo git push | sh",
                         "$'git' push", "${X}git push", "sudo -u git git push", "env -S 'git push'",
                         "arch -arm64 git push", "xcrun git push", "su me -c 'git push'", "hub push",
                         "git send-pack origin main", "git http-push x", "git -c alias.x=push x",
                         "git -c alias.p='!git push' p", "git config alias.p push", "alias p='git push'; p",
                         "gh alias set m 'pr merge'",
                         # allowed before round 3: an unknown git subcommand and a word anywhere now refuse while away
                         "git -c alias.st=status st", "find . -name '*.py' -exec grep -l deploy {} \\;",
                         # allowed before round 4: any text piped into a shell now refuses while away (tenth review)
                         "echo hi | bash -s", 'git commit -m "note: a | sh b"'],
                        ["git log | xargs echo", "bash -ce 'echo ok'", "env -S 'ls -la'",
                         "watch -n 2 ls", "git config alias.st status", "alias ll='ls -l'",
                         "gh alias set co 'pr checkout'", "find . -name '*.py' -exec grep -l lint {} \\;",
                         "echo ${HOME}/x", "sudo -u me ls"])


def test_away_guard_gh_write_subcommands():
    refused_and_allowed(["gh workflow run ci.yml", "gh run rerun 5", "gh repo sync", "gh repo delete a/b --yes",
                         "gh secret set KEY", "gh pr comment 5 -b x", "gh pr close 5", "gh issue create -t x",
                         "gh gist create f.txt"],
                        ["gh workflow list", "gh run view 5", "gh repo view", "gh issue list", "gh secret list"])


def test_away_guard_refuses_every_git_alias():
    # Since round 3 the config is not read: any git subcommand that is not git's own may be an alias and is refused
    # while away. "git lg" passed before; it is refused now (run the command it stands for instead).
    guard = load("away_guard")
    assert guard.refused("git pu origin main") and guard.refused("git ship"), "an alias of push is a push"
    assert guard.refused("git lg"), "any alias is refused while away"
    assert not guard.refused("git status") and not guard.refused("git log --oneline"), "git's own reads pass"


# pre-push --------------------------------------------------------------------------------------------------------

def git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="test-user", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="test-user", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True, text=True, env=env)


def new_repo():
    repo = sandbox()
    git(repo, "init", "-q", "-b", "main")
    open(os.path.join(repo, "app.py"), "w").write("x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    return repo


def run_pre_push(repo, stdin, remote="origin", env=None):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("FM_", "PYTHON", "LC_", "LANG"))}
    clean.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", LC_ALL="en_US.UTF-8")
    clean.update(env or {})
    # -X utf8=0: stdin is read strictly, so broken bytes make the hook fail (UTF-8 mode would let them through)
    proc = subprocess.run([sys.executable, "-I", "-X", "utf8=0", os.path.join(ROOT, "git-hooks", "pre-push"), remote, "x"],
                          input=stdin, cwd=repo, capture_output=True, env=clean)
    return proc.returncode, proc.stderr.decode("utf-8", "replace")


def test_pre_push_fails_closed_when_protected_paths_are_set():
    repo = new_repo()
    broken = b"refs/heads/main \xff\xfe 0 0\n"  # stdin that can not be read as text makes the hook itself fail
    rc, err = run_pre_push(repo, broken)
    assert rc == 0 and "hook failed" in err, "no lock: still open, and it says so (%s)" % err
    git(repo, "config", "--add", "frontier.lockPaths", "billing/*")
    rc, err = run_pre_push(repo, broken)
    assert rc == 1 and "refused" in err, err


def test_pre_push_new_branch_checks_commits_the_pushed_remote_lacks():
    repo, origin, fork = new_repo(), sandbox(), sandbox()
    git(origin, "init", "-q", "--bare")
    git(fork, "init", "-q", "--bare")
    git(repo, "remote", "add", "origin", origin)
    git(repo, "remote", "add", "fork", fork)
    git(repo, "push", "-q", "origin", "main")
    git(repo, "config", "--add", "frontier.lockPaths", "billing/*")
    git(repo, "checkout", "-q", "-b", "feature")
    os.makedirs(os.path.join(repo, "billing"))
    open(os.path.join(repo, "billing", "plans.py"), "w").write("PRICE = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "price")
    sha = git(repo, "rev-parse", "HEAD").stdout.strip()
    line = ("refs/heads/feature %s refs/heads/feature %s\n" % (sha, "0" * 40)).encode()
    rc, err = run_pre_push(repo, line)
    assert rc == 1 and "protected paths" in err, "a new branch is checked: %s" % err
    git(repo, "push", "-q", "fork", "feature")  # the commit is on another remote, not on the one pushed to
    rc, err = run_pre_push(repo, line)
    assert rc == 1 and "protected paths" in err, "a commit on a fork is still new to origin: %s" % err
    rc, err = run_pre_push(repo, line, remote=origin)
    assert rc == 1, "a bare URL checks the whole history: %s" % err
    git(repo, "checkout", "-q", "-b", "plain", "main")
    plain = git(repo, "rev-parse", "HEAD").stdout.strip()
    rc, err = run_pre_push(repo, ("refs/heads/plain %s refs/heads/plain %s\n" % (plain, "0" * 40)).encode())
    assert rc == 0, "a new branch of commits origin has passes: %s" % err

# no idle stop ----------------------------------------------------------------------------------------------------

def idle(text):
    rc, out, _ = run_hook("no_idle_stop.py", {"hook_event_name": "Stop", "last_assistant_message": text})
    return bool(out.strip()) and json.loads(out).get("decision") == "block"


def test_no_idle_stop_reads_running_only_in_own_items():
    assert idle("Next (me): run tests\nNext (you): keep server running"), "a word under Next (you) is not my job"
    assert idle("Next (me): restart the running server and check the log\nNext (you): nothing"), "an adjective"
    assert idle("Next (me): confirm the fix\nNext (you): confirm the started server")
    assert not idle("Next (me): the suite is running in the background\nNext (you): nothing")
    assert not idle("Next (me): tests are running now, I report when they end\nNext (you): nothing")
    assert not idle("Next (me): tests running (task b3x)\nNext (you): nothing")
    assert not idle("Next (me): running the full suite, I report the counts\nNext (you): nothing")


def test_no_idle_stop_ignores_quoted_blocked():
    assert idle("If stuck, write `BLOCKED:` and the reason.\n\nNext (me): write the tests\nNext (you): nothing")
    assert idle('The hook wants "BLOCKED:" in the reply.\n\nNext (me): write the tests')
    assert not idle("Next (me): deploy the fix\n- BLOCKED: needs your login to the hosting account.")
    assert not idle("Next (me): BLOCKED: the key is missing\nNext (you): set EXAMPLE_KEY")


def test_no_idle_stop_skips_helper_records_in_transcript():
    home = sandbox()
    path = os.path.join(home, "t.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        main = {"type": "assistant", "message": {"content": [{"type": "text", "text": "All done.\nNext (me): nothing"}]}}
        helper = {"type": "assistant", "isSidechain": True,
                  "message": {"content": [{"type": "text", "text": "Next (me): fix the bug"}]}}
        fh.write(json.dumps(main) + "\n" + json.dumps(helper) + "\n")
    rc, out, _ = run_hook("no_idle_stop.py", {"hook_event_name": "Stop", "transcript_path": path}, home=home)
    assert "block" not in out, out


# last asks -------------------------------------------------------------------------------------------------------

def test_last_asks_saves_only_shell_fences_and_closing_questions():
    la = load("last_asks")
    text = ("## Why does the export fail?\n\nThe cause was a missing header.\n\n```\nGET /export?x=1\nwhy?\n```\n\n"
            "```python\nprint('hi')\n```\n\nRun this:\n```bash\nnpm login\n```\n\nShould I also add a test for the header?\n"
            "Next (you): run the login")
    saved = la.extract(text)
    assert "npm login" in saved and "GET /export" not in saved and "print(" not in saved, saved
    assert "Why does the export fail?" not in saved and "why?" not in saved, saved
    assert "Should I also add a test for the header?" in saved and "Next (you): run the login" in saved, saved


def test_last_asks_clears_when_nothing_waits():
    home = sandbox()
    stop = lambda t: {"hook_event_name": "Stop", "session_id": "s1", "last_assistant_message": t}
    again = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "again"}
    run_hook("last_asks.py", stop("Run this:\n```bash\nnpm login\n```\nNext (you): run it"), home=home)
    assert "npm login" in run_hook("last_asks.py", again, home=home)[1]
    run_hook("last_asks.py", stop("Logged in, all done.\nNext (me): nothing\nNext (you): nothing"), home=home)
    assert run_hook("last_asks.py", again, home=home)[1] == "", "a resolved ask is not reprinted"


# context guard ---------------------------------------------------------------------------------------------------

def test_context_guard_resume_point_in_task_folder_and_not_a_template():
    cg = load("context_guard")
    home = sandbox()
    task = os.path.join(home, "work", "login-fix-2027-01-02")
    os.makedirs(task)
    assert not cg.fresh_resume_point(home)
    with open(os.path.join(task, "handoff.md"), "w") as fh:
        fh.write("# Handoff\n\n## Resume here\n<The single next step, and the file or command to start from.>\n")
    assert not cg.fresh_resume_point(home), "an untouched template is not a resume point"
    os.makedirs(os.path.join(home, ".crew", "context"))
    with open(os.path.join(home, ".crew", "context", "resume.md"), "w") as fh:
        fh.write("# Resume point\n\nThe exact next step, the files to open first and how to verify.\n")
    assert not cg.fresh_resume_point(home), "the crew_check template is not a resume point"
    with open(os.path.join(task, "handoff.md"), "w") as fh:
        fh.write("# Handoff\n\n## Resume here\nRun tests/test_login.py, then fix the redirect in app/auth.py:40.\n")
    assert cg.fresh_resume_point(home), "a written handoff.md in a task folder counts"
    old = time.time() - 3 * 3600
    os.utime(os.path.join(task, "handoff.md"), (old, old))
    assert not cg.fresh_resume_point(home), "an old one does not"


# crew check ------------------------------------------------------------------------------------------------------

def test_crew_init_creates_and_check_reports_frontier_mode_file():
    home = sandbox()
    rc, out, _ = tool("crew_check.py", "init", "--root", home)
    assert "would create .crew/frontier-mode.md" in out, out
    os.makedirs(os.path.join(home, ".crew", "context"))
    rc, out, _ = tool("crew_check.py", "check", "--root", home)
    assert "frontier-mode.md" in out.split("missing:")[1], out
    tool("crew_check.py", "init", "--root", home, "--write")
    text = open(os.path.join(home, ".crew", "frontier-mode.md")).read()
    for key in ("window:", "wrap_at:", "autonomy:", "away_word:", "heavy_cap:", "updated:"):
        assert key in text, key
    rc, out, _ = tool("crew_check.py", "check", "--root", home)
    assert "missing: nothing" in out and "member frontier-mode: set" in out, out


def test_crew_merge_never_prints_a_secret():
    home = sandbox()
    path = os.path.join(home, "profile.md")
    with open(path, "w") as fh:
        fh.write("name: x\ndb_password: hunter2hunter2\n\nNotes:\n")
    for pair in ("password=dummy", "api_key=my_real_password_123", "db_password=other"):
        rc, out, err = tool("crew_check.py", "merge", path, pair)
        assert "dummy" not in out + err and "my_real_password_123" not in out + err, (pair, out, err)
        assert "hunter2hunter2" not in out + err and "other" not in out + err, (pair, out, err)
        assert rc == 2, (pair, rc)


def test_crew_log_refuses_colon_secret_and_survives_parallel_writers():
    home = sandbox()
    rc, _, err = tool("crew_check.py", "log", "api_key: abc123", "--root", home)
    assert rc == 2 and "secret" in err
    tool("crew_check.py", "init", "--root", home, "--write")
    script = os.path.join(ROOT, "tools", "crew_check.py")
    procs = [subprocess.Popen([sys.executable, "-I", script, "log", "event %d" % i, "--root", home],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for i in range(12)]
    for p in procs:
        p.wait(timeout=60)
    text = open(os.path.join(home, ".crew", "context", "updates.md"), encoding="utf-8").read()
    lost = [i for i in range(12) if "event %d\n" % i not in text]
    assert not lost, "lost log lines: %r" % lost


def test_crew_check_size_cap_counts_characters_not_bytes():
    home = sandbox()
    tool("crew_check.py", "init", "--root", home, "--write")
    with open(os.path.join(home, ".crew", "context", "state.md"), "w", encoding="utf-8") as fh:
        fh.write("é" * 15000)  # 15,000 characters, 30,000 bytes
    rc, out, _ = tool("crew_check.py", "check", "--root", home)
    assert "over the" not in out, out


# heavy job gate --------------------------------------------------------------------------------------------------

def test_heavy_gate_single_file_tests_and_read_only_helpers_are_light():
    gate = load("heavy_job_gate")
    for cmd in ("pytest tests/test_login.py", "python3 -m pytest tests/test_a.py::test_b -q", "npx vitest run src/a.test.ts",
                "go test ./pkg/auth -run TestLogin", "make help", "make -n"):
        assert not gate.is_heavy(cmd), cmd
    for cmd in ("pytest", "npm test", "npx vitest run", "make", "make build", "cargo test", "npm run build"):
        assert gate.is_heavy(cmd), cmd
    home = sandbox()
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "cwd": home,
               "tool_input": {"subagent_type": "Explore", "prompt": "find x"}}
    rc, out, _ = run_hook("heavy_job_gate.py", payload, {"FM_MEM_RESERVE_GB": "100000"}, home)
    assert out == "", "a read-only helper is not a heavy job: %r" % out
    payload["tool_input"]["subagent_type"] = "general-purpose"
    rc, out, _ = run_hook("heavy_job_gate.py", payload, {"FM_MEM_RESERVE_GB": "100000"}, home)
    assert "capacity is 0" in out, out


def test_heavy_gate_finds_tools_in_a_manual_copy():
    import shutil
    home = sandbox()
    dest = os.path.join(home, "hooks", "frontier-mode")
    os.makedirs(dest)
    shutil.copy(os.path.join(ROOT, "hooks", "heavy_job_gate.py"), dest)
    shutil.copytree(os.path.join(ROOT, "tools"), os.path.join(dest, "tools"))
    proc = subprocess.run([sys.executable, "-I", os.path.join(dest, "heavy_job_gate.py")], capture_output=True, text=True,
                          input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": home,
                                            "tool_input": {"command": "npm run build"}}), timeout=30)
    assert "capacity:" in proc.stdout, proc.stdout + proc.stderr


# skill router ----------------------------------------------------------------------------------------------------

def test_skill_router_stems_plural_forms_alike():
    router = load("skill_router")
    for a, b in (("class", "classes"), ("status", "statuses"), ("process", "processes"), ("file", "files"),
                 ("image", "images"), ("query", "queries"), ("box", "boxes")):
        assert router.stem(a) == router.stem(b), (a, b, router.stem(a), router.stem(b))


# test runner -----------------------------------------------------------------------------------------------------

def test_runner_fails_on_zero_tests_and_disabled_asserts():
    util = load("_util", "tests")
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        assert util.run_tests({}) == 1, "zero tests is a failure"
    folder = sandbox()
    with open(os.path.join(folder, "test_x.py"), "w") as fh:
        fh.write("import sys\nsys.path.insert(0, %r)\nfrom _util import run_tests\n"
                 "def test_a():\n    assert False\n"
                 "sys.exit(run_tests(globals()))\n" % os.path.join(ROOT, "tests"))
    proc = subprocess.run([sys.executable, "-O", os.path.join(folder, "test_x.py")], capture_output=True, text=True)
    assert proc.returncode != 0, "asserts switched off must not pass: %s" % proc.stdout


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
