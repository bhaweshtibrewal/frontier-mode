#!/usr/bin/env python3
"""Tests for the Antigravity (agy) lifecycle hook adapter and installer."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ADAPTER = os.path.abspath(os.path.join(HERE, "..", "adapters", "antigravity", "agy_hook_adapter.py"))
INSTALLER = os.path.abspath(os.path.join(HERE, "..", "adapters", "antigravity", "install.py"))


def run_adapter(payload, env=None):
    proc_env = os.environ.copy()
    if env:
        proc_env.update(env)
    proc = subprocess.run(
        [sys.executable, "-I", ADAPTER],
        input=payload if isinstance(payload, str) else json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=10,
        env=proc_env,
    )
    out = (proc.stdout or "").strip()
    return proc.returncode, (json.loads(out) if out else {})


def write_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")


def private_state(tmp):
    path = os.path.join(tmp, "state")
    os.mkdir(path, 0o700)
    return path


def test_pre_invocation_skips_followup_prompt_hooks():
    with tempfile.TemporaryDirectory() as tmp:
        env = {"FM_STATE_DIR": private_state(tmp)}
        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 2,
            "conversationId": "conv-1",
            "lastUserInput": "wrap up everything",
        }, env=env)
        assert code == 0 and data == {}, (code, data)


def test_pre_invocation_wrap_trigger():
    with tempfile.TemporaryDirectory() as tmp:
        env = {"FM_STATE_DIR": private_state(tmp)}
        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 0,
            "conversationId": "conv-wrap",
            "lastUserInput": "wrap up everything",
            "cwd": tmp,
        }, env=env)
        assert code == 0
        steps = data.get("injectSteps") or []
        assert len(steps) == 1
        msg = steps[0]["systemMessage"]["systemMessage"]
        assert "Wrap-up requested" in msg, msg


def test_context_guard_and_pre_compact_with_camelcase_usage():
    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "transcript.jsonl")
        write_jsonl(transcript, [{"role": "assistant", "content": "working", "usageMetadata": {"promptTokenCount": 150000}}])
        env = {"FM_STATE_DIR": private_state(tmp), "FM_WRAP_AT": "140000"}

        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 1,
            "conversationId": "conv-ctx",
            "transcriptPath": transcript,
            "cwd": tmp,
        }, env=env)
        assert code == 0
        blob = json.dumps(data)
        assert "context guard" in blob, blob
        assert "Compaction summary guide" in blob, blob

        # Fires once per climb, not on the next invocation.
        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 2,
            "conversationId": "conv-ctx",
            "transcriptPath": transcript,
            "cwd": tmp,
        }, env=env)
        assert code == 0 and data == {}, (code, data)


def test_after_compact_on_token_drop_once():
    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "transcript.jsonl")
        env = {"FM_STATE_DIR": private_state(tmp), "FM_WRAP_AT": "140000"}

        write_jsonl(transcript, [{"role": "assistant", "content": "hi", "usage": {"inputTokens": 150000}}])
        run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 0,
            "conversationId": "conv-drop",
            "transcriptPath": transcript,
            "cwd": tmp,
        }, env=env)

        write_jsonl(transcript, [{"role": "assistant", "content": "summary", "usage": {"inputTokens": 30000}}])
        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 0,
            "conversationId": "conv-drop",
            "transcriptPath": transcript,
            "cwd": tmp,
        }, env=env)
        assert code == 0
        assert "compaction just happened" in json.dumps(data), data

        # Next turn at steady low context stays silent.
        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 0,
            "conversationId": "conv-drop",
            "transcriptPath": transcript,
            "cwd": tmp,
        }, env=env)
        assert code == 0 and data == {}, (code, data)


def test_session_start_compact_only():
    with tempfile.TemporaryDirectory() as tmp:
        env = {"FM_STATE_DIR": private_state(tmp)}
        code, data = run_adapter({"hookEventName": "SessionStart", "source": "startup"}, env=env)
        assert code == 0 and data == {}, (code, data)

        code, data = run_adapter({"hookEventName": "SessionStart", "source": "compact"}, env=env)
        assert code == 0
        assert "compaction just happened" in json.dumps(data), data


def test_away_guard_end_to_end():
    with tempfile.TemporaryDirectory() as tmp:
        env = {"FM_STATE_DIR": private_state(tmp)}
        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 0,
            "conversationId": "conv-away",
            "lastUserInput": "away",
            "cwd": tmp,
        }, env=env)
        assert code == 0
        assert "Away mode is on" in json.dumps(data)

        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-away",
            "cwd": tmp,
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git push origin main"}},
        }, env=env)
        assert code == 0 and data.get("decision") == "deny", (code, data)

        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-away",
            "cwd": tmp,
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}},
        }, env=env)
        assert code == 0 and data.get("decision") == "allow", (code, data)


def test_invoke_subagent_checks_every_entry_for_tag():
    with tempfile.TemporaryDirectory() as tmp:
        env_on = {"FM_STATE_DIR": private_state(tmp), "FM_TAG_GUARD": "1"}
        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-tag",
            "cwd": tmp,
            "toolCall": {
                "name": "invoke_subagent",
                "args": {"Subagents": [{"Role": "[task:ok-1] First"}, {"Role": "Missing tag second"}]},
            },
        }, env=env_on)
        assert code == 0 and data.get("decision") == "deny", (code, data)

        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-tag",
            "cwd": tmp,
            "toolCall": {
                "name": "invoke_subagent",
                "args": {"Subagents": [{"Role": "[task:ok-1] First"}, {"Role": "[task:ok-2] Second"}]},
            },
        }, env=env_on)
        assert code == 0 and data.get("decision") == "allow", (code, data)


def test_invoke_subagent_context_guard_fork_and_block_at():
    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "transcript.jsonl")
        write_jsonl(transcript, [{"type": "assistant", "message": {"usage": {"input_tokens": 120000}}}])
        env = {
            "FM_STATE_DIR": private_state(tmp),
            "FM_WRAP_AT": "140000",
            "FM_FORK_MAX": "98000",
            "FM_BLOCK_AT": "100000",
        }
        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-fork",
            "transcriptPath": transcript,
            "cwd": tmp,
            "toolCall": {"name": "invoke_subagent", "args": {"Subagents": [{"Role": "Helper", "TypeName": "fork"}]}},
        }, env=env)
        assert code == 0 and data.get("decision") == "deny", (code, data)
        assert "fork" in data.get("reason", "").lower(), data

        # Non-fork denied above FM_BLOCK_AT without fresh handoff.md.
        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-fork",
            "transcriptPath": transcript,
            "cwd": tmp,
            "toolCall": {"name": "invoke_subagent", "args": {"Subagents": [{"Role": "Helper", "TypeName": "research"}]}},
        }, env=env)
        assert code == 0 and data.get("decision") == "deny", (code, data)
        assert "resume point" in data.get("reason", "").lower(), data

        # Writing handoff.md unblocks the non-fork launch.
        with open(os.path.join(tmp, "handoff.md"), "w", encoding="utf-8") as fh:
            fh.write("# Handoff\n")
        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-fork",
            "transcriptPath": transcript,
            "cwd": tmp,
            "toolCall": {"name": "invoke_subagent", "args": {"Subagents": [{"Role": "Helper", "TypeName": "research"}]}},
        }, env=env)
        assert code == 0 and data.get("decision") == "allow", (code, data)


def test_heavy_job_gate_queues_warning_and_drains_once():
    with tempfile.TemporaryDirectory() as tmp:
        env = {"FM_STATE_DIR": private_state(tmp), "FM_MEM_RESERVE_GB": "99999"}
        code, data = run_adapter({
            "hookEventName": "PreToolUse",
            "conversationId": "conv-heavy",
            "cwd": tmp,
            "toolCall": {"name": "run_command", "args": {"CommandLine": "cargo test --workspace"}},
        }, env=env)
        assert code == 0 and data.get("decision") == "allow", (code, data)
        assert "heavy job gate" in data.get("reason", ""), data

        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 1,
            "conversationId": "conv-heavy",
            "cwd": tmp,
        }, env=env)
        assert code == 0
        assert "heavy job gate" in json.dumps(data), data

        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 2,
            "conversationId": "conv-heavy",
            "cwd": tmp,
        }, env=env)
        assert code == 0 and data == {}, (code, data)


def test_stop_supports_planner_response_and_continuation_active():
    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "transcript.jsonl")
        write_jsonl(transcript, [{"plannerResponse": {"response": "Plan ready.\n\nNext (me): run tests\nNext (you): nothing"}}])
        env = {"FM_STATE_DIR": private_state(tmp)}

        code, data = run_adapter({
            "hookEventName": "Stop",
            "conversationId": "conv-stop",
            "transcriptPath": transcript,
            "terminationReason": "NO_TOOL_CALL",
            "continuationActive": False,
        }, env=env)
        assert code == 0 and data.get("decision") == "continue", (code, data)

        code, data = run_adapter({
            "hookEventName": "Stop",
            "conversationId": "conv-stop",
            "transcriptPath": transcript,
            "terminationReason": "NO_TOOL_CALL",
            "continuationActive": True,
        }, env=env)
        assert code == 0 and data == {}, (code, data)


def test_again_reprints_saved_asks_as_user_markdown_and_terminates():
    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "transcript.jsonl")
        write_jsonl(transcript, [{"type": "assistant", "message": {"content": [{"type": "text", "text": "Next (me): nothing\nNext (you): Approve release?"}]}}])
        env = {"FM_STATE_DIR": private_state(tmp)}

        run_adapter({
            "hookEventName": "Stop",
            "conversationId": "conv-again",
            "transcriptPath": transcript,
            "terminationReason": "NO_TOOL_CALL",
            "continuationActive": False,
        }, env=env)

        code, data = run_adapter({
            "hookEventName": "PreInvocation",
            "invocationNum": 0,
            "conversationId": "conv-again",
            "lastUserInput": "again",
            "cwd": tmp,
        }, env=env)
        assert code == 0
        assert data.get("terminationBehavior") == "terminate", data
        md = data["injectSteps"][0]["errorMessage"]["userMessage"]
        assert "Approve release?" in md, md


def test_installer_dry_run_then_write_runs_standalone():
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.run([sys.executable, INSTALLER, "--workspace", tmp], capture_output=True, text=True, timeout=10)
        assert proc.returncode == 0
        dest = os.path.join(tmp, ".agents", "plugins", "frontier-mode")
        assert not os.path.exists(dest)

        proc = subprocess.run([sys.executable, INSTALLER, "--workspace", tmp, "--write"], capture_output=True, text=True, timeout=10)
        assert proc.returncode == 0
        installed_adapter = os.path.join(dest, "agy_hook_adapter.py")
        assert os.path.isfile(installed_adapter)
        assert os.path.isfile(os.path.join(dest, "hooks", "wrap_trigger.py"))
        assert os.path.isfile(os.path.join(dest, "skills", "frontier-mode", "SKILL.md"))
        assert os.path.isfile(os.path.join(dest, "rules", "AGENTS.md"))

        env = os.environ.copy()
        env["FM_STATE_DIR"] = private_state(tmp)
        run = subprocess.run(
            [sys.executable, "-I", installed_adapter],
            input=json.dumps({
                "hookEventName": "PreInvocation",
                "invocationNum": 0,
                "conversationId": "conv-inst",
                "lastUserInput": "wrap up everything",
                "cwd": tmp,
            }),
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        assert run.returncode == 0 and "Wrap-up requested" in run.stdout, (run.returncode, run.stdout)


def test_real_transcript_shape():
    """Records as agy 1.5 writes them: counts and content on the PLANNER_RESPONSE record itself."""
    with tempfile.TemporaryDirectory() as tmp:
        transcript = os.path.join(tmp, "transcript.jsonl")
        rec = {"step_index": 3, "source": "MODEL", "type": "PLANNER_RESPONSE", "status": "DONE",
               "input_tokens": 2500, "cache_read_tokens": 150000, "output_tokens": 9}
        write_jsonl(transcript, [dict(rec, content="Plan re", truncated_fields=["content"])])
        write_jsonl(os.path.join(tmp, "transcript_full.jsonl"), [dict(rec, content="Plan ready.\n\nNext (me): run tests")])
        env = {"FM_STATE_DIR": private_state(tmp), "FM_WRAP_AT": "140000"}
        base = {"conversationId": "conv-real", "transcriptPath": transcript, "cwd": tmp}
        code, data = run_adapter(dict(base, hookEventName="PreInvocation", invocationNum=1), env=env)
        assert code == 0 and "context guard" in json.dumps(data), data
        code, data = run_adapter(dict(base, hookEventName="Stop", terminationReason="NO_TOOL_CALL"), env=env)
        assert code == 0 and data.get("decision") == "continue", data


def test_away_holds_for_subagents_and_when_the_guard_cannot_run():
    with tempfile.TemporaryDirectory() as tmp:
        env = {"FM_STATE_DIR": private_state(tmp)}
        run_adapter({"hookEventName": "PreInvocation", "invocationNum": 0, "conversationId": "P", "rootConversationId": "P",
                     "lastUserInput": "away", "cwd": tmp}, env=env)
        run_adapter({"hookEventName": "PreInvocation", "invocationNum": 0, "conversationId": "C", "rootConversationId": "P",
                     "lastUserInput": "build the page", "cwd": tmp}, env=env)
        push = {"hookEventName": "PreToolUse", "conversationId": "C", "rootConversationId": "P", "cwd": tmp,
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git push origin main"}}}
        assert run_adapter(push, env=env)[1].get("decision") == "deny"
        assert run_adapter(push, env=dict(env, FM_HOOKS_DIR=tmp))[1].get("decision") == "deny"


def test_installer_refuses_links():
    with tempfile.TemporaryDirectory() as tmp:
        mine = os.path.join(tmp, "mine", "hooks")
        os.makedirs(mine)
        open(os.path.join(mine, "own.py"), "w").close()
        os.makedirs(os.path.join(tmp, "ws", ".agents", "plugins"))
        os.symlink(os.path.dirname(mine), os.path.join(tmp, "ws", ".agents", "plugins", "frontier-mode"))
        proc = subprocess.run([sys.executable, INSTALLER, "--workspace", os.path.join(tmp, "ws"), "--write"], capture_output=True, text=True, timeout=10)
        assert proc.returncode == 1 and os.path.isfile(os.path.join(mine, "own.py")), proc


def test_fails_open_on_bad_input():
    code, data = run_adapter("{not valid json")
    assert code == 0 and data == {}, (code, data)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("PASS", fn.__name__)
    print("%d passed, 0 failed" % len(tests))
