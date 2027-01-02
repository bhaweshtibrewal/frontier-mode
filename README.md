<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.png">
  <img src="assets/header-light.png" alt="Frontier Mode: The working habits your coding agent is missing: plan, delegate, save and keep going. A free, open-source AI agent by Bhawesh Tibrewal." width="100%">
</picture>

# Frontier Mode: your coding agent at full power

One skill and ten hooks for a coding agent that runs plugin hooks (see Requirements). Each hook has an off switch.

<h3>The working habits your coding agent is missing: plan, delegate, save and keep going.</h3>

<a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-licence-dark.svg"><img src="assets/badge-licence-light.svg" alt="Licence: APACHE-2.0" height="30"></picture></a> <a href="CHANGELOG.md"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-version-dark.svg"><img src="assets/badge-version-light.svg" alt="Version: 0.6.1" height="30"></picture></a> <a href="https://www.npmjs.com/package/bhaweshtibrewal-crew"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-mcp-dark.svg"><img src="assets/badge-mcp-light.svg" alt="Mcp: ON NPM" height="30"></picture></a> <a href="https://bhaweshtibrewal.com/ai-agents/frontier-mode/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-site-dark.svg"><img src="assets/badge-site-light.svg" alt="Website of the crew" height="30"></picture></a>

<h3><a href="#quick-install">Install</a> &nbsp;·&nbsp; <a href="https://github.com/bhaweshtibrewal/ai-agents">The whole AI crew</a></h3>

<p><picture><source media="(max-width: 600px)" srcset="assets/demo-phone.svg"><img src="assets/demo.svg" alt="A captured run of crew_check.py: a dry run first, then it creates the saved context files." width="100%"></picture></p>

</div>

**Frontier Mode** is a free, open-source plugin that puts your AI coding agent in frontier mode: plan, delegate, save and keep going. One skill and ten small
hooks make a single session work like a disciplined multi-agent team: right-sized work, short task cards for
subagents, hard limits, state on disk and no turn that ends with a plan nobody started. It is for developers and
teams who run long coding agent sessions with helper agents.

