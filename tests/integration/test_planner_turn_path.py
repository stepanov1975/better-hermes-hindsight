"""Real Hermes staging -> companion -> prefetch -> model with fake network boundaries."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.integration.helpers import clean_subprocess_env, materialize_standard_plugin

ROOT = Path(__file__).resolve().parents[2]

_SCRIPT = r"""
import asyncio
import importlib
import json
import socket
import sys
from functools import wraps
from pathlib import Path
from threading import Event
from types import SimpleNamespace

# Deny all non-loopback sockets, including accidental auxiliary/background traffic.
def audit(event, args):
    if event in {"socket.connect", "socket.getaddrinfo"}:
        address = args[1] if event == "socket.connect" else args[0]
        host = address[0] if isinstance(address, tuple) else address
        if isinstance(host, str) and host not in {"127.0.0.1", "localhost", "::1"}:
            raise AssertionError("non-loopback network forbidden")
sys.addaudithook(audit)

from tests.fakes.hindsight_server import FakeHindsightServer

home = Path(sys.argv[1])
scenario = sys.argv[2]
mode = sys.argv[3]
kind = sys.argv[4]
first_turn = sys.argv[5] == "True"
long_turn = scenario == "long_notification"
internal = scenario in {"internal", "timestamp"} or (long_turn and bool(kind))
query = "[System: Delegation Closeout] Synthetic worker completed the backup review."
if long_turn:
    query = (query + " " + "Synthetic test result. " * 600)[:12000]
    assert len(query) == 12000
started, release = Event(), Event()
decisions, rewrites, models = [], [], []

def response(text):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=None),
                                 finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
        model="fixture-model",
    )

def fake_decide(capsule, *, timeout):
    decisions.append(json.loads(capsule))
    return "recall"

def fake_auxiliary(**kwargs):
    assert kwargs["task"] == "better_hindsight_recall_planner"
    assert 0 < kwargs["timeout"] <= 1.0
    rewrites.append(kwargs)
    started.set()
    assert release.wait(10), "test did not release blocked auxiliary transport"
    return response('{"query":"synthetic shadow candidate"}')

