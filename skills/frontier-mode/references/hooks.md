# Hooks and tools in this plugin

| Hook | Event | What it does | Turn off |
|---|---|---|---|
| `context_guard.py` | UserPromptSubmit, PostToolUse, PreToolUse (Agent, Task) | Wrap-up reminder at `FM_WRAP_AT`; refuses a fork above `FM_FORK_MAX` and, when `FM_BLOCK_AT` is set, a launch without a fresh resume point | `FM_CONTEXT_GUARD=0` (launch refusals only: `FM_CONTEXT_BLOCK=0`) |
| `wrap_trigger.py` | UserPromptSubmit | Wrap-up protocol when the whole message is `FM_WRAP_PHRASE` | `FM_WRAP_TRIGGER=0` |
| `pre_compact.py` | PreCompact | Keeps the resume pointers in the compaction summary | `FM_PRE_COMPACT=0` |
| `last_asks.py` | Stop, UserPromptSubmit | Saves shell commands and closing questions handed over; `FM_AGAIN_WORD` reprints them; `Next (you): nothing` clears them | `FM_LAST_ASKS=0` |
| `away_guard.py` | UserPromptSubmit, PreToolUse (Bash) | After `FM_AWAY_WORD`, turns away mode on. Refusals are experimental and off by default (a tripwire, not a security boundary); with `FM_AWAY_GUARD=on` it refuses any command that holds an outward word, an outward tool, a gh write or a git subcommand that is not git's own, in any command of a chain (a quoted commit message or grep pattern is data), until the user is back. A tripwire for accidental outward actions, not a security boundary (interpreters and scripts still run); a replay refused 47 percent of ordinary commands, most of them false; see `references/away-mode.md` | refusals on only with `FM_AWAY_GUARD=on` |
| `heavy_job_gate.py` | PreToolUse (Bash, Agent, Task) | Prints the capacity line before heavy jobs (a single-file test run and a read-only helper are not heavy); warns only | `FM_HEAVY_GATE=0` |
| `no_idle_stop.py` | Stop | Blocks an idle stop once; only words in your own Next (me) items count as running, and `BLOCKED:` must start a line | `FM_NO_IDLE=0` |
| `after_compact.py` | SessionStart (compact) | Re-read state files | `FM_AFTER_COMPACT=0` |
| `skill_router.py` | UserPromptSubmit | Names the top two matching skills | `FM_SKILL_ROUTER=0` |
| `agent_tag_guard.py` | PreToolUse (Agent, Task) | Refuses untagged helper launches | off unless `FM_TAG_GUARD=1` |

All hooks use the Python standard library only and fail open: an error never blocks a session. The one exception is
the away guard with `FM_AWAY_GUARD=on` while the user is away: a command it can not check is refused.
Tools (Frontier Mode's own `tools/` folder: two levels above the skill's folder in a plugin install,
`~/.claude/frontier-mode/tools` in a manual copy): `crew_check.py` (setup, crew check,
merge, log), `capacity.py` (heavy-job capacity). Opt-in per
repo: `git-hooks/pre-push` (quota check, protected-paths lock, notes-only block). Detail: `references/landing.md`.
