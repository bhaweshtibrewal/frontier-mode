#!/usr/bin/env python3
"""Antigravity (agy) lifecycle hook adapter for Frontier Mode.

Bridges Antigravity's camelCase JSON hook contract (SessionStart, PreInvocation,
PreToolUse and Stop) to all ten Frontier Mode hook scripts in hooks/ without
duplicating policy logic or altering Claude Code behavior.

Hook mapping:
  SessionStart   -> after_compact.py (when source == "compact")
  PreInvocation  -> drains queued heavy_job_gate notices, runs context_guard.py
                    (UserPromptSubmit on invocationNum 0, PostToolUse on > 0),
                    pairs wrap-up reminders with pre_compact.py guidance,
                    detects compaction token drops for after_compact.py, and on
                    invocationNum 0 runs last_asks.py, wrap_trigger.py,
                    away_guard.py and skill_router.py
  PreToolUse     -> run_command: away_guard.py, heavy_job_gate.py
                    invoke_subagent: agent_tag_guard.py, context_guard.py
                    (FM_FORK_MAX / FM_BLOCK_AT), heavy_job_gate.py
  Stop           -> last_asks.py (save asks), no_idle_stop.py

Environment:
  All FM_* switches from the underlying hooks apply unchanged.
  FM_HOOKS_DIR  optional override for the folder containing hooks/*.py.
  FM_SKILL_DIRS when unset, defaults to <cwd>/.agents/skills and
                ~/.gemini/config/skills so skill_router.py scans AGY skills.
  FM_STATE_DIR  private 0700 folder for per-session markers (same default as
                context_guard.py).

Standard library only. Fails open on every error.
"""
import json
import os
import re
import stat
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_HOOKS_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "hooks"))
TAIL_BYTES = 2 * 1024 * 1024
CLAUDE_USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
ALT_PROMPT_KEYS = (
    "inputTokens",
    "promptTokens",
    "promptTokenCount",
    "cacheCreationInputTokens",
    "cacheReadInputTokens",
    "cache_read_tokens",
    "prompt_tokens",
)
PEAK_DROP_MIN = 40000
PEAK_DROP_RATIO = 0.5


def _int_env(name, default):
    raw = re.sub(r"(?<=\d)[,_ ](?=\d{3})", "", os.environ.get(name, "").strip().lower())
    m = re.fullmatch(r"(\d+)(k?)", raw)
    return int(m.group(1)) * (1000 if m.group(2) else 1) if m else default


def _state_dir():
    explicit = os.environ.get("FM_STATE_DIR", "").strip()
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    xdg = os.environ.get("XDG_STATE_HOME", "").strip()
    base = xdg if os.path.isabs(xdg) else os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "frontier-mode")


STATE_DIR = _state_dir()
WRAP_AT = _int_env("FM_WRAP_AT", 140000)
REARM_AT = _int_env("FM_REARM_AT", int(WRAP_AT * 0.6))


def safe_state_dir(create=False):
    if create and not os.path.lexists(STATE_DIR):
        os.makedirs(os.path.dirname(STATE_DIR) or ".", exist_ok=True)
        try:
            os.mkdir(STATE_DIR, 0o700)
        except FileExistsError:
            pass
    try:
        st = os.lstat(STATE_DIR)
    except OSError:
        return False
    if not stat.S_ISDIR(st.st_mode):
        return False
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        return False
    return not (st.st_mode & (stat.S_IWGRP | stat.S_IWOTH))


def safe_session_name(session_id):
    return "".join(ch for ch in str(session_id or "") if ch.isalnum() or ch in "-_")[:80] or "default"


def state_file(prefix, session_id, ext=""):
    return os.path.join(STATE_DIR, "%s-%s%s" % (prefix, safe_session_name(session_id), ext))


def write_private(path, text):
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)