async def run():
    server = FakeHindsightServer(bank_id="fixture-bank", disposable_bank_id="fixture-disposable",
        error_sentinel="synthetic-error-must-not-leak", expected_api_key=None)
    await server.start()
    agent = runtime = None
    try:
        config = {
            "api_url": server.base_url, "bank_id": "fixture-bank", "single_principal": True,
            "retain": {"enabled": long_turn, "segment_max_bytes": 16384, "timeout_seconds": 5.0},
            "recall": {"timeout_seconds": 1.0},
            "planner": {"mode": mode, "rewrite": "shadow", "timeout_seconds": 1.0},
            "evaluation": {"enabled": not long_turn},
        }
        config_dir = home / "better_hindsight"
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "config.json").write_text(json.dumps(config))
        (home / "config.yaml").write_text('''memory:
  provider: better_hindsight
  memory_enabled: false
  user_profile_enabled: false
plugins:
  enabled: [better_hindsight]
agent:
  environment_probe: false
  parallel_tool_call_guidance: false
  task_completion_guidance: false
  tool_use_enforcement: false
sessions:
  write_json_snapshots: false
''')
        from run_agent import AIAgent
        from hermes_cli.plugins import get_plugin_manager
        from agent import auxiliary_client
        manager = get_plugin_manager()
        manager.discover_and_load()
        hook = manager._hooks["pre_llm_call"][0]
        planner = sys.modules[type(hook.__self__).__module__]
        planner.decide_memory = fake_decide
        auxiliary_client.call_llm = fake_auxiliary
        agent = AIAgent(model="fixture-model", provider="openai", api_mode="chat_completions",
            api_key="test", base_url="http://127.0.0.1:1/v1",
            max_iterations=1, enabled_toolsets=[], quiet_mode=True, verbose_logging=False,
            save_trajectories=False, skip_context_files=True, skip_memory=False,
            session_id="fixture-turn-session", platform="cli")
        assert [p.name for p in agent._memory_manager.providers] == ["better_hindsight"]
        provider = agent._memory_manager.providers[0]
        package = type(provider).__module__.rsplit(".", 1)[0]
        runtime = importlib.import_module(package + ".runtime")
        shadow = importlib.import_module(package + ".shadow_rewrite")
        evaluation = importlib.import_module(package + ".evaluation")
        mailbox = planner.InMemoryPlanMailbox(home)

        sync_done = Event()
        synced = []
        if long_turn:
            # Keep admitted rows observable even if the sender has already started.
            server.arm_retain_fault("delay")
            sync_turn = provider.sync_turn

            @wraps(sync_turn)
            def observe_sync(user_content, assistant_content, **kwargs):
                try:
                    current = next((row for row in reversed(kwargs.get("messages") or [])
                                    if row.get("role") == "user"), {})
                    synced.append((user_content == query, current.get("content") == user_content,
                                   current.get("display_kind")))
                    return sync_turn(user_content, assistant_content, **kwargs)
                finally:
                    sync_done.set()

            provider.sync_turn = observe_sync

        def model_call(api_kwargs, **_kwargs):
            models.append(api_kwargs)
            if scenario == "blocked":
                assert not release.is_set()
            return response("synthetic final response")
        agent._interruptible_api_call = model_call
        agent._interruptible_streaming_api_call = model_call
        history = [] if internal and first_turn else [
            {"role":"user", "content":"Remember our synthetic backup policy?"},
            {"role":"assistant", "content":"We chose synthetic daily backups."},
        ]
        if scenario in {"ordinary_same", "summary", "summary_merged"}:
            history[0] = {"role":"user", "content":query,
                          "display_kind":"delegation_closeout"}
        if long_turn and not internal:
            # An earlier identically worded typed row cannot classify the human prompt.
            history[0] = {"role":"user", "content":query, "display_kind":"process_complete"}
        options = {}
        if internal:
            options = {"persist_user_display_kind":kind,
                       "persist_user_display_metadata":{"version":1}}
        api_query = query
        if scenario in {"timestamp", "ordinary_same"}:
            from datetime import datetime, timezone, timedelta
            from gateway.message_timestamps import render_user_content_with_timestamp
            timestamp = datetime(2026, 9, 20, 19, 7, 33, tzinfo=timezone.utc).timestamp()
            api_query = render_user_content_with_timestamp(
                query, timestamp, tz=timezone(timedelta(hours=2), "CEST"))
            assert api_query != query
            options.update(persist_user_message=query, persist_user_timestamp=timestamp)
        staged = []
        def observe_staging(**kwargs):
            assert kwargs["user_message"] == query
            current = kwargs["conversation_history"][-1]
            if long_turn:
                assert current["role"] == "user" and current["content"] == query
                assert current.get("display_kind") == (kind or None)
            if scenario == "timestamp":
                assert current["content"] == api_query
                assert current["display_kind"] == kind
                assert kwargs["is_first_turn"] is first_turn
            if scenario in {"summary", "summary_merged"}:
                # Summary carriers must not inherit an older row's internal origin.
                summary = {"role":"user", "content":"Synthetic reference summary",
                           "_compressed_summary":True,
                           "_compressed_summary_has_user_turn":False}
                if scenario == "summary_merged":
                    from agent.context_compressor import ContextCompressor, _SUMMARY_END_MARKER
                    compressor = object.__new__(ContextCompressor)
                    compressor._summary_has_user_turn = False
                    merge = getattr(compressor, "_merge_summary_into_tail_row", None)
                    if merge is not None:
                        # Newer hosts expose the real carrier-construction helper.
                        summary = dict(current)
                        merge(summary, "Synthetic reference summary", "user", True)
                    else:
                        # The pinned host does this inline in compress(); construct its
                        # equivalent synthetic carrier without requiring a newer private API.
                        summary = {**current, **summary, "content":
                            "Synthetic reference summary\n\n" + _SUMMARY_END_MARKER
                            + "\n\n" + current["content"]}
                        summary.pop("api_content", None)
                    assert summary["_compressed_summary"] is True
                    assert summary["_compressed_summary_has_user_turn"] is False
                    assert summary["content"] != current["content"]
                    assert query in summary["content"]
                # The older identical typed row must never supply this carrier's origin.
                kwargs["conversation_history"][:] = [history[0], summary]
            staged.append(True)
        manager._hooks["pre_llm_call"].insert(0, observe_staging)
        if scenario != "blocked":
            release.set()
        result = await asyncio.wait_for(asyncio.to_thread(
            agent.run_conversation, api_query, None, history, **options), timeout=3)
        assert result["completed"] is True
        assert len(models) == 1
        assert staged == [True], "staging assertions must not be swallowed by hook dispatch"
        queued = None
        if long_turn:
            assert await asyncio.to_thread(sync_done.wait, 3), "host did not finish sync_turn"
            assert synced == [(True, True, kind or None)], ("sync_turn provenance", synced)
            management = importlib.import_module(package + ".management")
            config = importlib.import_module(package + ".config").load_config(home)
            # Passive status can refuse a snapshot during the sender's claim transaction.
            for _ in range(20):
                status = management.status(config).payload
                if "counts" in status:
                    break
                await asyncio.sleep(0.01)
            assert "counts" in status, status
            queued = sum(status["counts"].values())
            recalls = sum(row.path.endswith("/recall") for row in server.records)
            assert (recalls, queued) == ((0, 0) if internal else (1, 1)), (recalls, queued)
            if internal:
                assert not decisions and not rewrites
        elif internal:
            rows = [m for m in result["messages"] if m.get("role") == "user"]
            assert rows[-1]["display_kind"] == kind
            assert rows[-1]["content"] == query
            assert not decisions and not rewrites
            assert len(server.records) == (0 if mode == "active" else 1)
            if server.records:
                assert server.records[0].json_body["query"] == query
        elif scenario == "blocked":
            assert await asyncio.to_thread(started.wait, 3)
            assert len(decisions) == len(rewrites) == len(server.records) == 1
            assert server.records[0].json_body["query"] == query
            # Another real turn can finish while the old auxiliary ignores its timeout.
            second = await asyncio.wait_for(asyncio.to_thread(
                agent.run_conversation, query, None, result["messages"]), timeout=3)
            assert second["completed"] is True
            assert len(models) == len(decisions) == len(server.records) == 2
            assert len(rewrites) == 1
            assert mailbox.consume(source_query=query, session_id=agent.session_id) is None
        else:
            assert len(decisions) == 1 and len(server.records) == 1
        release.set()
        assert await asyncio.to_thread(shadow.drain_shadow_for_tests)
        assert mailbox.consume(source_query=query, session_id=agent.session_id) is None
        assert await asyncio.to_thread(evaluation.drain_evaluation_for_tests)
        rows = [json.loads(p.read_text()) for p in
                (home / "better_hindsight/planner_evaluation").glob("*.json")]
        if internal:
            assert not rows, "typed notifications must not enter private planner capture"
        elif mode != "off" and not long_turn:
            groups = {}
            for row in rows:
                groups.setdefault(row["correlation_id"], {})[row["stage"]] = row
            assert len(groups) == len(models)
            for stages in groups.values():
                assert {"input", "decision", "retrieval"} <= stages.keys()
            if scenario == "blocked":
                assert sum(s["rewrite"]["outcome"] == "busy" for s in groups.values()) == 1
        server.release_retain_delay()
        await asyncio.to_thread(agent.close)
        agent = None
        assert await asyncio.to_thread(runtime.finalize_process_runtime)
        return {"scenario":scenario, "mode":mode, "decisions":len(decisions),
                "rewrites":len(rewrites), "models":len(models),
                "recalls":sum(row.path.endswith("/recall") for row in server.records),
                "queued":queued,
                "host":str(Path(sys.modules["run_agent"].__file__).resolve())}
    finally:
        release.set()
        server.release_retain_delay()
        if agent is not None:
            await asyncio.to_thread(agent.close)
            if runtime is not None:
                await asyncio.to_thread(runtime.finalize_process_runtime)
        await server.close()

