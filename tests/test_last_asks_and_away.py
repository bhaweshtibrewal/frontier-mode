import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_hook, run_tests, sandbox  # noqa: E402

REPLY = ("Done with the build.\n\nRun this in your terminal:\n```bash\nnpm login\n```\n"
         "Which name do you want for the release?\nNext (me): nothing\nNext (you): run the login above")


def stop(text, sid="s1"):
    return {"hook_event_name": "Stop", "session_id": sid, "last_assistant_message": text}


def prompt(text, sid="s1"):
    return {"hook_event_name": "UserPromptSubmit", "session_id": sid, "prompt": text}


def test_again_reprints_saved_asks():
    home = sandbox()
    rc, out, _ = run_hook("last_asks.py", stop(REPLY), home=home)
    assert rc == 0 and out == ""
    rc, out, _ = run_hook("last_asks.py", prompt("again"), home=home)
    data = json.loads(out)
    assert data["decision"] == "block"
    for word in ("npm login", "Which name", "Next (you): run the login"):
        assert word in data["reason"], word


def test_reply_without_asks_keeps_old_file():
    home = sandbox()
    run_hook("last_asks.py", stop(REPLY), home=home)
    run_hook("last_asks.py", stop("Still reading the logs, nothing new yet."), home=home)  # 0.6.0: "Next (you): nothing" clears
    rc, out, _ = run_hook("last_asks.py", prompt("Again."), home=home)
    assert "npm login" in out


def test_other_prompts_and_no_file_pass_through():
    home = sandbox()
    rc, out, _ = run_hook("last_asks.py", prompt("again"), home=home)
    assert out == "", "no saved file means the prompt goes through"
    run_hook("last_asks.py", stop(REPLY), home=home)
    rc, out, _ = run_hook("last_asks.py", prompt("try again with the other name"), home=home)
    assert out == ""
    rc, out, _ = run_hook("last_asks.py", prompt("again"), {"FM_LAST_ASKS": "0"}, home=home)
    assert out == ""


def bash(cmd, sid="s1"):
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": sid, "tool_input": {"command": cmd}}


def test_away_guard_blocks_push_only_while_away():
    home = sandbox()
    rc, _, _ = run_hook("away_guard.py", bash("git push origin main"), home=home)
    assert rc == 0, "not away yet"
    rc, out, _ = run_hook("away_guard.py", prompt("away"), home=home)
    assert "Away mode is on" in out
    rc, _, err = run_hook("away_guard.py", bash("git push origin main"), home=home)
    assert rc == 2 and "away" in err
    rc, _, _ = run_hook("away_guard.py", bash("npm test"), home=home)
    assert rc == 0
    for safe in ("cat migrations/0001.sql", "git status", "ls -la"):
        rc, _, _ = run_hook("away_guard.py", bash(safe), home=home)
        assert rc == 0, safe
    # Since 0.6.0 a word anywhere refuses while away (echo release notes was allowed before). Since 0.6.1 a grep
    # pattern is data: grep -r deploy . only reads.
    for risky in ("cd app && git push", "npm publish", "npx wrangler deploy", "echo release notes"):
        rc, _, _ = run_hook("away_guard.py", bash(risky), home=home)
        assert rc == 2, risky
    rc, _, _ = run_hook("away_guard.py", bash("grep -r deploy ."), home=home)
    assert rc == 0, "a grep pattern only reads"
    run_hook("away_guard.py", prompt("I am back, what landed?"), home=home)
    rc, _, _ = run_hook("away_guard.py", bash("git push origin main"), home=home)
    assert rc == 0, "marker clears when the user is back"


def test_away_guard_custom_word_pattern_and_off():
    home = sandbox()
    env = {"FM_AWAY_WORD": "afk", "FM_AWAY_DENY": r"\bterraform\s+apply\b"}
    run_hook("away_guard.py", prompt("afk"), env, home)
    rc, _, _ = run_hook("away_guard.py", bash("terraform apply"), env, home)
    assert rc == 2
    rc, _, _ = run_hook("away_guard.py", bash("git push"), env, home)
    assert rc == 2, "since round 9 a custom pattern adds to the built-in rules"
    rc, _, _ = run_hook("away_guard.py", bash("git push"), dict(env, FM_AWAY_DENY_ONLY="on"), home)
    assert rc == 0, "FM_AWAY_DENY_ONLY=on replaces the built-in word and git checks"
    rc, _, _ = run_hook("away_guard.py", bash("terraform apply"), dict(env, FM_AWAY_GUARD="0"), home)
    assert rc == 0
    rc, _, _ = run_hook("away_guard.py", None, raw="nope", home=home)
    assert rc == 0


