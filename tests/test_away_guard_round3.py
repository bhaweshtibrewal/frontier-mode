"""Round 3 of the away guard (0.6.0): one normalised word scan instead of a shell parser.

Every bypass from the five automated reviews is here. So are the ways to splice a word that a word scan has to survive
and the time limits. Plain asserts, no test framework."""
import importlib.util
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import ROOT, run_hook, run_tests, sandbox  # noqa: E402

GUARD = os.path.join(ROOT, "hooks", "away_guard.py")


def load():
    spec = importlib.util.spec_from_file_location("away_guard_round3", GUARD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def decide(guard, command):
    try:
        return guard.refused(command)
    except guard.TooMuch:  # too long or too deep: the hook refuses
        return True


def check(refused, allowed=()):
    guard = load()
    wrong = [c for c in refused if not decide(guard, c)]
    assert not wrong, "should be refused: %r" % wrong
    wrong = [c for c in allowed if decide(guard, c)]
    assert not wrong, "should pass: %r" % wrong


READS = ["git log --oneline -5", "git status", "git diff HEAD~1", "git show HEAD", "git fetch origin", "gh api repos/a/b/pulls",
         "gh api -X GET repos/a/b/issues", "gh api --method GET repos/a/b", "gh pr view 5", "gh pr list", "ls -la",
         "npm test", "pushd src", "popd", "echo publisher", "git log --no-merges", "cat migrations/0001.sql"]


def test_review_1_gh_api_pr_and_compose():
    check(["gh api repos/a/b/merges -fbase=main -fhead=x", "gh api -X=POST repos/a/b/merges", "gh api -iXPOST repos/a/b/x",
           "gh api -Fbase=main repos/a/b", "gh pr -R a/b merge 5", "gh pr new --fill", "gh pr --repo=a/b create --fill",
           "gh api -X POST repos/a/b/releases/123", "gh api graphql -f query='mutation { x }'",
           "gh api graphql -F query=@q.graphql", "gh api graphql --input q.json",
           "podman-compose --ansi never push", "podman-compose --parallel 2 push web", "docker-compose -p x push"],
          READS)


def test_review_2_shell_options_aliases_graphql_wrappers():
    check(["bash -euo pipefail -c 'git push'", "git -C /other/repo pu", "git --git-dir=/r/.git pu",
           "git -c alias.p='!git' p push", "git -c alias.x=log x", "gh api graphql -f query=\"$Q\"",
           "gh api graphql -f query='{ viewer { login } }'", "watch 'git push'", "parallel git ::: push",
           "flock /tmp/l -c 'git push'", "script -qc 'git push' /dev/null", "su --command='git push'"])


def test_review_4_option_words_and_brace_lists():
    check(["bash -o -c 'git push'", "bash -oo pipefail -c 'git push'", "bash -login -c 'git push'",
           "gh api graphql -f query={mutation,query}{x}", "gh api graphql -f query=mut{a,}tion", "git p{u,}sh",
           "git p{x,u}sh", "git pu{r..t}h", "git {push,pull}"])


def test_review_5_env_cd_aliases_parallel():
    check(["export GIT_DIR=/r/.git; git pu", "env GIT_CONFIG_GLOBAL=/x git pu", "HOME=/tmp/h git pu",
           "XDG_CONFIG_HOME=/x git pu", "'cd' /repo && git pu", "\"cd\" /repo; git pu", "cd '/repo' && git pu",
           "git -c alias.pu=log pu", "git config alias.x log && git x", "git -C /r g pu", "git -c core.x=1 g pu",
           "parallel git {} ::: push", "parallel git {} ::: pu''sh"])


def test_spliced_words():
    check(["git p''ush", "git p\"\"ush", "git pu\\\nsh", "git pu\\sh", "git${IFS}push", "git p${X}ush", "git pu$1sh",
           "git pu$(:)sh", "git pu``sh", "git pu$@sh", "git $'\\x70ush'", "git $'\\160ush'", "git $'\\u0070ush'",
           "git $\"push\"", "bash -c \"git p\\\"\\\"ush\"", "bash -c \"bash -c \\\"git pu\\\\\\\"\\\\\\\"sh\\\"\"",
           "bash -c \"git \\$'\\\\x70ush'\"", "GIT PUSH", "Git Push origin", "git pu​sh", "git p­ush",
           "ｇｉｔ ｐｕｓｈ", "git pu﻿sh", "git \U0001d429ush",
           "npm run deploy_prod", "./scripts/release.sh", "npm run db:push", "git send-pack x", "hub pull-request"])


def test_a_name_followed_by_a_quote_or_backslash_ends_there():
    # The shell ends $X at the quote, so npm pub$X'lish' runs npm publish when X is empty (seventh review pass).
    check(["npm pub$X'lish'", 'gh pr mer$X"ge" 5', "ver$X\\cel --prod", "docker pu$X''sh img", "npm pub$X\\lish"],
          ["echo $HOME/x", 'echo "$(git log -1)"', "echo ${HOME}"])


def test_nesting_beyond_the_passes_refuses():
    check(["npm pub$(:$(:$(:$(:$(:$(:$(:$(:$(:)))))))))lish", "npm pub$( (:) )lish", "npm pub$(: $((0)))lish",
           "npm pub`: \\`:\\``lish", "echo " + "{a," * 9 + "b" + "}" * 9 + " git p{u,}sh"])


def test_local_forms_do_not_feed_git():
    check(["echo stash push | xargs -n1 git", 'xargs -n1 git <<< "stash push"', "echo pu | xargs git",
           "bash -c 'git stash push'; echo merge-base", "eval git stash push", "echo stash push"],
          ["git stash push", "git merge-base a b", "ls | xargs wc -l"])


def test_review_8_brace_counts_escapes_and_local_position():
    guard = load()
    for command in ("echo {\x00..\U0010ffff}", "echo {a..z}{a..z}", "echo {" + ",".join("x" * 100) + "}"):
        start = time.monotonic()
        assert decide(guard, command), "too many brace words must refuse: %r" % command[:30]
        assert time.monotonic() - start < 0.1, "brace words must be counted before they are built"
    check(["printf 'git pu\\x73h' | sh", 'echo -e "npm pub\\x6cish" | sh', "printf 'npm pub\\154ish' | bash",
           "printf 'vercel\\x20--prod' | sh", "echo git stash push | sh",
           "git -C /r stash push && echo x"],
          # A quoted search pattern is data, even if it mentions a push.
          ["git log --grep 'stash push'", "git stash push", "git merge-base a b", 'echo "a\\tb"', "printf '%s\\n' ok"])


def test_review_9_line_continuations_and_marks_between_levels():
    check(["npm pub$\\\n{X}lish", "npm pub$\\\n(:)lish", "npm pub$X\\\nY'lish'", "git pu\\\nsh",
           "bash -c \"npm pub\\$X\\\"\\\"lish\"", "npm pu\\\nb\\\nl\\\nish"],
          ["git status \\\n  --short", "ls \\\n -la"])


def test_deploy_tools_and_other_writes():
    check(["vercel", "vercel --prod",
           "fly deploy", "flyctl deploy", "twine upload dist/*", "cargo publish", "gem push x.gem", "docker push img",
           "podman push img", "terraform -chdir=x apply", "tofu destroy", "pulumi up", "kubectl -n x apply -f k.yml",
           "helm upgrade x ./c", "alembic upgrade head", "eas submit", "supabase migration up", "gh workflow run ci",
           "gh secret set KEY", "gh repo delete a/b", "gh repo edit --visibility public", "gh issue comment 1 -b x",
           "gh api -X DELETE repos/a/b", "gh api --method PATCH repos/a/b", "gh api repos/a/b -f x=1",
           "gh api repos/a/b --raw-field x=1", "gh api repos/a/b --field x=1", "python manage.py migrate"],
          # Listing, checking identity or status and running a local dev server do not deploy.
          ["npx vercel ls", "wrangler whoami", "bunx wrangler@3 dev", "netlify status",
           "terraform plan", "kubectl get pods", "helm list", "docker build -t web .", "gh workflow list", "gh run view 5"])


def test_local_forms_only_when_no_other_word():
    check(["git stash push && git push", "git merge-base a b; git merge x", "git stash push; gh pr merge 5",
           "git merge-base a b && npm publish"],
          ["git stash push", "git stash push -m wip", "git merge-base main HEAD", "git merge-base --is-ancestor a b"])


def test_git_own_subcommands_pass_and_others_refuse():
    check(["git pu", "git lg", "git ship", "sudo git pu", "(git pu)", "x=1 git pu", "/usr/bin/git pu"],
          ["git", "git --version", "git -C /x status", "git -c color.ui=never log", "git --no-pager diff",
           "git commit -m fix", "git worktree list", "git lfs ls-files"])


def test_20_kb_command_is_refused_fast():
    guard = load()
    command = "echo " + "word " * 4000
    assert len(command) >= 20000
    start = time.monotonic()
    assert decide(guard, command), "a command longer than the cap is refused"
    assert time.monotonic() - start < 0.5


def test_longest_allowed_command_is_checked_fast():
    guard = load()
    command = ("echo " + "a{b,c} $(ls) 'x' \\y " * 1000)[:guard.MAX_WORK]
    start = time.monotonic()
    decide(guard, command)
    assert time.monotonic() - start < 0.5, "%.2f s" % (time.monotonic() - start)


def test_200_deep_nesting_finishes_fast():
    guard = load()
    cases = ["sudo " * 200 + "ls", "bash -c " * 200 + "ls", "echo " + "$(" * 200 + "ls" + ")" * 200,
             "echo " + "{a," * 200 + "b" + "}" * 200, "echo " + "'\"" * 200 + "git push"]
    for command in cases:
        start = time.monotonic()
        verdict = decide(guard, command)
        assert time.monotonic() - start < 0.5, command[:40]
        if "sudo" in command or "bash" in command or "push" in command:
            assert verdict, "should be refused: %r" % command[:40]


def test_hook_refuses_a_20_kb_command_and_a_broken_check():
    home = sandbox()
    run_hook("away_guard.py", {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "away"}, home=home)
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "s1",
               "tool_input": {"command": "echo " + "word " * 4000}}
    rc, _, err = run_hook("away_guard.py", payload, home=home)
    assert rc == 2 and "too long" in err, err
    payload["tool_input"]["command"] = "git status"
    assert run_hook("away_guard.py", payload, home=home)[0] == 0
    payload["tool_input"]["command"] = "git commit -m 'push later'"
    # The quoted message describes a later push. The commit itself stays local.
    assert run_hook("away_guard.py", payload, home=home)[0] == 0
    payload["tool_input"]["command"] = "cat > notes.md <<'EOF'\ngit push\nEOF"
    rc, _, err = run_hook("away_guard.py", payload, home=home)
    assert rc == 2 and "git commit -F" in err, "the note says how to go on: %s" % err


def test_custom_deny_pattern_sees_a_padded_command():
    home = sandbox()
    env = {"FM_AWAY_DENY": r"\bterraform\s+apply\b"}
    run_hook("away_guard.py", {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "prompt": "away"}, env, home)
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "s1",
               "tool_input": {"command": "echo " + "x " * 9000 + "; terraform apply"}}
    rc, _, err = run_hook("away_guard.py", payload, env, home)
    assert rc == 2, "a denied command after padding must be refused: %s" % err
    payload["tool_input"]["command"] = "echo ok; terraform apply"
    assert run_hook("away_guard.py", payload, env, home)[0] == 2
    payload["tool_input"]["command"] = "terraform plan"
    assert run_hook("away_guard.py", payload, env, home)[0] == 0


def test_nothing_happens_outside_away_mode():
    home = sandbox()
    for command in ("git push", "echo " + "word " * 4000, "git pu", "vercel --prod"):
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "s9",
                   "tool_input": {"command": command}}
        assert run_hook("away_guard.py", payload, home=home)[0] == 0, command[:30]


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
