"""Away guard round 10. Exercise the enabled guard's command matcher without running the commands."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_tests  # noqa: E402
from test_away_guard_round3 import check  # noqa: E402


def test_docker_registry_outputs():
    builds = ("docker build", "docker buildx build", "docker buildx b",
              "docker --context remote build", "docker buildx --builder ci build")
    outputs = ("-o", "-o=", "-o ", "--output=", "--output ")
    check([build + " " + flag + "type=registry,name=example/app ." for build in builds for flag in outputs]
          + ['docker build --output "name=example/app,type=registry" .'],
          ["docker build -otype=local,dest=out .", "docker buildx b --output=type=docker .",
           "docker build . | grep type=registry"])


def test_mail_command_positions():
    check(["find . -exec echo {} + -exec mail team {} +"] + [shell + " '" + tool + " team'" for shell in ("bash -c", "sh -c", "zsh -lc")
           for tool in ("mail", "mailx", "sendmail")]
          + ["find . " + flag + " " + tool + r" team {} \;" for flag in ("-exec", "-execdir", "-ok")
             for tool in ("mail", "mailx", "sendmail")],
          ["bash -c 'echo mail'", "sh -c 'echo sendmail'", r"find . -exec echo mailx {} \;"])


def test_pairs_stay_in_one_invocation():
    check(["terraform apply", "kubectl apply -f spec.yml", "helm upgrade app ./chart",
           "terraform plan && kubectl apply -f spec.yml"],
          ["terraform plan && git apply changes.patch", "kubectl get pods; git apply changes.patch",
           "helm list | grep upgrade", "gh pr list && echo edit"])


def test_deploy_cli_reads_and_writes():
    check(["vercel", "vercel --prod", "wrangler deploy", "netlify deploy", "npx wrangler deploy",
           "wrangler deploy --dry-run && wrangler deploy", "kubectl apply -f deploy.yml"],
          ["vercel --version", "vercel ls", "wrangler whoami", "wrangler deployments list",
           "wrangler deploy --dry-run", "netlify status", "kubectl get deploy"])


def test_api_fields_and_method():
    check(["gh api 'repos/a/b/issues?a=x&b=y' -f title=x", "gh api repos/a/b/issues -f title=x", "gh api -X POST repos/a/b/issues -f title=x",
           "gh api -X GET user && gh api repos/a/b/issues -f title=x"],
          ["gh api -X GET user -f q=post", "gh api -X GET repos/a/b/issues -f state=open", "gh api --method GET user/repos -f sort=created"])


def test_masking_never_hides_a_command():
    # A quote in a # comment must not pair with one lines later, and $'\'' is not read by the masking pattern.
    check(["grep -rn \"deploy\" src # won't matter\nnpx wrangler deploy\n# that's it",
           "grep -q x f # don't\ngit push\n# it's done", "grep $'a\\'' f; git push; echo 'x'",
           "grep x f & npm publish", 'git grep -O"sh -c git-push" x', 'git commit -m "x" && bash -c "git push"'],
          ['git commit -am "release notes"', 'git log --grep "push" --oneline', 'git grep -n "deploy"'])


def test_read_forms_that_still_write():
    # vercel with a word it does not know deploys that path; --remote and a false dry run reach the live account.
    check(["vercel status", "vercel ./app", "wrangler dev --remote", "wrangler deploy --dry-run false",
           "echo apply | xargs terraform", "netlify deploy --prod"],
          ["kubectl get deploy/web", "kubectl describe deploy web", "wrangler dev", "vercel inspect x.example",
           "wrangler deploy --dry-run --outdir dist"])


def test_outward_words_in_text():
    check(["git push", "gh pr merge 5", 'git commit -m "document push" && git push',
           'grep -n "deploy" file | npx wrangler deploy', 'git commit -m "$(git push)"'],
          ['git commit -m "document push"', 'grep -n "deploy" file', "grep 'push|publish' notes", "grep -n deploy file"])


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