# Since 0.6.0 (round 3) the guard refuses any outward word anywhere while away, so the last lines of REFUSED were
# allowed before: a word in a message, a file name, a comment or a here-document. vercel or wrangler in any form is refused too.
REFUSED = """git -C /x push origin main
git --no-pager push
FOO=1 git push
A=1 B='two words' git -c user.name=x push
npm test<NL>git push
npm test && \\<NL>  git push
sudo -u bob git push
env A=1 git push
time git push
timeout 60 git push
if true; then git push; fi
(cd app && git push)
echo $(git push)
echo "`git push`"
bash -c "npm test && git push"
bash -lc 'git push'
eval "git push"
ssh host "cd app && git merge main"
/usr/bin/git push
GIT PUSH
git subtree push --prefix x origin main
gh pr merge 5 --squash
gh pr create --title x
gh -R a/b pr merge 5
terraform apply
terraform -chdir=infra apply -auto-approve
kubectl -n shop apply -f x.yml
helm upgrade app ./chart
pulumi up
docker push a/b
bash deploy.sh
./scripts/deploy.sh staging
sh ./bin/release-all.sh
python3 tools/publish_all.py
vercel --prod
vercel
npx vercel --prod
npx -y wrangler deploy
pnpm dlx wrangler deploy
npm run deploy:prod
python manage.py migrate
python3 app/manage.py migrate
npx drizzle-kit push
make deploy
xargs -n1 git push < list
bash <<EOF<NL>git push<NL>EOF
x="$(cd app && git push)"
echo "$(true; git push)"
echo "$(cd app; ./scripts/deploy.sh)"
echo "<<EOF"<NL>git push
echo $((1<<2))<NL>git push<NL>2
cat <<<EOF<NL>git push
cat <<EOF<NL>$(cd app && git push)<NL>EOF
cat <<EOF<NL>`npm publish`<NL>EOF
'git' "push"
g\\it push
echo $'\\''; git push; echo $'\\''
echo "$(make -C app deploy)"
echo "$(make -j deploy)"
echo "$(make -j 4 deploy)"
make -j deploy
make -j 4 deploy
twine upload dist/*
python3 -m twine upload dist/*
python3.12 -I -m twine upload dist/*
alembic upgrade head
alembic -c db/alembic.ini downgrade -1
python -m alembic upgrade head
uv run alembic upgrade head
poetry run twine upload dist/*
wrangler d1 migrations apply DB --remote
npx wrangler d1 migrations apply DB
wrangler rollback
supabase migration up
supabase --workdir app migration up --linked
eas submit -p ios
eas update --branch production
vercel promote https://x.example
vercel --scope team rollback
echo "$(alembic upgrade head)"
cat > notes.md <<'EOF'<NL>git push<NL>EOF
alembic revision -m "upgrade the users table"
cat deploy.sh
eas build --message "update the app"
echo "terraform apply"
node scripts/release-check.js
npm run build # then git push
python3 tests/test_deploy.py
supabase migration up --local
wrangler d1 migrations apply DB --local
git commit -m "$(cat <<'EOF'<NL>Make the deploy notes shorter<NL><NL>Release notes for npm users; the push hook is just clearer.<NL>EOF<NL>)"
cat > plan.md <<'EOF'<NL># How we release<NL>1. Run the tests<NL>2. Ask before the deploy<NL>EOF""".split("\n")

# Messages and search patterns are data. Version, log and migration listings only read.
ALLOWED = """git commit -m "ready; git push comes later"
git log --grep push
grep -rn "git push" .
vercel --version
vercel logs
wrangler d1 migrations list DB
git merge-base main HEAD
git -C /x status
git stash push
terraform plan
kubectl get pods
docker build .
gh pr view 5
twine check dist/*
python3 -m pytest tests
python3 -m http.server
alembic current
uv run pytest
supabase migration new add_users
npm test
bash run_tests.sh
echo "$(git log --oneline -1)" && git status
for f in $(ls docs); do wc -l $f; done
git commit -F message.txt
N=$(npm view react version); echo $N""".split("\n")


def test_away_guard_reads_every_part_of_the_command():
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks", "away_guard.py")
    spec = importlib.util.spec_from_file_location("away_guard_under_test", path)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)

    def decide(command):
        try:
            return guard.refused(command)
        except guard.TooMuch:  # too long, too deep or too tangled to check: the hook refuses
            return True
    wrong = [c for c in REFUSED if not decide(c.replace("<NL>", "\n"))]
    assert not wrong, "allowed: %r" % wrong
    wrong = [c for c in ALLOWED if decide(c.replace("<NL>", "\n"))]
    assert not wrong, "refused: %r" % wrong


def test_away_guard_end_to_end_on_two_lines():
    home = sandbox()
    run_hook("away_guard.py", prompt("away"), home=home)
    for cmd in ("npm test\ngit push", "git -C /x push origin main", "gh pr merge 5"):
        assert run_hook("away_guard.py", bash(cmd), home=home)[0] == 2, cmd
    assert run_hook("away_guard.py", bash("git push"), {"FM_AWAY_DENY": "("}, home)[0] == 2, "a bad pattern keeps the list"
    run_hook("away_guard.py", prompt("<task-notification>\n<status>completed</status>"), home=home)
    assert run_hook("away_guard.py", bash("git push"), home=home)[0] == 2, "a finished job is not the user"


def test_away_guard_says_when_it_cannot_be_switched_on():
    home = sandbox()
    os.mkdir(os.path.join(home, "state"))
    os.chmod(os.path.join(home, "state"), 0o777)
    rc, out, _ = run_hook("away_guard.py", prompt("away"), home=home)
    assert rc == 0 and "could NOT be switched on" in out


def test_again_says_when_the_saved_text_was_cut():
    home = sandbox()
    run_hook("last_asks.py", stop("Run this:\n```bash\n" + "echo long line\n" * 900 + "```"), home=home)
    assert "cut here" in json.loads(run_hook("last_asks.py", prompt("again"), home=home)[1])["reason"]


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