Frontier Mode is the operating mode any AI agent can run in: it plans, delegates, saves context and keeps going. It is
part of [Bhawesh Tibrewal's AI Crew](https://github.com/bhaweshtibrewal/ai-agents), a crew of AI agents, each one the lead for its own job. See the whole AI crew on [the website](https://bhaweshtibrewal.com/ai-agents/).

## What it does

<h3>Every helper carries a task tag</h3>

<img align="right" src="assets/row-1.svg" alt="Every helper carries a task tag: a captured run" width="470">

With the tag guard on, a helper launch without a tag is refused with the fix in the message.

<br clear="all">

<h3>No turn ends on a plan nobody started</h3>

<img align="right" src="assets/row-2.svg" alt="No turn ends on a plan nobody started: a captured run" width="470">

If a reply promises work and shows no sign it began, the stop hook blocks the stop once and says why.

<br clear="all">

<h3>It survives a compaction</h3>

<img align="right" src="assets/row-3.svg" alt="It survives a compaction: a captured run" width="470">

Before a compaction it tells the summary what to carry over, so the next turn starts from files on disk.

<br clear="all">

**What it won't do:** push, deploy, release or commit to a shared branch unless you or the project's own written rules say so.

<details>
<summary><b>Everything it does, in full</b></summary>

| Habit | In short |
|---|---|
| Size every ask | S inline, M one helper, L plan then helpers, R parallel readers |
| Short task cards | Under about 6,000 characters. Paths, not pastes. One tag per deliverable chain. |
| Limits and checkpoints | About 40 calls then hand back. Hard stop at 75 calls or any compaction. |
| Hand-back means done | Read the handoff. Never message a finished helper. Fresh helper for the next step. |
| Preview early, done in full | First version fast, labelled a preview. Done means the ask in full, with evidence. Touched tests only. Full suite once per branch. |
| Lean review | Builder self-checks, then one independent reviewer given the code, never the builder's own verdict. `FILE:LINE \| severity \| problem \| fix` findings, one fix round, no audit of an audit. Ordinary work ships first. Full checks for money, legal, security and migrations. |
| Ask only real questions | Money, legal, messages to people, pushes and deploys, real choices. One recommended option. |
| Save as you go | Decisions and state go to disk the moment they happen. Nine-file folder standard. |
| Wrap up and keep going | At a context threshold: save state, then continue. |
| Survive compaction | State files come before the summary after a compaction. |
| Never end idle | Every turn ends with `Next (me)` and `Next (you)`. Own items start now. |
| Self-setup | On first use it detects your project, asks at most 5 questions with defaults and writes `.crew/` (never a secret, never over your edits). |
| Context management | Saved knowledge in `.crew/context/`: state, resume point, decisions with your words, lessons, dated updates. Split at a cap, never trimmed. |
| Crew check | Say "crew check": which crew members are set up, which files are stale, missing or over the cap. |
| Away mode and "again" | Say "away" and it builds unblocked work but never pushes or deploys. Say "again" to reprint the last commands and questions word for word. |

</details>

<details>
<summary><b>Repeat the runs on this page</b></summary>

Every terminal on this page is a captured run of the files in this repo. Nothing in it was edited, long lines are only
wrapped. To repeat them:

```bash
git clone https://github.com/bhaweshtibrewal/frontier-mode
cd frontier-mode
mkdir project
python3 tools/crew_check.py init --root project
python3 tools/crew_check.py init --root project --write
echo '{"tool_name":"Agent","tool_input":{"description":"Fix the login redirect"}}' | FM_TAG_GUARD=1 python3 hooks/agent_tag_guard.py
echo '{"last_assistant_message":"Next (me): run the test suite"}' | python3 hooks/no_idle_stop.py
echo '{}' | python3 hooks/pre_compact.py | head -2
```

</details>

## Quick install

```
/plugin marketplace add bhaweshtibrewal/frontier-mode
/plugin install frontier-mode@frontier-mode
```

The plugin adds hooks to every session, so read [What this plugin changes](#what-this-plugin-changes) first. Each
hook has an off switch. The manual copy and the `AGENTS.md` route for other agents are under [Install](#install).

## Use it over MCP

Load Frontier Mode's operating guide into any MCP client with the
free local server of the crew:

```
npx -y bhaweshtibrewal-crew --only frontier-mode
```

The guide comes over MCP. The ten hooks come with the plugin, so in an agent that runs plugin hooks (see Requirements) add them with:

```
/plugin marketplace add bhaweshtibrewal/frontier-mode
/plugin install frontier-mode@frontier-mode
```

<details>
<summary><b>What this plugin changes: read this before you install</b></summary>

## What this plugin changes

Install it only if you want these changes. Each one has an off switch.

**The skill** (`skills/frontier-mode/SKILL.md`) loads when you launch or brief helper agents, plan work across
several helpers or sessions, wrap up, recover from a compaction or ask for it by name. It is not meant for quick
questions or small edits. While it is loaded it tells your agent to:

- size each ask and use the fewest helpers, with call and context limits;
- write state files in a task folder in your project (`README.md` and `updates.md` on the first turn, up to nine
  files such as `Memory.md` and `handoff.md` at wrap-up);
- decide ordinary work itself and ask you about money, legal wording, messages to people, public statements and
  real choices between options;
- never push, deploy, release or commit to a shared branch unless you told it to (or your project's own written
  rules say so), and commit work in progress only on a local branch you own when your project's rules allow it;
- keep working after a wrap-up instead of suggesting a new session, and end each turn with a `Next (me)` and
  `Next (you)` block.

To turn the skill off, disable the plugin (run `/plugin` and disable `frontier-mode`), or delete the skill folder if
you copied it by hand.

**The hooks** (in `hooks/`, Python standard library, no network calls, every one fails open except the away guard with `FM_AWAY_GUARD=on` while you are away):

| Hook | When it runs | What it does | Off switch |
|---|---|---|---|
| `context_guard.py` | Every prompt and after every tool call | Starts a short Python process each time (a small, constant cost per tool call) that reads the end of the transcript. Once per climb past `FM_WRAP_AT` tokens it adds a reminder to save state and keep working. Keeps one small marker file per session in `FM_STATE_DIR`. | `FM_CONTEXT_GUARD=0` |
| `skill_router.py` | Every prompt | Adds a line naming up to two installed skills that match the message. | `FM_SKILL_ROUTER=0` |
| `no_idle_stop.py` | When the agent tries to end its turn | If the reply has a `Next (me):` line with unstarted work and no line starting with `BLOCKED:`, it blocks the stop once and tells the agent to start that work (or move anything that needs your yes to `Next (you)`). A reply without that label is never blocked. Only running words in your own items count, never words under `Next (you)`. | `FM_NO_IDLE=0` |
| `after_compact.py` | Right after a compaction | Adds a reminder to re-read `Memory.md`, `handoff.md` and `updates.md` before carrying on. | `FM_AFTER_COMPACT=0` |
| `agent_tag_guard.py` | Before each helper launch | Off by default. When on, refuses a helper launch whose description does not start with `[task:<id>]`. | On only with `FM_TAG_GUARD=1` |
| `context_guard.py` (launch check) | Before each helper launch | Refuses a fork above `FM_FORK_MAX` (a fork carries the whole history). When `FM_BLOCK_AT` is set, refuses a launch above it until a fresh resume point is written. | `FM_CONTEXT_BLOCK=0` |
| `wrap_trigger.py` | Every prompt | Adds the wrap-up protocol only when your whole message is the wrap phrase (default "wrap up everything"). | `FM_WRAP_TRIGGER=0` |
| `pre_compact.py` | Before a compaction | Asks the summary to keep the resume pointers, helper states and your decisions in full. | `FM_PRE_COMPACT=0` |
| `last_asks.py` | End of turn and every prompt | Saves shell commands (fences marked bash, sh, shell, zsh or console) and the closing questions handed to you in one per-session file in `FM_STATE_DIR`; `Next (you): nothing` clears it. When your whole message is "again", shows that file word for word without a model call. | `FM_LAST_ASKS=0` |
| `away_guard.py` | Every prompt and before shell commands | After you say the away word, turns away mode on and points the agent at the away rules. Refusals are experimental and off by default: with `FM_AWAY_GUARD=on` it refuses any shell command that holds an outward word (push, merge, publish, deploy, release, migrate), a deploy tool other than its read commands (vercel, wrangler, netlify), a gh write, a `gh api` write or a git subcommand that is not git's own (an alias can hide a push), until your next message. It checks each command of a chain on its own and reads a quoted commit message or a grep pattern as data. A tripwire for accidental outward actions, not a security boundary: interpreters and scripts still run while away. False positives are accepted: on 3,288 real commands it refuses 47 percent; 24 of a sampled 30 refusals were false (a note or heredoc that says push, a folder named release, a name built at run time after a pipe). It does not see commands built from variables, other web requests (`curl`), project scripts (`npm run x`) or scripts whose name says nothing. Real protection is branch protection and tokens without write rights. Off, it refuses nothing and tells the agent once that outward actions wait for you. | refusals on only with `FM_AWAY_GUARD=on` |
| `heavy_job_gate.py` | Before heavy shell commands and helper launches | Prints how many heavy jobs the machine can take now (`tools/capacity.py`). A single-file test run and a read-only helper are not heavy. Warns only. | `FM_HEAVY_GATE=0` |

Set these variables in your shell or in the `env` block of your agent's `settings.json`. The plugin changes
nothing else on your machine: no settings files, no git config and no files outside your project's task folders,
its `.crew/` folder and the state folder. The `git-hooks/pre-push` template is opt-in: copy it into one repo's
`.git/hooks/` yourself.

</details>

<details>
<summary><b>First run, a demo and how it works</b></summary>

## First run

Install it and start working. The first time it is needed in a project, Frontier Mode looks for `.crew/profile.md`
and `.crew/frontier-mode.md`. If they are missing it detects what it can (instruction files, task folders, git
branch, CI, machine capacity), asks at most 5 short questions with a default for each (context window, autonomy level,
where records live, where you review, away word) and shows the files it will write before writing them. Say "skip" to
use the defaults and get on with the task, "reconfigure" to change answers later and "crew check" to see what is set
up. Every other crew member reads the same `.crew/profile.md`, so you answer the shared questions once.

## Demo: a task card and a Next block

A helper agent gets a short task card, not a wall of pasted context. This is the start of the template in
`skills/frontier-mode/references/templates/task-card.md`:

```
GOAL
<One or two sentences on the outcome.>

CONTEXT (read first)
- <path>: <why it matters>
- <path>, lines <a>-<b>: <why>

READ ONLY
- <paths>

WRITE ONLY
- <paths>
- Branch or worktree: <name>

DONE WHEN
- <check 1, for example: tests in tests/test_export.py pass>
- <check 2, for example: the page renders at the local URL with no console errors>
```

Every turn then ends with a Next block. If `Next (me)` lists work that was never started, the no-idle-stop hook
blocks the stop once and tells the agent to start it:

```
Next (me): add the export tests
Next (you): nothing
```

## How it works: the hooks

| Hook | Agent event |
|---|---|
| `context_guard.py` | UserPromptSubmit, PostToolUse |
| `skill_router.py` | UserPromptSubmit |
| `no_idle_stop.py` | Stop |
| `after_compact.py` | SessionStart (compact) |
| `agent_tag_guard.py` | PreToolUse (Agent, Task) |
| `wrap_trigger.py` | UserPromptSubmit |
| `pre_compact.py` | PreCompact |
| `last_asks.py` | Stop, UserPromptSubmit |
| `away_guard.py` | UserPromptSubmit, PreToolUse (Bash) |
| `heavy_job_gate.py` | PreToolUse (Bash, Agent, Task) |

The context guard also runs on PreToolUse (Agent, Task) for the launch check.

For each hook's job and its off switch, see "What this plugin changes" above.

All hooks are plain Python (standard library only, Python 3.8 or newer). Every hook fails open:
an error prints nothing and never blocks your session. The one exception is the away guard with
`FM_AWAY_GUARD=on` while you are away: a command it can not check (too long, too deeply nested, too tangled or an error) is refused.

### Settings

| Variable | Default | Meaning |
|---|---|---|
| `FM_WRAP_AT` | `140000` | Context tokens that trigger the wrap-up reminder |
| `FM_REARM_AT` | 60 percent of `FM_WRAP_AT` | Below this the reminder re-arms (after a compaction) |
| `FM_STATE_DIR` | `$XDG_STATE_HOME/frontier-mode`, else `~/.local/state/frontier-mode` | Where the context guard keeps its small per-session marker (a private 0700 folder of your own; the hook refuses a symlink or a folder others can write) |
| `FM_SELF_LABELS` | `Next (me):` | Labels the no-idle-stop hook reads as the agent's own list, separated by `\|` (for example `Next (me):\|Me:`) |
| `FM_SKILL_DIRS` | project and user `.claude/skills` | Folders the skill router scans (OS path separator). Plugin skills are not scanned unless you add their folders. |
| `FM_ROUTER_TOP` | `2` | Skills the router names |
| `FM_ROUTER_MIN` | `4.0` | Minimum match score |
| `FM_TAG_GUARD` | `0` | Set to `1` to turn on the tag guard |
| `FM_FORK_MAX` | 70 percent of `FM_WRAP_AT` | Largest context a fork may start from |
| `FM_BLOCK_AT` | `0` (off) | Context above which a helper launch needs a resume point written in the last `FM_MARKER_TTL_MIN` (30) minutes |
| `FM_WRAP_PHRASE` | `wrap up everything` | Whole-message phrase for the wrap-up protocol |
| `FM_AGAIN_WORD` | `again` | Whole-message word that reprints the last asks |
| `FM_AWAY_WORD`, `FM_AWAY_DENY`, `FM_AWAY_DENY_ONLY` | `away`, no pattern, off | A valid pattern adds to the built-in rules. Set `FM_AWAY_DENY_ONLY=on` to replace the word and git checks instead |
| `FM_HEAVY_PATTERNS` | common build, test, render and browser commands | What the heavy job gate treats as heavy |
| `FM_MEM_RESERVE_GB`, `FM_BUILDER_GB`, `FM_DISK_FLOOR_GB`, `FM_BUILDER_DISK_GB`, `FM_CAP` | `4`, `2`, `10`, `3`, `3` | The capacity formula (`references/machine-capacity.md`) |
| `FM_STALE_DAYS`, `FM_SPLIT_AT_CHARS` | `90`, `20000` | When crew check calls a file stale, and the size cap for context files |
| `FM_CONTEXT_GUARD`, `FM_NO_IDLE`, `FM_AFTER_COMPACT`, `FM_SKILL_ROUTER`, `FM_WRAP_TRIGGER`, `FM_PRE_COMPACT`, `FM_LAST_ASKS`, `FM_HEAVY_GATE` | `1` | Set to `0` to turn a hook off |
| `FM_AWAY_GUARD` | off | `on` turns the away guard's command refusals on (experimental; about half of ordinary commands refused) |

With a 1M context window, raise `FM_WRAP_AT` (for example to `300000`). Keep the client's auto-compact window above
`FM_WRAP_AT` (wrap at about 75 percent of it) so state is saved before any compaction.

</details>

<details>
<summary><b>Example prompts</b></summary>

## Example prompts

```text
Use frontier-mode for this. Add CSV export to the reports page and cover it with tests.
```

```text
wrap up everything
```

```text
The session just compacted. Re-read the task's state files and carry on from the handoff.
```

</details>

<details>
<summary><b>How it compares and what it does not do</b></summary>

## Frontier Mode compared with an unmanaged coding agent session

Agent sessions fail in the same few ways. Frontier Mode fixes these with habits (the skill) and guard rails (the hooks).

| What goes wrong | Unmanaged session | With Frontier Mode |
|---|---|---|
| Subagent count | A small fix gets a team of helpers. Tokens burn and nothing ships faster. | Every ask is sized first: S inline, M one helper, L plan then helpers, R parallel readers |
| Briefing | A helper gets a wall of pasted context and a vague goal. It drifts. | A task card under about 6,000 characters. Paths, not pastes. |
| Finished helpers | Someone messages a finished helper, which reloads its whole context to answer one line. | Hand-back means done. A fresh helper takes the next step. |
| Context compaction | Context fills up, the session compacts and the plan in the chat is gone. | State is saved to disk as work happens and re-read right after a compaction |
| Idle endings | The reply ends with "next I will..." and then the turn stops. Nothing happens. | The no-idle-stop hook blocks that stop once and tells the agent to start the work |
| Permission pauses | Every small step pauses for permission that was never in doubt. | The agent asks only real questions: money, legal, messages to people, pushes and deploys, real choices |

## What Frontier Mode does not do

- It is not meant for quick questions or small edits. The skill loads for work that runs through helper agents.
- The hooks make no network calls. They are plain Python on the standard library and every one fails open, except the away guard with `FM_AWAY_GUARD=on` while you are away.
- It does not push, deploy, release or commit to a shared branch unless the user said so or the project's own
  written rules say so.
- It does not touch settings files or git config. It writes only to the project's task folders and its state folder.
- The `AGENTS.md` route for other coding agents carries the method without the hooks.

</details>

<details>
<summary><b>Use it with any AI assistant or agent</b></summary>

## Use it with

Frontier Mode is one folder in the open Agent Skills format (`skills/frontier-mode/SKILL.md`), so any AI assistant or agent that loads that format can use it as a skill. This repo's CI checks the format with the Agent Skills validator.

| Where you work | How to add it |
| --- | --- |
| A coding agent that loads skills | Copy `skills/frontier-mode/` into `.agents/skills/` in the project or `~/.agents/skills/` for every project, or into the skills folder your agent's docs name |
| An assistant with a plugin marketplace | `/plugin marketplace add bhaweshtibrewal/ai-agents` then `/plugin install frontier-mode@bhaweshtibrewal` |
| A chat assistant that takes skill uploads | Upload the folder, a `.zip` of it (ready on the [latest release](https://github.com/bhaweshtibrewal/frontier-mode/releases/latest)) or `SKILL.md` as a skill, with code execution on where it asks |
| A chat assistant without skills | Add `SKILL.md` to a project and ask it to follow the file |
| Any assistant that speaks MCP | Add `npx -y bhaweshtibrewal-crew --only frontier-mode` as an MCP server |
| A local agent on a local model | Copy the folder into the agent's skills folder, the same way as a coding agent |
| Any other agent | Point it at `AGENTS.md`, or paste `SKILL.md` into its instructions |

One copy into the shared `.agents/skills/` folder serves every agent that reads it:

```bash
git clone https://github.com/bhaweshtibrewal/frontier-mode
mkdir -p ~/.agents/skills && cp -R frontier-mode/skills/frontier-mode ~/.agents/skills/
```

Helper scripts run only where the agent can run code. Some hosted assistants give them no internet access.

</details>

<details>
<summary><b>FAQ</b></summary>

## FAQ

### What is Frontier Mode?

Frontier Mode is a free, open-source agent plugin published as part of Bhawesh Tibrewal's AI Crew. It
is one skill and ten hooks that give a session working habits: size every ask, brief subagents with short task
cards, keep call and context limits, save state to disk, recover after a compaction and never end a turn idle.

### How do I stop a coding agent ending a turn with a plan it never started?

Install Frontier Mode and end turns with a Next block. When the `Next (me):` line lists unstarted work and there is no
`BLOCKED:` line, the `no_idle_stop.py` hook blocks the stop once and tells the agent to start that work. A reply
without that label is never blocked. The hook is turned off with `FM_NO_IDLE=0`.

### How does Frontier Mode handle context compaction?

Two hooks cover it. `context_guard.py` reads the end of the transcript and, once per climb past `FM_WRAP_AT`
tokens (default 140000), adds a reminder to save state and keep working. `after_compact.py` runs right after a
compaction and adds a reminder to re-read `Memory.md`, `handoff.md` and `updates.md` before carrying on.

### How many subagents should a coding agent task use?

The fewest that fit the size of the ask. Frontier Mode sizes every ask first: S is handled inline, M gets one
helper, L gets a plan and then helpers, R gets parallel readers. A helper checkpoints at about 40 calls and stops
hard at 75 calls or any compaction.

### What is a task card?

A task card is the brief a helper agent gets: goal, context to read first, read-only paths, write-only paths, done
checks, tests, limits and the hand-back format. It stays under about 6,000 characters and uses paths, not pastes.
The template is in `skills/frontier-mode/references/templates/task-card.md`.

### Does Frontier Mode change settings or send data anywhere?

No. The hooks use only the Python standard library and make no network calls. The plugin changes no settings files
and no git config. It writes only to the project's task folders and to one small state folder, and every hook has
an off switch.

### Does Frontier Mode work with my AI assistant?

Yes. Frontier Mode is a skill in the open Agent Skills format, so any AI assistant or agent that loads `SKILL.md` folders can use it: coding agents, chat assistants that take skill uploads and local agents. One that does not load skills can follow `AGENTS.md`. Every route is under [Use it with](#use-it-with).

### Is Frontier Mode free?

Yes. It is licensed under Apache-2.0, so it can be used, changed and shared, in commercial work too.

</details>

<details>
<summary><b>Every install route, use and tests</b></summary>

## Install

### Plugin marketplace

```
/plugin marketplace add bhaweshtibrewal/frontier-mode
/plugin install frontier-mode@frontier-mode
```

From a local clone instead:

```
git clone https://github.com/bhaweshtibrewal/frontier-mode
/plugin marketplace add ./frontier-mode
/plugin install frontier-mode@frontier-mode
```

### Manual copy

1. Copy `skills/frontier-mode/` to `~/.claude/skills/frontier-mode/` (or to `.claude/skills/` in a project).
2. Copy the `hooks/` and `tools/` folders side by side into `~/.claude/frontier-mode/` (so you get
   `~/.claude/frontier-mode/hooks/` and `~/.claude/frontier-mode/tools/`). The heavy job gate looks for `tools/` next to
   `hooks/` (or inside it, or at `FM_TOOLS_DIR`).
3. Add the hooks to `~/.claude/settings.json`. Use `hooks/hooks.json` as the model and replace
   `${CLAUDE_PLUGIN_ROOT}` with `~/.claude/frontier-mode`. The skill runs its tools from the same place.

### Other agents

Copy `AGENTS.md` to the root of your repo, or merge its sections into the one you have.
It carries the same method without the hooks.

## Use

The skill loads when a task fits its description. You can also ask for it by name:
"use frontier-mode for this". End your turns with the Next block:

```
Next (me): add the export tests
Next (you): nothing
```

## Test

```
python3 tests/run_all.py
```

The tests run each hook as a subprocess against synthetic input in a temp folder. They never read or
write your real agent files.

</details>

<details>
<summary><b>Repo layout</b></summary>

## Repo layout

```
.claude-plugin/       plugin.json and marketplace.json
skills/frontier-mode/   SKILL.md, references/ and templates/
hooks/                the ten hooks and hooks.json
git-hooks/pre-push    opt-in per-repo push guard (quota check, protected paths, notes-only block)
tests/                plain Python tests for every hook and tool
tools/crew_check.py   .crew/ setup, crew check, safe merge and dated log
tools/capacity.py     how many heavy jobs the machine can take now
tools/check_repo.py   leak and style lint (reads banned words from CHECK_BANNED_WORDS)
AGENTS.md             the same method for other agents
assets/               README banners and the social preview image (SVG sources, PNG renders)
llms.txt              a short map of this repo for coding agents
CITATION.cff          how to cite this repo
```

</details>

## Requirements

Its ten hooks run in one coding agent today: Claude Code (plugin hooks). The skill text itself works in any AI assistant or agent.

## Make this agent better

Did it get something wrong? You can help from your browser. No terminal and no setup.

- **Tell us what went wrong:** [open the form](https://github.com/bhaweshtibrewal/frontier-mode/issues/new?template=agent-got-it-wrong.yml&agent=Frontier%20Mode). It asks three things: what you asked, what came back and what you expected.
- **Fix the words yourself:** [open this agent's text](https://github.com/bhaweshtibrewal/frontier-mode/edit/main/skills/frontier-mode/SKILL.md), change it and press the green button. GitHub makes
  your own copy and the pull request.
- **Suggest an agent we do not have:** [open the form](https://github.com/bhaweshtibrewal/ai-agents/issues/new?template=request-an-agent.yml).

Every report gets an answer or a fix within 15 days. [How it works, in one page](https://github.com/bhaweshtibrewal/ai-agents/blob/main/CONTRIBUTING.md).

## About the maker

Built by **Bhawesh Tibrewal**, an AI entrepreneur helping the world adapt to AI. His ventures:

- **[Xtarvrse](https://xtarvrse.com)**: starts and runs AI companies, one for each problem people face with AI.
- **[Quayutec](https://quayutec.com)**: one room where AI agents, tools and people work together.
- **[Xtarwall](https://xtarwall.com)**: agentic security for everything you ship.

Want help getting more from this skill, or a version tuned to your team? Connect with Bhawesh on
[LinkedIn](https://www.linkedin.com/in/bhaweshtibrewal), [GitHub](https://github.com/bhaweshtibrewal) or
[bhaweshtibrewal.com](https://bhaweshtibrewal.com).

## Licence

Apache-2.0. See `LICENSE` and `NOTICE`. To cite this repo, use `CITATION.cff`.

Frontier Mode is the operating mode any AI agent can run in: it plans, delegates, saves context and keeps going. It is
part of [Bhawesh Tibrewal's AI Crew](https://github.com/bhaweshtibrewal/ai-agents), a crew of AI agents, each one the lead for its own job. See the whole AI crew on [the website](https://bhaweshtibrewal.com/ai-agents/).
