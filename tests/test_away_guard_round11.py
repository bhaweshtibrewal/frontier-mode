"""Away guard round 11 (0.6.1 review 16). A lone & and ( ) end an invocation for its exemptions. wrangler dev with any
remote form is refused. Netlify aliases and shim suffixes are read as netlify. Plain asserts, no test framework."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _util import run_tests  # noqa: E402
from test_away_guard_round3 import check  # noqa: E402


def test_lone_ampersand_and_parens_end_the_exemption():
    check(["wrangler deploy --dry-run & wrangler deploy", "wrangler deploy --dry-run &wrangler deploy",
           "(wrangler deploy --dry-run); wrangler deploy", "wrangler deploy --dry-run $(wrangler deploy)",
           "wrangler deploy <(echo --dry-run)", "wrangler deploy & echo --dry-run",
           "gh api -X GET repos/o/r & gh api repos/o/r/pulls/1/merge -f sha=x",
           "gh api -X GET x $(gh api repos/o/r/pulls/1/merge -f sha=1)",
           'gh api "repos/o/r/issues?a=1&b=2" -f title=x'],
          ["wrangler deploy --dry-run 2>&1 | tail", "wrangler deploy --dry-run &> log", "wrangler deploy --dry-run >& log",
           "wrangler deploy --dry-run 2>&1 >/dev/null", "gh api -X GET repos/o/r/pulls/1/merge 2>&1 | head",
           "sleep 5 & wait", "npm test & npm run lint"])


def test_wrangler_dev_remote_forms():
    check(["wrangler dev --remote", "wrangler dev --remote=true", "wrangler dev --remote=1", "wrangler dev -r",
           "wrangler dev -rl", "wrangler dev -lr", "npx wrangler dev --port 8787 -r", "wrangler dev --REMOTE"],
          ["wrangler dev", "wrangler dev --local", "wrangler dev --remote=false", "wrangler dev --port 8787",
           "wrangler dev 2>&1 | tail"])


def test_netlify_aliases_and_fail_closed():
    check(["ntl deploy --prod", "ntl env:set K v", "npx ntl sites:delete x", "npx netlify-cli env:set K v",
           "netlify-cli@17 link", "netlify.cmd env:set K v", "ntl.js api deleteSite", "node bin/netlify.js env:set K v",
           "wrangler.bat secret put K", "vercel.exe --prod", "./node_modules/.bin/ntl.ps1 env:set K v"],
          ["ntl status", "ntl --version", "netlify-cli status", "npx netlify-cli status", "ntl.cmd status",
           "vercel.cmd ls", "cat vercel.json", "ls netlify.toml", "grep -n main wrangler.jsonc"])


if __name__ == "__main__":
    sys.exit(run_tests(globals()))