def read_private(path):
    if not safe_state_dir() or os.path.islink(path) or not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def hooks_dir():
    override = os.environ.get("FM_HOOKS_DIR", "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    sibling = os.path.join(HERE, "hooks")
    return sibling if os.path.isdir(sibling) else DEFAULT_HOOKS_DIR


def run_hook(script, payload, env=None):
    path = os.path.join(hooks_dir(), script)
    if not os.path.isfile(path):
        return None, "", ""
    proc_env = os.environ.copy()
    if env:
        proc_env.update(env)
    try:
        proc = subprocess.run(
            [sys.executable, "-I", path],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=8,
            env=proc_env,
        )
        return proc.returncode, (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except Exception:
        return None, "", ""


def extract_additional_context(stdout):
    if not stdout:
        return ""
    try:
        obj = json.loads(stdout)
    except ValueError:
        return ""
    if not isinstance(obj, dict):
        return ""
    inner = obj.get("hookSpecificOutput")
    if isinstance(inner, dict) and isinstance(inner.get("additionalContext"), str):
        return inner["additionalContext"].strip()
    if isinstance(obj.get("systemMessage"), str):
        return obj["systemMessage"].strip()
    return ""


def extract_block_reason(stdout):
    if not stdout:
        return ""
    try:
        obj = json.loads(stdout)
    except ValueError:
        return ""
    if isinstance(obj, dict) and obj.get("decision") == "block" and isinstance(obj.get("reason"), str):
        return obj["reason"].strip()
    return ""


def sys_step(text):
    return {"systemMessage": {"systemMessage": text}}


def agy_skill_dirs(cwd):
    dirs = []
    if cwd:
        dirs.append(os.path.join(cwd, ".agents", "skills"))
    dirs.append(os.path.join(os.path.expanduser("~"), ".gemini", "config", "skills"))
    return os.pathsep.join(dirs)


def read_tail_records(path):
    if not (isinstance(path, str) and os.path.isfile(path)):
        return []
    try:
        size = os.path.getsize(path)
        start = max(0, size - TAIL_BYTES)
        with open(path, "rb") as fh:
            fh.seek(start)
            lines = fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []
    if start > 0 and lines:
        lines = lines[1:]
    records = []
    for raw in lines:
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict):
            records.append(obj)
    return records


def record_assistant_text(obj):
    if obj.get("isSidechain"):
        return ""
    if obj.get("type") == "assistant":
        parts = (obj.get("message") or {}).get("content") or []
        if isinstance(parts, str) and parts.strip():
            return parts
        if isinstance(parts, list):
            joined = "\n".join(
                b["text"] for b in parts
                if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
            )
            if joined.strip():
                return joined
    if obj.get("type") == "PLANNER_RESPONSE" and isinstance(obj.get("content"), str) and obj["content"].strip():
        return obj["content"]
    planner = obj.get("plannerResponse")
    if isinstance(planner, dict):
        for key in ("response", "text", "content"):
            val = planner.get(key)
            if isinstance(val, str) and val.strip():
                return val
    role = str(obj.get("role") or obj.get("sender") or "").lower()
    if role in ("assistant", "model"):
        for key in ("content", "text", "response"):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val
            if isinstance(val, list):
                joined = "\n".join(
                    b["text"] for b in val
                    if isinstance(b, dict) and isinstance(b.get("text"), str)
                )
                if joined.strip():
                    return joined
    return ""


def last_assistant_from_transcript(path):
    # transcript.jsonl cuts long replies, transcript_full.jsonl beside it holds the same lines whole.
    if isinstance(path, str) and os.path.basename(path) == "transcript.jsonl":
        full = os.path.join(os.path.dirname(path), "transcript_full.jsonl")
        path = full if os.path.isfile(full) else path
    for obj in reversed(read_tail_records(path)):
        text = record_assistant_text(obj)
        if text:
            return text
    return ""


def usage_tokens(usage):
    if not isinstance(usage, dict):
        return 0
    total = sum(int(usage[k]) for k in CLAUDE_USAGE_KEYS if isinstance(usage.get(k), (int, float)))
    if total:
        return total
    total = sum(int(usage[k]) for k in ALT_PROMPT_KEYS if isinstance(usage.get(k), (int, float)))
    if total:
        return total
    for fallback in ("totalTokens", "total_tokens", "totalTokenCount"):
        val = usage.get(fallback)
        if isinstance(val, (int, float)) and val > 0:
            return int(val)
    return 0


def inspect_transcript_tokens(records):
    """Return (tokens, is_claude_native) for the latest main-thread usage record."""
    for obj in reversed(records):
        if obj.get("isSidechain"):
            continue
        if obj.get("type") == "PLANNER_RESPONSE":  # Antigravity writes the counts on the record itself
            own = sum(int(obj[k]) for k in ("input_tokens", "cache_read_tokens") if isinstance(obj.get(k), (int, float)))
            if own:
                return own, False
        msg = obj.get("message")
        if obj.get("type") == "assistant" and isinstance(msg, dict) and isinstance(msg.get("usage"), dict):
            native = sum(int(msg["usage"][k]) for k in CLAUDE_USAGE_KEYS if isinstance(msg["usage"].get(k), (int, float)))
            if native:
                return native, True
            alt = usage_tokens(msg["usage"])
            if alt:
                return alt, False
        for key in ("usage", "usageMetadata", "tokenUsage"):
            if isinstance(obj.get(key), dict):
                alt = usage_tokens(obj[key])
                if alt:
                    return alt, False
        planner = obj.get("plannerResponse")
        if isinstance(planner, dict):
            for key in ("usage", "usageMetadata", "tokenUsage"):
                if isinstance(planner.get(key), dict):
                    alt = usage_tokens(planner[key])
                    if alt:
                        return alt, False
    return None, False


def bridge_transcript(path, session_id, records=None):
    """Return (transcript_path_for_context_guard, tokens)."""
    if not (isinstance(path, str) and os.path.isfile(path)):
        return "", None
    recs = read_tail_records(path) if records is None else records
    tokens, is_native = inspect_transcript_tokens(recs)
    if tokens is None or is_native:
        return path, tokens
    if not safe_state_dir(create=True):
        return "", tokens
    tx_path = state_file("agy-tx", session_id, ".jsonl")
    synthetic = {"type": "assistant", "message": {"usage": {"input_tokens": int(tokens)}}}
    write_private(tx_path, json.dumps(synthetic) + "\n")
    return tx_path, tokens


def queue_notice(session_id, text):
    if not text or not safe_state_dir(create=True):
        return
    path = state_file("pending", session_id, ".jsonl")
    existing = read_private(path)
    lines = [line for line in existing.splitlines() if line.strip()]
    encoded = json.dumps(text)
    if encoded not in lines:
        lines.append(encoded)
        write_private(path, "\n".join(lines) + "\n")


def drain_notices(session_id):
    path = state_file("pending", session_id, ".jsonl")
    raw = read_private(path)
    if not raw:
        return []
    try:
        os.remove(path)
    except OSError:
        pass
    out = []
    for line in raw.splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
    return out


def check_compaction_drop(session_id, tokens):
    """Return True once when token count drops sharply after a high-water mark."""
    if tokens is None or not safe_state_dir(create=True):
        return False
    peak_path = state_file("peak", session_id)
    prev_raw = read_private(peak_path).strip()
    prev = int(prev_raw) if prev_raw.isdigit() else 0
    compacted = False
    if prev >= WRAP_AT and tokens < REARM_AT:
        compacted = True
    elif prev >= PEAK_DROP_MIN and tokens <= int(prev * PEAK_DROP_RATIO):
        compacted = True
    new_peak = tokens if compacted else max(prev, tokens)
    write_private(peak_path, str(new_peak))
    return compacted


def on_session_start(data):
    source = data.get("source")
    if source != "compact":
        return {}
    _, out, _ = run_hook("after_compact.py", {"source": "compact"})
    if out:
        return {"injectSteps": [sys_step(out)]}
    return {}


def on_pre_invocation(data):
    session_id = data.get("conversationId") or "default"
    cwd = data.get("cwd") or (data.get("workspacePaths") or [""])[0] or os.getcwd()
    inv_num = data.get("invocationNum", 0)
    if data.get("rootConversationId") not in (None, "", session_id):
        inv_num = inv_num or 1  # a subagent's first prompt is not the user speaking
    steps = []

    for note in drain_notices(session_id):
        steps.append(sys_step(note))

    prompt = data.get("lastUserInput") or ""
    if not isinstance(prompt, str):
        prompt = ""

    # Prompt-level hooks run only at turn start (invocationNum == 0).
    if inv_num == 0 and prompt.strip():
        prompt_payload = {
            "hook_event_name": "UserPromptSubmit",
            "session_id": session_id,
            "transcript_path": data.get("transcriptPath") or "",
            "prompt": prompt,
            "cwd": cwd,
        }
        _, out, _ = run_hook("last_asks.py", prompt_payload)
        reason = extract_block_reason(out)
        if reason:
            steps.append({"errorMessage": {"userMessage": reason}})
            return {"injectSteps": steps, "terminationBehavior": "terminate"}

    tx_src = data.get("transcriptPath") or ""
    tx_path, tokens = bridge_transcript(tx_src, session_id)
    if tx_path:
        if check_compaction_drop(session_id, tokens):
            _, compact_out, _ = run_hook("after_compact.py", {"source": "compact"})
            if compact_out:
                steps.append(sys_step(compact_out))
        ctx_event = "UserPromptSubmit" if inv_num == 0 else "PostToolUse"
        ctx_payload = {
            "hook_event_name": ctx_event,
            "session_id": session_id,
            "transcript_path": tx_path,
            "prompt": prompt,
            "cwd": cwd,
        }
        _, out, _ = run_hook("context_guard.py", ctx_payload)
        ctx = extract_additional_context(out)
        if ctx:
            steps.append(sys_step(ctx))
            # AGY has no PreCompact event, so attach pre_compact guidance at wrap-up.
            _, pre_out, _ = run_hook("pre_compact.py", {"hook_event_name": "PreCompact"})
            if pre_out:
                steps.append(sys_step(pre_out))

    if inv_num == 0 and prompt.strip():
        prompt_payload = {
            "hook_event_name": "UserPromptSubmit",
            "session_id": session_id,
            "transcript_path": data.get("transcriptPath") or "",
            "prompt": prompt,
            "cwd": cwd,
        }
        router_env = None
        if not os.environ.get("FM_SKILL_DIRS", "").strip():
            router_env = {"FM_SKILL_DIRS": agy_skill_dirs(cwd)}
        for script, extra_env in (
            ("wrap_trigger.py", None),
            ("away_guard.py", None),
            ("skill_router.py", router_env),
        ):
            _, out, _ = run_hook(script, prompt_payload, env=extra_env)
            ctx = extract_additional_context(out)
            if not ctx and out and not out.startswith("{"):
                ctx = out
            if ctx:
                steps.append(sys_step(ctx))

    return {"injectSteps": steps} if steps else {}


def subagent_entries(args):
    """Extract (description, subagent_type) pairs for every subagent in invoke_subagent."""
    if not isinstance(args, dict):
        return []
    subs = args.get("Subagents")
    entries = []
    if isinstance(subs, list):
        for item in subs:
            if not isinstance(item, dict):
                continue
            desc = item.get("Role") or item.get("role") or item.get("description") or item.get("Prompt") or ""
            stype = item.get("TypeName") or item.get("subagent_type") or item.get("type") or ""
            entries.append((str(desc), str(stype)))
    if not entries:
        desc = args.get("Role") or args.get("role") or args.get("description") or ""
        stype = args.get("TypeName") or args.get("subagent_type") or args.get("type") or ""
        if desc or stype:
            entries.append((str(desc), str(stype)))
    return entries


def on_pre_tool_use(data):
    call = data.get("toolCall") if isinstance(data.get("toolCall"), dict) else {}
    tool_name = call.get("name") or ""
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    session_id = data.get("conversationId") or "default"
    cwd = data.get("cwd") or (data.get("workspacePaths") or [""])[0] or os.getcwd()

    if tool_name == "run_command":
        cmd = args.get("CommandLine") or args.get("command") or ""
        payload = {
            "hook_event_name": "PreToolUse",
            "session_id": session_id,
            "tool_name": "Bash",
            "tool_input": {"command": cmd},
            "cwd": cwd,
        }
        # Away is set on the user's conversation and holds for its subagents too.
        root = data.get("rootConversationId") or session_id
        code, _, err = run_hook("away_guard.py", dict(payload, session_id=root))
        if code not in (0, 2) and os.environ.get("FM_AWAY_GUARD", "1") != "0" and os.path.lexists(state_file("away", root)):
            return {"decision": "deny", "reason": "Frontier Mode away guard could not check this command. Add it to the waiting list."}
        if code == 2:
            return {"decision": "deny", "reason": err or "Refused by Frontier Mode away guard."}
        _, out, _ = run_hook("heavy_job_gate.py", payload)
        note = extract_additional_context(out)
        if note:
            queue_notice(session_id, note)
            return {"decision": "allow", "reason": note}
        return {"decision": "allow"}

    if tool_name == "invoke_subagent":
        entries = subagent_entries(args) or [("", "")]
        tx_path, _ = bridge_transcript(data.get("transcriptPath") or "", session_id)
        for desc, stype in entries:
            payload = {
                "hook_event_name": "PreToolUse",
                "session_id": session_id,
                "transcript_path": tx_path,
                "tool_name": "Agent",
                "tool_input": {"description": desc, "subagent_type": stype},
                "cwd": cwd,
            }
            code, _, err = run_hook("agent_tag_guard.py", payload)
            if code == 2:
                return {"decision": "deny", "reason": err or "Refused by Frontier Mode tag guard."}
            if tx_path:
                code, _, err = run_hook("context_guard.py", payload)
                if code == 2:
                    return {"decision": "deny", "reason": err or "Refused by Frontier Mode context guard."}
        _, out, _ = run_hook("heavy_job_gate.py", {
            "hook_event_name": "PreToolUse",
            "session_id": session_id,
            "tool_name": "Agent",
            "tool_input": {"description": entries[0][0]},
            "cwd": cwd,
        })
        note = extract_additional_context(out)
        if note:
            queue_notice(session_id, note)
            return {"decision": "allow", "reason": note}
        return {"decision": "allow"}

    return {"decision": "allow"}


def on_stop(data):
    if data.get("continuationActive"):
        return {}
    reason_enum = data.get("terminationReason") or "NO_TOOL_CALL"
    if reason_enum != "NO_TOOL_CALL":
        return {}
    text = last_assistant_from_transcript(data.get("transcriptPath") or "")
    if not text:
        return {}
    payload = {
        "hook_event_name": "Stop",
        "session_id": data.get("conversationId") or "default",
        "transcript_path": data.get("transcriptPath") or "",
        "last_assistant_message": text,
        "stop_hook_active": bool(data.get("continuationActive")),
    }
    run_hook("last_asks.py", payload)
    _, out, _ = run_hook("no_idle_stop.py", payload)
    reason = extract_block_reason(out)
    if reason:
        return {"decision": "continue", "reason": reason}
    return {}


def main():
    raw = sys.stdin.read() or "{}"
    data = json.loads(raw)
    if not isinstance(data, dict):
        return 0
    event = data.get("hookEventName") or ""
    if event == "SessionStart":
        result = on_session_start(data)
    elif event == "PreInvocation":
        result = on_pre_invocation(data)
    elif event == "PreToolUse":
        result = on_pre_tool_use(data)
    elif event == "Stop":
        result = on_stop(data)
    else:
        result = {}
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
    except Exception:
        exit_code = 0
    sys.exit(exit_code)