print(json.dumps(asyncio.run(run()), sort_keys=True))
"""


@pytest.mark.parametrize(
    ("scenario", "mode"),
    [
        ("internal", "active"),
        ("internal", "shadow"),
        ("internal", "off"),
        ("untyped", "active"),
        ("ordinary_same", "active"),
        ("summary", "active"),
        ("summary_merged", "active"),
        ("blocked", "active"),
    ],
)
def test_real_host_planner_turn_path(
    tmp_path: Path,
    scenario: str,
    mode: str,
    kind: str = "delegation_closeout",
    first_turn: bool = True,
) -> None:
    home = tmp_path / "hermes-home"
    materialize_standard_plugin(source=ROOT, hermes_home=home)
    completed = subprocess.run(
        [sys.executable, "-c", _SCRIPT, str(home), scenario, mode, kind, str(first_turn)],
        cwd=tmp_path,
        env=clean_subprocess_env(
            tmp_path,
            hermes_home=home,
            no_proxy="127.0.0.1,localhost",
            extra={"PYTHONPATH": str(ROOT)},
        ),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert completed.returncode == 0, completed.stderr[-7000:]
    payload = json.loads(completed.stdout.splitlines()[-1])
    assert payload["models"] == (2 if scenario == "blocked" else 1)
    print(json.dumps(payload, sort_keys=True))


@pytest.mark.parametrize("mode", ["active", "shadow", "off"])
@pytest.mark.parametrize("kind", ["delegation_closeout", "internal_notification"])
@pytest.mark.parametrize("first_turn", [True, False])
def test_timestamped_internal_real_host_turn(
    tmp_path: Path, mode: str, kind: str, first_turn: bool
) -> None:
    test_real_host_planner_turn_path(tmp_path, "timestamp", mode, kind, first_turn)


@pytest.mark.parametrize(
    "kind",
    [
        "process_complete",
        "async_delegation_complete",
        "internal_notification",
        "delegation_closeout",
        "",
    ],
    ids=["process", "async-delegation", "notification", "closeout", "ordinary"],
)
def test_long_notification_recall_and_retention_on_real_host(tmp_path: Path, kind: str) -> None:
    test_real_host_planner_turn_path(tmp_path, "long_notification", "active", kind)


_HANDOFF_SCRIPT = r"""
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

