# Frontier Mode for Antigravity (`agy`)

This folder adapts Frontier Mode's skill, portable rules and all ten Python
hooks to Antigravity's native plugin and hook specification without changing
any Claude Code file or behavior.

## What is included

- `plugin.json`: native Antigravity plugin manifest.
- `hooks.json`: lifecycle hook wiring for `SessionStart`, `PreInvocation`,
  `PreToolUse` (`run_command` and `invoke_subagent`) and `Stop`.
- `agy_hook_adapter.py`: standard-library, fail-open adapter that translates
  Antigravity's camelCase JSON payloads to the existing scripts in `hooks/`
  with zero duplicated policy logic.
- `install.py`: dry-run-by-default installer for workspace or global installs.

## Full 10-hook parity matrix

| Hook script | Claude Code event | Antigravity wiring | Notes |
|---|---|---|---|
| `context_guard.py` | `UserPromptSubmit`, `PostToolUse`, `PreToolUse` (`Agent\|Task`) | `PreInvocation` (`0` and `> 0`), `PreToolUse` (`invoke_subagent`) | Reads the token counts Antigravity writes on each `PLANNER_RESPONSE` record, and Claude `usage` records, via a private normalized bridge file. Enforces `FM_WRAP_AT`, `FM_REARM_AT`, `FM_FORK_MAX` and `FM_BLOCK_AT`. |
| `wrap_trigger.py` | `UserPromptSubmit` | `PreInvocation` (`invocationNum == 0`) | 1:1 parity. |
| `last_asks.py` | `UserPromptSubmit`, `Stop` | `PreInvocation` (`invocationNum == 0`), `Stop` | Shows saved asks as an `errorMessage` with `terminationBehavior: "terminate"`, so the model is not called. In `-p` mode that turn ends with a non-zero exit code. |
| `away_guard.py` | `UserPromptSubmit`, `PreToolUse` (`Bash`) | `PreInvocation` (`invocationNum == 0`), `PreToolUse` (`run_command`) | Refuses push, merge, deploy, publish, apply and migrate commands while away, in subagents too. It does not see text sent to a running command with `manage_task`. |
| `skill_router.py` | `UserPromptSubmit` | `PreInvocation` (`invocationNum == 0`) | Defaults `FM_SKILL_DIRS` to `<cwd>/.agents/skills` and `~/.gemini/config/skills`. |
| `no_idle_stop.py` | `Stop` | `Stop` (`NO_TOOL_CALL`, not `continuationActive`) | Reads Claude `assistant`, generic `role: "assistant"` and AGY `plannerResponse` transcript entries. |
| `agent_tag_guard.py` | `PreToolUse` (`Agent\|Task`) | `PreToolUse` (`invoke_subagent`) | Off by default (`FM_TAG_GUARD=1`). Checks every entry in `Subagents`. |
| `heavy_job_gate.py` | `PreToolUse` (`Bash`, `Agent\|Task`) | `PreToolUse` (`run_command`, `invoke_subagent`) | Returns warning in `reason` on `allow` and queues it into `FM_STATE_DIR` so the next `PreInvocation` injects a `systemMessage` without overwriting tool output. |
| `pre_compact.py` | `PreCompact` | `PreInvocation` (on wrap-up crossing) | Antigravity does not expose a `PreCompact` event yet; the adapter injects the compaction guide alongside `context_guard.py`'s wrap-up reminder before compaction hits. |
| `after_compact.py` | `SessionStart` (`compact`) | `PreInvocation` (token-drop detection) | Fires once when context drops below `FM_REARM_AT` after crossing `FM_WRAP_AT` (or drops by 50 percent from a peak of at least 40k tokens). |

## Install

Preview what will be copied into the current workspace (`.agents/plugins/frontier-mode/`):

```bash
python3 adapters/antigravity/install.py --workspace .
```

Install into the workspace:

```bash
python3 adapters/antigravity/install.py --workspace . --write
```

Or install globally (`~/.gemini/config/plugins/frontier-mode/`):

```bash
python3 adapters/antigravity/install.py --global --write
```

The adapter automatically uses `hooks/` beside it when installed as a plugin
and falls back to `../../hooks` when run from this repo.

## Environment switches

Every `FM_*` variable documented in the root `README.md` applies unchanged
(`FM_TAG_GUARD`, `FM_AWAY_GUARD`, `FM_NO_IDLE`, `FM_CONTEXT_GUARD`,
`FM_CONTEXT_BLOCK`, `FM_WRAP_AT`, `FM_REARM_AT`, `FM_FORK_MAX`, `FM_BLOCK_AT`,
`FM_MARKER_TTL_MIN`, `FM_WRAP_TRIGGER`, `FM_LAST_ASKS`, `FM_HEAVY_GATE`,
`FM_PRE_COMPACT`, `FM_AFTER_COMPACT`, `FM_SKILL_ROUTER`, `FM_SKILL_DIRS`,
`FM_STATE_DIR` and `FM_HOOKS_DIR`).

## Status and live testing note

The adapter is covered by `tests/test_agy_adapter.py` against synthetic
payloads matching the Antigravity hooks specification. It has not been run
inside a live Antigravity session yet. Try it in your own build (CLI, IDE or
app) before you rely on it.

To remove it, delete the `frontier-mode` folder the installer names.