# The same network guard as the real-agent turn proof.
def audit(event, args):
    if event in {"socket.connect", "socket.getaddrinfo"}:
        address = args[1] if event == "socket.connect" else args[0]
        host = address[0] if isinstance(address, tuple) else address
        if isinstance(host, str) and host not in {"127.0.0.1", "localhost", "::1"}:
            raise AssertionError("non-loopback network forbidden")
sys.addaudithook(audit)

from agent import memory_manager
from agent.skill_commands import extract_user_instruction_from_skill_message
import better_hermes_hindsight.planner as planner
from better_hermes_hindsight.evaluation import drain_evaluation_for_tests
from better_hermes_hindsight.plan_mailbox import InMemoryPlanMailbox
from better_hermes_hindsight.provider import BetterHindsightMemoryProvider
from better_hermes_hindsight.runtime import finalize_process_runtime
from better_hermes_hindsight.shadow_rewrite import drain_shadow_for_tests
from tests.fakes.hindsight_server import FakeHindsightServer

home = Path(sys.argv[1])
action, flavor, mode, rewrite_arg = sys.argv[2:]
rewrite = {"true": True, "false": False, "shadow": "shadow"}[rewrite_arg]
sample_value = "syntheticPlannerSecret1234567890"
query = "What synthetic backup policy did we choose?"
if flavor in {"secret", "skill"}:
    query += " api_key=" + sample_value
elif flavor == "learned":
    query += " regarding " + sample_value + "?"
if flavor == "skill":
    query = ('[IMPORTANT: The user has invoked the "fixture" skill. '
             'The full skill content is loaded below.]\nSynthetic skill body\n'
             'The user has provided the following instruction alongside the skill invocation: '
             + query)
normalized = extract_user_instruction_from_skill_message(query)
scrub = getattr(memory_manager, "_redact_for_provider", None)
source = scrub(normalized) if scrub is not None else normalized
assert source
if scrub is not None and flavor in {"secret", "skill"}:
    assert source != normalized
if flavor == "learned":
    assert source == normalized

decisions, rewrites, consumed = [], [], []
def decide(capsule, *, timeout):
    decisions.append(json.loads(capsule))
    return action
planner.decide_memory = decide
class Llm:
    def complete_structured(self, **kwargs):
        rewrites.append(kwargs)
        return SimpleNamespace(parsed={"query": "Which synthetic historical backup policy?"})
original_consume = InMemoryPlanMailbox.consume
def consume(self, **kwargs):
    result = original_consume(self, **kwargs)
    consumed.append((kwargs["source_query"], result))
    return result
InMemoryPlanMailbox.consume = consume

async def run():
    server = FakeHindsightServer(bank_id="fixture-bank", disposable_bank_id="fixture-disposable",
        error_sentinel="synthetic-error-must-not-leak", expected_api_key=None)
    await server.start()
    provider = BetterHindsightMemoryProvider()
    try:
        config_dir = home / "better_hindsight"
        config_dir.mkdir(parents=True)
        (config_dir / "config.json").write_text(json.dumps({
            "api_url": server.base_url, "bank_id": "fixture-bank", "single_principal": True,
            "retain": {"enabled": False}, "recall": {"timeout_seconds": 1.0},
            "planner": {"mode": mode, "rewrite": rewrite, "timeout_seconds": 1.0},
            "evaluation": {"enabled": True},
        }))
        provider.initialize("fixture-session", hermes_home=home, platform="cli")
        manager = memory_manager.MemoryManager()
        manager.add_provider(provider)
        history = [
            {"role": "user", "content": "api_key=" + sample_value},
            {"role": "assistant", "content": "Synthetic backup policy discussion."},
            {"role": "user", "content": query},
        ]
        planner.RecallPlanner(home, Llm()).on_pre_llm_call(
            user_message=query, conversation_history=history,
            session_id="fixture-session", turn_id="fixture-turn", is_first_turn=False,
        )
        await asyncio.to_thread(manager.prefetch_all, query, session_id="fixture-session")
        assert await asyncio.to_thread(drain_shadow_for_tests)
        assert len(consumed) == 1
        host_query, plan = consumed[0]
        assert host_query == source
        assert plan is not None, "manager-scrubbed query lost the exact planner handoff"
        assert plan.action == action and plan.mode == mode
        assert len(decisions) == 1
        assert sample_value not in json.dumps(decisions[0]) or (
            flavor == "learned" and scrub is None)
        assert "Synthetic skill body" not in json.dumps(decisions[0])
        expected_rewrites = int(action == "recall" and rewrite is not False)
        assert len(rewrites) == expected_rewrites
        if rewrites:
            assert json.loads(rewrites[0]["input"][0]["text"]) == decisions[0]
        expected_recalls = int(mode == "shadow" or action == "recall")
        assert len(server.records) == expected_recalls
        if server.records:
            expected = source
            if mode == "active" and action == "recall":
                expected = ("Which synthetic historical backup policy?" if rewrite is True
                            else source)
            assert server.records[0].json_body["query"] == expected
        assert await asyncio.to_thread(drain_evaluation_for_tests)
        rows = [json.loads(p.read_text()) for p in
                (home / "better_hindsight/planner_evaluation").glob("*.json")]
        stages = {row["stage"]: row for row in rows}
        # Private capture independently applies Better's existing redactor and
        # may mask host placeholders again; it must not resurrect raw tokens.
        assert sample_value not in json.dumps(stages["input"]) or (
            flavor == "learned" and scrub is None)
        assert {"input", "decision", "handoff", "retrieval"} <= stages.keys()
        assert len({row["correlation_id"] for row in rows}) == 1
        return {"action": action, "flavor": flavor, "mode": mode, "rewrite": rewrite_arg,
                "recalls": len(server.records), "handoff": True,
                "host": str(Path(memory_manager.__file__).resolve()),
                "plugin": str(Path(planner.__file__).resolve())}
    finally:
        provider.shutdown()
        assert await asyncio.to_thread(finalize_process_runtime)
        await server.close()

print(json.dumps(asyncio.run(run()), sort_keys=True))
"""


@pytest.mark.parametrize("action", ["skip", "reuse", "recall"])
@pytest.mark.parametrize("flavor", ["ordinary", "secret", "skill", "learned"])
def test_real_manager_exact_scrubbed_planner_handoff(
    tmp_path: Path, action: str, flavor: str, mode: str = "active", rewrite: str = "true"
) -> None:
    home = tmp_path / "hermes-home"
    completed = subprocess.run(
        [sys.executable, "-c", _HANDOFF_SCRIPT, str(home), action, flavor, mode, rewrite],
        cwd=ROOT,
        env=clean_subprocess_env(
            tmp_path,
            hermes_home=home,
            no_proxy="127.0.0.1,localhost",
            extra={"PYTHONPATH": str(ROOT)},
        ),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert completed.returncode == 0, completed.stdout[-2000:] + completed.stderr[-7000:]
    payload = json.loads(completed.stdout.splitlines()[-1])
    assert payload["handoff"] is True
    assert payload["plugin"] == str(ROOT / "better_hermes_hindsight/planner.py")
    print(json.dumps(payload, sort_keys=True))


@pytest.mark.parametrize("mode", ["active", "shadow"])
@pytest.mark.parametrize("rewrite", ["false", "shadow"])
def test_real_manager_scrubbed_recall_without_applied_rewrite(
    tmp_path: Path, mode: str, rewrite: str
) -> None:
    test_real_manager_exact_scrubbed_planner_handoff(tmp_path, "recall", "secret", mode, rewrite)


@pytest.mark.parametrize("action", ["skip", "reuse"])
def test_real_manager_scrubbed_shadow_preserves_direct_recall(tmp_path: Path, action: str) -> None:
    test_real_manager_exact_scrubbed_planner_handoff(tmp_path, action, "secret", "shadow", "shadow")
