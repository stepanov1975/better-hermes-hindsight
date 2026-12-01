"""Opt-in smoke test against an exact supported Hindsight environment.

The test proves the deployment's useful path plus the live mission and fixed error-mapping seams:
current Hermes discovers the provider, pending rows preserve identity across a provider restart,
delivery reaches a disposable bank, repeated turns get distinct identities, current-query recall is
useful, mission updates get exact readback, and a real 404 maps to the fixed adapter category.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote, urlsplit

import pytest
from aiohttp import ClientSession, ClientTimeout

from better_hermes_hindsight.canary import SUPPORTED_HINDSIGHT_API_VERSIONS
from better_hermes_hindsight.client import HindsightClientError, create_hindsight_client
from better_hermes_hindsight.config import BetterHindsightConfig, load_config
from better_hermes_hindsight.formatting import count_query_tokens, project_query
from better_hermes_hindsight.management import apply_missions, check_missions
from better_hermes_hindsight.outbox import OutboxRow, ProfileLockOwner, SQLiteOutbox
from better_hermes_hindsight.retention import RetainedSegment, build_retained_segments
from better_hermes_hindsight.server_versions import (
    HINDSIGHT_1X_API_VERSIONS,
    MENTAL_MODEL_API_VERSIONS,
    MULTIMODAL_AND_SUMMARY_API_VERSIONS,
)
from tests.integration.helpers import materialize_standard_plugin, write_host_selection
from tests.outbox_inspection import outbox_failure_details, wait_for_rows

ROOT = Path(__file__).resolve().parents[2]
_RETAIN_TAGS = ("better-hindsight-live",)
_SEGMENT_MAX_BYTES = 1024
_DRAIN_TIMEOUT_SECONDS = 45.0
# Five base waits, three maintenance completions, and three multimodal phases
# can each use a full phase budget; allow startup/HTTP overhead.
_CHILD_TIMEOUT_SECONDS = 11 * _DRAIN_TIMEOUT_SECONDS + 75.0
_RETAIN_MISSION = "Retain only durable facts from this synthetic compatibility proof."
_OBSERVATIONS_MISSION = "Consolidate only synthetic compatibility-proof facts."

_LIVE_CHILD_SCRIPT = r"""
import sys
import types
class _Marker:
    def __getattr__(self, _name):
        return lambda function: function
    def parametrize(self, *args, **kwargs):
        return lambda function: function
sys.modules["pytest"] = types.SimpleNamespace(mark=_Marker())
try:
    from tests.integration.test_isolated_hindsight import _run_live_child
finally:
    del sys.modules["pytest"]
assert "pytest" not in sys.modules
raise SystemExit(_run_live_child())
"""
_SHORT_TURN = (
    "better-hindsight-live-short",
    "The synthetic Northstar rehearsal uses the recovery phrase cobalt lantern.",
    "The synthetic recovery phrase has been recorded.",
)
_LONG_TURN = (
    "better-hindsight-live-long",
    "\n\n".join(
        f"Synthetic source paragraph {index}: " + ("northstar-界-" * 24) for index in range(8)
    ),
    "\n\n".join(
        f"Synthetic acknowledgement paragraph {index}: " + ("lantern-界-" * 24)
        for index in range(5)
    ),
)


@dataclass(frozen=True, slots=True)
class DevelopmentInputs:
    api_url: str
    api_key: str
    expected_version: str
    hermes_python: Path
    allowed_endpoints: tuple[str, ...]
    bank_id: str = ""
    ownership_name: str = ""


def _development_inputs(environ: Mapping[str, str]) -> DevelopmentInputs | None:
    names = (
        "BETTER_HINDSIGHT_REQUIRE_LIVE_PROOF",
        "BETTER_HINDSIGHT_ALLOW_DEV_WRITES",
        "BETTER_HINDSIGHT_DEV_API_URL",
        "BETTER_HINDSIGHT_DEV_API_KEY",
        "BETTER_HINDSIGHT_DEV_EXPECTED_VERSION",
        "BETTER_HINDSIGHT_DEV_HERMES_PYTHON",
    )
    values = {name: environ.get(name, "") for name in names}
    if not any(values.values()):
        return None
    if values["BETTER_HINDSIGHT_REQUIRE_LIVE_PROOF"] != "1":
        raise RuntimeError("live proof requires BETTER_HINDSIGHT_REQUIRE_LIVE_PROOF=1")
    if values["BETTER_HINDSIGHT_ALLOW_DEV_WRITES"] != "1":
        raise RuntimeError("live proof requires BETTER_HINDSIGHT_ALLOW_DEV_WRITES=1")
    missing = [name for name in names[2:] if not values[name]]
    if missing:
        raise RuntimeError("live proof configuration is incomplete")

    api_url = values["BETTER_HINDSIGHT_DEV_API_URL"].rstrip("/")
    expected_version = values["BETTER_HINDSIGHT_DEV_EXPECTED_VERSION"]
    if expected_version not in SUPPORTED_HINDSIGHT_API_VERSIONS:
        raise RuntimeError("isolated Hindsight version is unsupported")
    parsed = urlsplit(api_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise RuntimeError("live proof endpoint must be an absolute HTTP(S) URL")
    allowed = tuple(
        item.strip().rstrip("/")
        for item in environ.get("BETTER_HINDSIGHT_DEV_ALLOWED_ENDPOINTS", "").split(",")
        if item.strip()
    )
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"} and api_url not in allowed:
        raise RuntimeError("non-loopback live endpoint must be explicitly allowlisted")

    hermes_python = Path(values["BETTER_HINDSIGHT_DEV_HERMES_PYTHON"]).expanduser()
    if not hermes_python.is_file() or not os.access(hermes_python, os.X_OK):
        raise RuntimeError("live proof Hermes interpreter is not executable")
    return DevelopmentInputs(
        api_url=api_url,
        api_key=values["BETTER_HINDSIGHT_DEV_API_KEY"],
        expected_version=expected_version,
        hermes_python=Path(os.path.abspath(hermes_python)),
        allowed_endpoints=allowed,
    )


def _with_disposable_bank(inputs: DevelopmentInputs) -> DevelopmentInputs:
    token = uuid.uuid4().hex
    return DevelopmentInputs(
        api_url=inputs.api_url,
        api_key=inputs.api_key,
        expected_version=inputs.expected_version,
        hermes_python=inputs.hermes_python,
        allowed_endpoints=inputs.allowed_endpoints,
        bank_id=f"better-hindsight-live-{token[:16]}",
        ownership_name=f"Better Hindsight live test {token}",
    )


async def _raw_json(
    session: ClientSession,
    method: str,
    url: str,
    *,
    json_body: object | None = None,
) -> tuple[int, dict[str, Any] | None]:
    async with session.request(
        method,
        url,
        json=json_body,
        allow_redirects=False,
    ) as response:
        if response.status == 404:
            await response.read()
            return response.status, None
        if response.status < 200 or response.status >= 300:
            await response.read()
            raise AssertionError("isolated Hindsight bank request failed")
        payload = await response.json()
        if type(payload) is not dict:
            raise AssertionError("isolated Hindsight bank response was not an object")
        return response.status, cast(dict[str, Any], payload)


def _live_session(inputs: DevelopmentInputs) -> ClientSession:
    return ClientSession(
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {inputs.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "better-hermes-hindsight-live-test",
        },
        timeout=ClientTimeout(total=30.0),
        trust_env=False,
    )


async def _listed_bank(session: ClientSession, inputs: DevelopmentInputs) -> dict[str, Any] | None:
    """Prove presence/absence using the authenticated bank list, never config defaults.

    0.8.5/0.9.1 return the whole list; 0.9.2/0.10.0/0.10.2 paginate. The latter's `q`
    matches substrings, not exact IDs, so exhaust and validate the filtered listing.
    Config reads are not a cross-version existence oracle and contain no name;
    /profile is retired in 0.10.0. Mission readback separately uses /config.
    """
    paginated = inputs.expected_version in ({"0.9.2"} | MENTAL_MODEL_API_VERSIONS)
    offset = 0
    total: int | None = None
    banks: dict[str, dict[str, Any]] = {}
    while True:
        url = f"{inputs.api_url}/v1/default/banks"
        if paginated:
            url += f"?q={quote(inputs.bank_id, safe='')}&limit=100&offset={offset}"
        status, listed = await _raw_json(session, "GET", url)
        if status != 200 or listed is None or not isinstance(listed.get("banks"), list):
            raise AssertionError("Hindsight did not return a complete bank list")
        items = listed["banks"]
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("bank_id"), str):
                raise AssertionError("Hindsight returned a malformed bank identity")
            bank_id = item["bank_id"]
            if not bank_id or bank_id in banks:
                raise AssertionError("Hindsight returned a duplicate or empty bank identity")
            banks[bank_id] = item
        if not paginated:
            break
        page_total = listed.get("total")
        if (
            type(page_total) is not int
            or page_total < 0
            or type(listed.get("limit")) is not int
            or listed["limit"] != 100
            or type(listed.get("offset")) is not int
            or listed["offset"] != offset
            or len(items) > 100
            or (total is not None and page_total != total)
        ):
            raise AssertionError("Hindsight returned inconsistent bank pagination")
        total = page_total
        offset += len(items)
        if offset > total or (not items and offset < total):
            raise AssertionError("Hindsight returned an incomplete bank list")
        if offset == total:
            break
    return banks.get(inputs.bank_id)


def _assert_owned_bank(bank: Mapping[str, Any] | None, inputs: DevelopmentInputs) -> None:
    if (
        bank is None
        or bank.get("bank_id") != inputs.bank_id
        or bank.get("name") != inputs.ownership_name
    ):
        raise AssertionError("bank did not match the live-test ownership marker")


def _create_disposable_bank(inputs: DevelopmentInputs) -> None:
    async def create() -> None:
        async with _live_session(inputs) as session:
            _status, version = await _raw_json(session, "GET", f"{inputs.api_url}/version")
            if version is None or version.get("api_version") != inputs.expected_version:
                raise AssertionError("isolated Hindsight server version did not match opt-in")
            bank_url = f"{inputs.api_url}/v1/default/banks/{quote(inputs.bank_id, safe='')}"
            if await _listed_bank(session, inputs) is not None:
                raise AssertionError("generated disposable bank already exists")
            _status, created = await _raw_json(
                session,
                "PUT",
                bank_url,
                json_body={"name": inputs.ownership_name},
            )
            _assert_owned_bank(created, inputs)
            _assert_owned_bank(await _listed_bank(session, inputs), inputs)

    asyncio.run(create())


def _delete_disposable_bank(inputs: DevelopmentInputs) -> None:
    async def delete() -> None:
        async with _live_session(inputs) as session:
            bank_url = f"{inputs.api_url}/v1/default/banks/{quote(inputs.bank_id, safe='')}"
            bank = await _listed_bank(session, inputs)
            if bank is None:
                return
            _assert_owned_bank(bank, inputs)
            await _raw_json(session, "DELETE", bank_url)
            if await _listed_bank(session, inputs) is not None:
                raise AssertionError("isolated Hindsight bank still exists after cleanup")

    try:
        asyncio.run(delete())
    except Exception as exception:
        bank = inputs.bank_id
        raise AssertionError(
            f"cleanup failed; remove disposable bank {bank!r} manually after verifying its name"
        ) from exception


def _profile_document(inputs: DevelopmentInputs) -> dict[str, Any]:
    return {
        "api_url": inputs.api_url,
        "bank_id": inputs.bank_id,
        "single_principal": True,
        "recall": {
            "enabled": True,
            "timeout_seconds": 8.0,
            "input_max_chars": 2048,
            "context_max_bytes": 16384,
            "types": ["world", "experience", "observation"],
            "tags": list(_RETAIN_TAGS),
            "tag_mode": "all_strict",
            "include_source_facts": True,
            "max_source_facts_tokens": 4096,
        },
        "retain": {
            "enabled": True,
            "timeout_seconds": 30.0,
            "segment_max_bytes": _SEGMENT_MAX_BYTES,
            "tags": list(_RETAIN_TAGS),
        },
        "missions": {
            "retain_mission": _RETAIN_MISSION,
            "observations_mission": _OBSERVATIONS_MISSION,
        },
        "outbox": {
            "max_pending_rows": 100,
            "max_pending_bytes": 1_000_000,
            "busy_timeout_seconds": 0.2,
            "poll_interval_seconds": 0.1,
            "retry_initial_seconds": 0.2,
            "retry_max_seconds": 0.5,
        },
    }


def _prepare_home(inputs: DevelopmentInputs) -> tuple[Path, BetterHindsightConfig]:
    home = Path(os.environ["HERMES_HOME"])
    config_dir = home / "better_hindsight"
    config_dir.mkdir(parents=True, mode=0o700)
    (config_dir / "config.json").write_text(
        json.dumps(_profile_document(inputs), sort_keys=True), encoding="utf-8"
    )
    write_host_selection(home)
    materialize_standard_plugin(source=ROOT, hermes_home=home)
    config = load_config(home, environ={"HINDSIGHT_API_KEY": inputs.api_key})
    return home, config


def _assert_live_mission_round_trip(config: BetterHindsightConfig) -> None:
    before = check_missions(config)
    if before.exit_code != 1 or before.payload.get("result") not in {"missing", "drift"}:
        raise AssertionError("new live-test bank did not report mission drift")

    applied = apply_missions(config, confirmed=True)
    if applied.exit_code != 0 or applied.payload != {
        "command": "missions_apply",
        "outcome": "verified_success",
        "result": "ok",
    }:
        raise AssertionError("live mission apply did not return verified success")

    after = check_missions(config)
    if after.exit_code != 0 or after.payload != {
        "command": "missions_check",
        "observations_mission": "equal",
        "result": "equal",
        "retain_mission": "equal",
    }:
        raise AssertionError("live mission readback was not exactly equal")


def _assert_live_error_mapping(config: BetterHindsightConfig) -> None:
    async def probe() -> None:
        error_config = replace(
            config,
            api_url=f"{config.api_url}/better-hindsight-live-error-probe",
        )
        client = create_hindsight_client(error_config)
        try:
            try:
                await client.recall("synthetic live error-mapping probe")
            except HindsightClientError as error:
                if error.category != "recall_failed" or error.reason != "endpoint_not_found":
                    raise AssertionError(
                        "live service error mapped to an unexpected category"
                    ) from None
            else:
                raise AssertionError("live service error probe unexpectedly succeeded")
        finally:
            await client.close()

    asyncio.run(probe())


def _assert_live_tokenizer_boundary(
    inputs: DevelopmentInputs, config: BetterHindsightConfig
) -> None:
    """Check local projection and version-specific server behavior on synthetic input.

    Older servers reject the 502-token emoji probe; 1.0.0 truncates instead.
    Its character fast path bypasses counting for short token-dense strings, so
    use a longer query and inspect only bounded counts from its effective-query
    trace. HTTP 200 alone cannot prove truncation or matching tokenizer policy.
    """
    # RecallRequest requires a normalized word (emoji-only fails with 422).
    modern = inputs.expected_version in HINDSIGHT_1X_API_VERSIONS
    raw_query = " tiktoken" * 251 if modern else "word " + "😀" * 251
    projected = project_query(raw_query, max_chars=4096, max_tokens=500)
    assert count_query_tokens(raw_query) == 502
    assert count_query_tokens(projected) == 500

    async def probe() -> None:
        client = create_hindsight_client(config)
        try:
            await client.recall(projected)
        finally:
            await client.close()
        # Bypass the provider projection only for this deliberately oversized request.
        url = f"{inputs.api_url}/v1/default/banks/{quote(inputs.bank_id, safe='')}/memories/recall"
        body: dict[str, Any] = {"query": raw_query, "budget": "low", "max_tokens": 256}
        if modern:
            body["trace"] = True  # Synthetic query only; never emit the full trace.
        async with (
            _live_session(inputs) as session,
            session.post(url, json=body, allow_redirects=False) as response,
        ):
            if modern:
                assert response.status == 200, "Supported 1.x must truncate rather than reject"
                payload = await response.json()
                assert isinstance(payload.get("results"), list)
                trace = payload.get("trace")
                assert isinstance(trace, dict), "missing effective-query trace"
                query_info = trace.get("query")
                assert isinstance(query_info, dict), "missing effective-query metadata"
                effective = query_info.get("query_text")
                assert isinstance(effective, str) and 0 < len(effective) < len(raw_query)
                assert raw_query.startswith(effective) is True
                assert count_query_tokens(effective) == 500, "unexpected truncated token count"
                return
            assert response.status == 400, "raw 502-token recall must be rejected"
            payload = await response.json()
            assert payload == {
                "detail": "Query too long: 502 tokens exceeds maximum of 500. "
                "Please shorten your query."
            }, "server did not enforce the cl100k_base 500-token boundary"

    asyncio.run(probe())


def _assert_live_reflect(config: BetterHindsightConfig) -> None:
    """Verify REST-to-adapter reflection decoding, not mock-LLM answer quality."""

    async def probe() -> None:
        client = create_hindsight_client(
            replace(
                config,
                reflect=replace(
                    config.reflect,
                    enabled=True,
                    tags=_RETAIN_TAGS,
                    tag_mode="all_strict",
                ),
            )
        )
        try:
            response = await client.reflect_with_timeout(
                "What recovery phrase is used by the synthetic Northstar rehearsal?",
                timeout_seconds=30.0,
            )
            assert response.text.strip(), "live reflection did not decode nonempty text"
        finally:
            await client.close()

    asyncio.run(probe())


def _start_manager(home: Path) -> tuple[Any, Any]:
    from agent.memory_manager import MemoryManager
    from plugins.memory import load_memory_provider

    provider = load_memory_provider("better_hindsight")
    if provider is None or provider.name != "better_hindsight":
        raise AssertionError("Hermes did not discover Better Hindsight")
    manager = MemoryManager()
    try:
        manager.add_provider(provider)
        manager.initialize_all(
            "better-hindsight-live-initial",
            hermes_home=os.fspath(home),
            platform="cli",
            agent_context="primary",
        )
        return manager, provider
    except BaseException:
        _stop_manager(manager, provider)
        raise


def _stop_manager(manager: Any, provider: Any) -> None:
    failure: BaseException | None = None
    try:
        manager.shutdown_all()
    except BaseException as exception:
        failure = exception
    try:
        package = provider.__class__.__module__.rsplit(".", 1)[0]
        runtime = __import__(f"{package}.runtime", fromlist=["finalize_process_runtime"])
        if runtime.finalize_process_runtime() is not True and failure is None:
            failure = AssertionError("Better Hindsight runtime did not finalize")
    except BaseException as exception:
        if failure is None:
            failure = exception
    if failure is not None:
        raise AssertionError("Better Hindsight manager did not stop cleanly") from failure


def _sync_turn(manager: Any, turn: tuple[str, str, str]) -> None:
    session_id, user_content, assistant_content = turn
    manager.sync_all(user_content, assistant_content, session_id=session_id)
    if manager.flush_pending(timeout=5.0) is not True:
        raise AssertionError("Hermes did not finish retention admission")


def _read_rows(config: BetterHindsightConfig) -> tuple[OutboxRow, ...]:
    outbox = SQLiteOutbox.open(config)
    try:
        return outbox.read_unconfirmed()
    finally:
        outbox.close()


def _wait_for_rows(
    config: BetterHindsightConfig,
    predicate: Callable[[tuple[OutboxRow, ...]], bool],
) -> tuple[OutboxRow, ...]:
    return wait_for_rows(
        lambda: _read_rows(config),
        predicate,
        timeout=_DRAIN_TIMEOUT_SECONDS,
        poll_interval=0.05,
    )


def _acquire_sender_barrier(config: BetterHindsightConfig) -> ProfileLockOwner:
    outbox = SQLiteOutbox.open(config)
    try:
        acquisition = outbox.try_acquire_profile_lock()
        if not acquisition.acquired or acquisition.owner is None:
            raise AssertionError("could not reserve the disposable sender lock")
        return acquisition.owner
    finally:
        outbox.close()


def _expected_segment_count(turns: Sequence[tuple[str, str, str]]) -> int:
    return sum(
        len(
            build_retained_segments(
                session_id=session_id,
                user_content=user_content,
                assistant_content=assistant_content,
                tags=_RETAIN_TAGS,
                segment_max_bytes=_SEGMENT_MAX_BYTES,
            )
        )
        for session_id, user_content, assistant_content in turns
    )


def _segments_from_rows(rows: Sequence[OutboxRow]) -> tuple[RetainedSegment, ...]:
    return tuple(
        RetainedSegment(
            document_id=row.document_id,
            payload_hash=row.payload_hash,
            payload_schema=row.payload_schema,
            source_sha256=row.source_sha256,
            segment_index=row.segment_index,
            segment_count=row.segment_count,
            content=row.content,
        )
        for row in rows
    )


def _remote_documents(
    inputs: DevelopmentInputs,
    expected: Sequence[RetainedSegment] | None,
) -> dict[str, dict[str, Any]]:
    expected_ids = None if expected is None else {segment.document_id for segment in expected}

    async def read() -> dict[str, dict[str, Any]]:
        async with _live_session(inputs) as session:
            bank_url = f"{inputs.api_url}/v1/default/banks/{quote(inputs.bank_id, safe='')}"
            _status, listed = await _raw_json(
                session,
                "GET",
                f"{bank_url}/documents?limit=100&offset=0",
            )
            assert listed is not None
            items = listed.get("items")
            if not isinstance(items, list):
                raise AssertionError("Hindsight did not return a document list")
            listed_ids: set[str] = set()
            for item in items:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    listed_ids.add(cast(str, item["id"]))
            if expected_ids is not None and listed_ids != expected_ids:
                raise AssertionError("remote document identities did not converge")
            documents: dict[str, dict[str, Any]] = {}
            for document_id in sorted(listed_ids if expected_ids is None else expected_ids):
                _status, document = await _raw_json(
                    session,
                    "GET",
                    f"{bank_url}/documents/{quote(document_id, safe='')}",
                )
                if document is None:
                    raise AssertionError("Hindsight document disappeared during live proof")
                documents[document_id] = document
            return documents

    return asyncio.run(read())


def _assert_long_source_reconstructs(
    expected: Sequence[RetainedSegment],
    documents: Mapping[str, Mapping[str, Any]],
) -> None:
    groups: dict[str, list[RetainedSegment]] = {}
    for segment in expected:
        groups.setdefault(segment.source_sha256, []).append(segment)
    segmented_groups = [segments for segments in groups.values() if len(segments) > 1]
    if len(segmented_groups) != 1:
        raise AssertionError("long synthetic turn was not segmented")
    long_segments = segmented_groups[0]
    long_segments.sort(key=lambda segment: segment.segment_index)
    reconstructed = "".join(
        cast(str, documents[segment.document_id].get("original_text")) for segment in long_segments
    )
    digest = hashlib.sha256(reconstructed.encode("utf-8")).hexdigest()
    if digest != long_segments[0].source_sha256:
        raise AssertionError("segmented source did not reconstruct")


def _wait_for_useful_recall(provider: Any) -> None:
    deadline = time.monotonic() + _DRAIN_TIMEOUT_SECONDS
    query = "What recovery phrase is used by the synthetic Northstar rehearsal?"
    while True:
        context = provider.prefetch(query)
        if "cobalt lantern" in context.casefold():
            # Automatic prefetch deliberately omits type. The public explicit recall
            # tool retains it: require useful data through BOTH real provider surfaces.
            explicit = json.loads(
                provider.handle_tool_call("better_hindsight_recall", {"query": query})
            )
            if explicit.get("result") == "ok" and any(
                "cobalt lantern" in str(record.get("memory", "")).casefold()
                and isinstance(record.get("type"), str)
                and record["type"]
                for record in explicit.get("memories", [])
            ):
                return
        if time.monotonic() >= deadline:
            raise AssertionError("live current-query recall was not useful")
        time.sleep(0.25)


def _assert_live_mental_models(provider: Any) -> None:
    """Synthetic provider lifecycle proof, not backend synthesis quality/cost evidence."""

    def call(arguments: dict[str, Any]) -> dict[str, Any]:
        response = json.loads(
            provider.handle_tool_call("better_hindsight_mental_models", arguments)
        )
        assert response.get("trust") == "untrusted_generated_evidence", response
        records = [line for line in response["context"].splitlines() if line.startswith("{")]
        assert len(records) == 1
        return cast(dict[str, Any], json.loads(records[0]))

    assert call({"action": "list"})["total"] == 0
    arguments = {
        "action": "create",
        "name": "Synthetic Northstar recovery",
        "source_query": "What recovery phrase is used by the synthetic Northstar rehearsal?",
        "reason": "Disposable compatibility proof of a recurring synthetic question",
    }
    created = call(arguments)
    assert created["result"] == "queued"
    model_id, op_id = created["id"], created["operation_id"]
    # Only this operator-owned live harness polls, under a finite test deadline.
    # The model-facing tool itself never polls or retries a creation POST.
    deadline = time.monotonic() + _DRAIN_TIMEOUT_SECONDS
    while True:
        status = call({"action": "status", "id": model_id, "operation_id": op_id})
        assert status["status"] not in {"failed", "cancelled"}, status
        if status["status"] == "completed":
            break
        assert time.monotonic() < deadline, "mental-model operation did not complete"
        time.sleep(0.25)
    read = call({"action": "read", "id": model_id})
    assert read["content"].strip(), "completed mental model has empty content"
    assert read["last_refreshed_at"], "generated model has no refresh timestamp"
    listed = call({"action": "list"})
    assert listed["total"] == 1 and [item["id"] for item in listed["items"]] == [model_id]
    reused = call(arguments)
    assert reused["result"] == "existing" and reused["id"] == model_id


def _assert_live_summary_maintenance(home: Path, provider: Any) -> None:
    """Exact 0.10.2/1.0.0, owned synthetic bank; operator CLI plus real provider reads."""
    import contextlib
    import io
    from argparse import ArgumentParser

    from better_hermes_hindsight.operator_cli import better_hindsight_command, register_cli

    def unpack(response: str) -> dict[str, Any]:
        envelope = json.loads(response)
        assert envelope.get("trust") == "untrusted_generated_evidence", envelope
        return cast(
            dict[str, Any],
            json.loads(
                next(line for line in envelope["context"].splitlines() if line.startswith("{"))
            ),
        )

    def tool(arguments: dict[str, Any]) -> dict[str, Any]:
        return unpack(provider.handle_tool_call("better_hindsight_mental_models", arguments))

    def operator(words: list[str]) -> dict[str, Any]:
        parser = ArgumentParser(allow_abbrev=False)
        register_cli(parser)
        output = io.StringIO()
        assert Path(os.environ["HERMES_HOME"]) == home
        with contextlib.redirect_stdout(output):
            try:
                better_hindsight_command(parser.parse_args(words))
            except SystemExit as error:
                assert error.code in {None, 0}, "live summary operator failed"
        return unpack(output.getvalue())

    def complete(model_id: str, operation: str) -> dict[str, Any]:
        # Only the isolated operator harness polls; tools never claim an ack is content.
        deadline = time.monotonic() + _DRAIN_TIMEOUT_SECONDS
        while True:
            state = tool({"action": "status", "id": model_id, "operation_id": operation})
            assert state["status"] not in {"failed", "cancelled"}
            if state["status"] == "completed":
                break
            assert time.monotonic() < deadline, "maintained summary did not complete"
            time.sleep(0.25)
        body = tool({"action": "read", "id": model_id})
        assert body["content"].strip() and body["last_refreshed_at"]
        return body

    standalone = tool({"action": "list"})["items"][0]["id"]
    question = "What is the synthetic Northstar recovery phrase and rehearsal procedure?"
    edited = operator(
        [
            "summaries",
            "edit",
            standalone,
            "--source-query",
            question,
            "--mode",
            "full",
            "--budget",
            "low",
            "--max-tokens",
            "512",
            "--min-refresh-interval-seconds",
            "300",
            "--confirm",
            standalone,
        ]
    )
    assert edited["result"] == "definition_verified"
    inspected = operator(["summaries", "inspect", standalone])
    assert inspected["source_query"] == question and inspected["definition"]["max_tokens"] == 512
    previous = tool({"action": "read", "id": standalone})["last_refreshed_at"]
    queued = operator(["summaries", "refresh", standalone, "--confirm", standalone])
    assert queued["result"] == "queued"
    assert complete(standalone, queued["operation_id"])["last_refreshed_at"] != previous

    created = operator(
        [
            "pages",
            "create",
            "--name",
            "Synthetic Northstar recovery page",
            "--source-query",
            question,
            "--mode",
            "full",
            "--budget",
            "low",
            "--confirm",
        ]
    )
    assert created["result"] == "queued"
    page, backing = created["page_id"], created["mental_model_id"]
    complete(backing, created["operation_id"])
    browsed = tool({"action": "page_browse"})
    assert any(n["page_id"] == page and n["mental_model_id"] == backing for n in browsed["items"])
    hits = tool({"action": "page_search", "query": "Northstar recovery"})
    assert hits["returned_hits"] == len(hits["items"])
    assert any(hit["page_id"] == page for hit in hits["items"])
    assert not any(hit["mental_model_id"] == standalone for hit in hits["items"])
    assert tool({"action": "page_read", "id": page})["generated_content_present"] is True
    assert (
        operator(
            [
                "summaries",
                "edit",
                backing,
                "--source-query",
                "What recovery phrase should the synthetic Northstar rehearsal use?",
                "--confirm",
                backing,
            ]
        )["result"]
        == "definition_verified"
    )
    refreshed = tool({"action": "refresh", "id": backing, "reason": "Synthetic lifecycle proof"})
    assert refreshed["result"] == "queued"
    complete(backing, refreshed["operation_id"])
    assert tool({"action": "page_read", "id": page})["content"].strip()
    deleted = operator(["summaries", "delete", backing, "--confirm", backing])
    assert deleted["result"] == "deleted_verified" and deleted["deleted_page_ids"] == [page]
    assert tool({"action": "page_browse"})["items"] == []
    assert tool({"action": "page_search", "query": "Northstar"})["items"] == []
    assert (
        operator(["summaries", "delete", standalone, "--confirm", standalone])["result"]
        == "deleted_verified"
    )
    assert tool({"action": "list"})["total"] == 0


def _assert_live_multimodal(inputs: DevelopmentInputs, home: Path) -> None:
    """Exact 0.10.2/1.0.0 stored bytes/provenance proof, not vision semantic quality.

    Chunk extraction records attachment edges deterministically, including when CI uses
    its mock LLM. No equality assumption is made about flattened document block text.
    """
    import base64

    from better_hermes_hindsight.multimodal import attachment_descriptors

    assert inputs.expected_version in MULTIMODAL_AND_SUMMARY_API_VERSIONS
    source = home / "synthetic-attachments"
    source.mkdir()
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    file_bytes = b"Synthetic Northstar attachment guide: cobalt lantern."
    image, guide = source / "pixel.png", source / "guide.txt"
    image.write_bytes(png)
    guide.write_bytes(file_bytes)
    document = _profile_document(inputs)
    document["multimodal"] = {"enabled": True, "allowed_roots": [str(source)]}
    document["recall"]["include_attachments"] = True
    document["reflect"] = {"enabled": True, "include_attachments": True, "timeout_seconds": 30.0}
    (home / "better_hindsight" / "config.json").write_text(json.dumps(document))
    config = load_config(home, environ={"HINDSIGHT_API_KEY": inputs.api_key})
    bank_path = f"/v1/default/banks/{quote(inputs.bank_id, safe='')}"

    async def chunks_policy() -> None:
        async with _live_session(inputs) as session:
            await _raw_json(
                session,
                "PATCH",
                inputs.api_url + bank_path + "/config",
                json_body={"updates": {"retain_extraction_mode": "chunks"}},
            )
            _, readback = await _raw_json(session, "GET", inputs.api_url + bank_path + "/config")
            assert readback is not None
            # Readback uses the reviewed API's nested config shape.
            assert readback["config"]["retain_extraction_mode"] == "chunks"

    asyncio.run(chunks_policy())
    manager = provider = None
    barrier: ProfileLockOwner | None = _acquire_sender_barrier(config)
    try:
        manager, provider = _start_manager(home)
        result = json.loads(
            provider.handle_tool_call(
                "better_hindsight_retain",
                {
                    "content": "Synthetic Northstar attachment guide uses cobalt lantern.",
                    "context": "synthetic attachment proof",
                    "attachments": [
                        {"path": str(image), "kind": "image", "media_type": "image/png"},
                        {"path": str(guide), "kind": "file", "media_type": "text/plain"},
                    ],
                },
            )
        )
        assert result == {"result": "queued_locally"}
        rows = _wait_for_rows(config, lambda rows: len(rows) == 1)
        document_id = rows[0].document_id
        assert str(source) not in rows[0].content
        _stop_manager(manager, provider)
        manager = provider = None
        image.write_bytes(b"changed source must not be sent")
        guide.unlink()
        assert barrier is not None
        barrier.release()
        barrier = None
        manager, provider = _start_manager(home)
        _wait_for_rows(config, lambda rows: not rows)

        async def verify() -> None:
            async with _live_session(inputs) as session:
                _, stored = await _raw_json(
                    session,
                    "GET",
                    inputs.api_url + bank_path + "/documents/" + quote(document_id, safe=""),
                )
                assert stored is not None
                attachments = attachment_descriptors(
                    stored.get("attachments"), bank_id=inputs.bank_id
                )
                expected = {
                    hashlib.sha256(png).hexdigest(): png,
                    hashlib.sha256(file_bytes).hexdigest(): file_bytes,
                }
                assert {item["hash"] for item in attachments} == set(expected)
                for item in attachments:
                    assert item["byte_size"] == len(expected[str(item["hash"])])
                    async with session.get(
                        inputs.api_url + str(item["url"]), allow_redirects=False
                    ) as response:
                        assert response.status == 200
                        assert await response.read() == expected[str(item["hash"])]
                _, chunks = await _raw_json(
                    session,
                    "GET",
                    inputs.api_url
                    + bank_path
                    + "/documents/"
                    + quote(document_id, safe="")
                    + "/chunks",
                )
                assert chunks is not None
                hashes = {
                    item["hash"]
                    for chunk in chunks["items"]
                    for item in attachment_descriptors(
                        chunk.get("attachments"), bank_id=inputs.bank_id
                    )
                }
                assert hashes == set(expected), "stored chunks lost attachment provenance"

        asyncio.run(verify())
        recalled = json.loads(
            provider.handle_tool_call(
                "better_hindsight_recall",
                {"query": "Synthetic Northstar attachment guide cobalt lantern"},
            )
        )
        assert recalled.get("result") == "ok"
        assert any(record.get("attachments") for record in recalled["memories"])
        reflected = json.loads(
            provider.handle_tool_call(
                "better_hindsight_reflect",
                {"query": "What is the Synthetic Northstar attachment guide?"},
            )
        )
        assert reflected.get("result") == "ok"
        assert "RECALLED_MEMORY_EVIDENCE_BEGIN" in reflected["context"]
        reflection_records = [
            json.loads(line) for line in reflected["context"].splitlines() if line.startswith("{")
        ]
        reflection_attachments = [
            item
            for record in reflection_records
            for item in attachment_descriptors(record.get("attachments"), bank_id=inputs.bank_id)
        ]
        assert reflection_attachments, "live reflection lost attachment provenance"
        assert {item["hash"] for item in reflection_attachments} <= {
            hashlib.sha256(png).hexdigest(),
            hashlib.sha256(file_bytes).hexdigest(),
        }, "reflection attachment provenance did not match the admitted fixture"
    finally:
        if manager is not None and provider is not None:
            _stop_manager(manager, provider)
        if barrier is not None:
            barrier.release()


def _run_live_child() -> int:
    inputs = DevelopmentInputs(
        api_url=os.environ["BETTER_HINDSIGHT_CHILD_API_URL"],
        api_key=os.environ["HINDSIGHT_API_KEY"],
        expected_version=os.environ["BETTER_HINDSIGHT_CHILD_EXPECTED_VERSION"],
        hermes_python=Path(os.environ["BETTER_HINDSIGHT_CHILD_HERMES_PYTHON"]),
        allowed_endpoints=(),
        bank_id=os.environ["BETTER_HINDSIGHT_CHILD_BANK_ID"],
        ownership_name=os.environ["BETTER_HINDSIGHT_CHILD_OWNERSHIP_NAME"],
    )
    manager: Any | None = None
    provider: Any | None = None
    barrier: ProfileLockOwner | None = None
    try:
        home, config = _prepare_home(inputs)
        _assert_live_error_mapping(config)
        if inputs.expected_version in MENTAL_MODEL_API_VERSIONS:
            _assert_live_tokenizer_boundary(inputs, config)
        expected_count = _expected_segment_count((_SHORT_TURN, _LONG_TURN))
        repeated_short_count = _expected_segment_count((_SHORT_TURN,))

        barrier = _acquire_sender_barrier(config)
        manager, provider = _start_manager(home)
        _sync_turn(manager, _SHORT_TURN)
        _sync_turn(manager, _LONG_TURN)
        pending = _wait_for_rows(config, lambda rows: len(rows) == expected_count)
        if any(row.state != "pending" for row in pending):
            raise AssertionError("retained rows were not durably pending")
        expected = _segments_from_rows(pending)
        _stop_manager(manager, provider)
        manager = None
        provider = None
        barrier.release()
        barrier = None

        manager, provider = _start_manager(home)
        _wait_for_rows(config, lambda rows: not rows)
        documents = _remote_documents(inputs, expected)
        _assert_long_source_reconstructs(expected, documents)
        _wait_for_useful_recall(provider)

        _sync_turn(manager, _SHORT_TURN)
        _wait_for_rows(config, lambda rows: not rows)
        replayed = _remote_documents(inputs, None)
        if not set(documents) < set(replayed):
            raise AssertionError("repeated completed turn did not create distinct documents")
        if len(replayed) != len(documents) + repeated_short_count:
            raise AssertionError("repeated completed turn created an unexpected document count")

        _assert_live_mission_round_trip(config)
        if inputs.expected_version in MENTAL_MODEL_API_VERSIONS:
            _assert_live_reflect(config)
            reflected = _remote_documents(inputs, None)
            if {key: value.get("original_text") for key, value in reflected.items()} != {
                key: value.get("original_text") for key, value in replayed.items()
            }:
                raise AssertionError("reflection changed retained document identities or text")
            # Pilot is deliberately bank-wide. Restart the isolated provider with explicit
            # unscoped policy only after the scoped recall/reflection proof has finished.
            _stop_manager(manager, provider)
            manager = provider = None
            pilot_document = _profile_document(inputs)
            pilot_document["recall"] = {"enabled": False}
            pilot_document["retain"] = {"enabled": False}
            pilot_document["mental_models"] = {
                "enabled": True,
                "create_enabled": True,
                "timeout_seconds": 30.0,
            }
            (home / "better_hindsight" / "config.json").write_text(
                json.dumps(pilot_document), encoding="utf-8"
            )
            if inputs.expected_version in MULTIMODAL_AND_SUMMARY_API_VERSIONS:
                pilot_document["mental_models"].update(refresh_enabled=True, pages_enabled=True)
                (home / "better_hindsight" / "config.json").write_text(
                    json.dumps(pilot_document), encoding="utf-8"
                )
            manager, provider = _start_manager(home)
            _assert_live_mental_models(provider)
            if inputs.expected_version in MULTIMODAL_AND_SUMMARY_API_VERSIONS:
                _assert_live_summary_maintenance(home, provider)
        if inputs.expected_version in MULTIMODAL_AND_SUMMARY_API_VERSIONS:
            _stop_manager(manager, provider)
            manager = provider = None
            _assert_live_multimodal(inputs, home)
        result = {
            "documents": len(documents),
            "segments": len(expected),
            "status": "ok",
            "version": inputs.expected_version,
        }
        if inputs.expected_version in MENTAL_MODEL_API_VERSIONS:
            result.update(
                tokenizer_boundary="verified", reflect_adapter="verified", mental_models="verified"
            )
        if inputs.expected_version in MULTIMODAL_AND_SUMMARY_API_VERSIONS:
            result["summary_maintenance"] = "verified"
            result["multimodal"] = "verified"
        print(json.dumps(result, sort_keys=True))
        return 0
    except BaseException as exception:
        # Identify the failing gate without exposing exception messages or response data.
        site = traceback.extract_tb(exception.__traceback__)[-1]
        print(
            json.dumps(
                {
                    "failure": type(exception).__name__,
                    "failure_function": site.name,
                    "failure_line": site.lineno,
                    "status": "failed",
                    **outbox_failure_details(exception),
                },
                sort_keys=True,
            )
        )
        return 2
    finally:
        if manager is not None and provider is not None:
            _stop_manager(manager, provider)
        if barrier is not None:
            barrier.release()


def _child_environment(inputs: DevelopmentInputs, home: Path) -> dict[str, str]:
    inherited_names = ("LANG", "LC_ALL", "PATH", "TZ")
    environment = {name: os.environ[name] for name in inherited_names if name in os.environ}
    environment.update(
        {
            "HERMES_HOME": os.fspath(home),
            "HINDSIGHT_API_KEY": inputs.api_key,
            "NO_PROXY": "*",
            "BETTER_HINDSIGHT_CHILD_API_URL": inputs.api_url,
            "BETTER_HINDSIGHT_CHILD_BANK_ID": inputs.bank_id,
            "BETTER_HINDSIGHT_CHILD_EXPECTED_VERSION": inputs.expected_version,
            "BETTER_HINDSIGHT_CHILD_HERMES_PYTHON": os.fspath(inputs.hermes_python),
            "BETTER_HINDSIGHT_CHILD_OWNERSHIP_NAME": inputs.ownership_name,
            "PYTHONDONTWRITEBYTECODE": "1",
            "no_proxy": "*",
        }
    )
    return environment


def test_live_proof_is_explicitly_opt_in() -> None:
    assert _development_inputs({}) is None
    with pytest.raises(RuntimeError, match="REQUIRE_LIVE_PROOF"):
        _development_inputs({"BETTER_HINDSIGHT_ALLOW_DEV_WRITES": "1"})


@pytest.mark.parametrize(
    "expected_version",
    [
        "0.8.5",
        "0.9.1",
        "0.9.2",
        "0.10.0",
        "0.10.2",
        "1.0.0",
        "1.1.0",
        "1.2.0",
        "1.2.1",
        "1.2.2",
        "1.2.3",
        "1.3.0",
    ],
)
def test_live_proof_preserves_selected_interpreter_symlink(
    tmp_path: Path, expected_version: str
) -> None:
    base_python = tmp_path / "base-python"
    base_python.write_text("#!/bin/sh\n", encoding="utf-8")
    base_python.chmod(0o700)
    selected_python = tmp_path / "current" / "bin" / "python"
    selected_python.parent.mkdir(parents=True)
    selected_python.symlink_to(base_python)

    inputs = _development_inputs(
        {
            "BETTER_HINDSIGHT_REQUIRE_LIVE_PROOF": "1",
            "BETTER_HINDSIGHT_ALLOW_DEV_WRITES": "1",
            "BETTER_HINDSIGHT_DEV_API_URL": "http://127.0.0.1:8888",
            "BETTER_HINDSIGHT_DEV_API_KEY": "synthetic-live-key",
            "BETTER_HINDSIGHT_DEV_EXPECTED_VERSION": expected_version,
            "BETTER_HINDSIGHT_DEV_HERMES_PYTHON": os.fspath(selected_python),
        }
    )

    assert inputs is not None
    assert inputs.hermes_python == selected_python.absolute()
    assert inputs.expected_version == expected_version


@pytest.mark.parametrize(
    "version",
    [
        "1.0.1",
        "1.1.1",
        "1.1.0rc1",
        "v1.1.0",
        "1.2.4",
        "1.3.1",
        "1.3.0rc1",
        "v1.3.0",
        "1.0.0rc1",
        "v1.0.0",
        "0.9.3",
        "0.10.1",
        "0.10.3",
        "0.10.2rc1",
        "v0.10.2",
        "0.10.0rc1",
        "0.11.0",
        "v0.10.0",
    ],
)
def test_live_proof_rejects_unsupported_version_before_interpreter_or_network(version: str) -> None:
    with pytest.raises(RuntimeError, match="version is unsupported"):
        _development_inputs(
            {
                "BETTER_HINDSIGHT_REQUIRE_LIVE_PROOF": "1",
                "BETTER_HINDSIGHT_ALLOW_DEV_WRITES": "1",
                "BETTER_HINDSIGHT_DEV_API_URL": "http://127.0.0.1:9",
                "BETTER_HINDSIGHT_DEV_API_KEY": "synthetic-live-key",
                "BETTER_HINDSIGHT_DEV_EXPECTED_VERSION": version,
                "BETTER_HINDSIGHT_DEV_HERMES_PYTHON": "/nonexistent/python",
            }
        )


def test_child_environment_does_not_forward_unrelated_credentials(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "unrelated-secret")
    monkeypatch.setenv("HINDSIGHT_API_KEY", "unrelated-hindsight-key")
    monkeypatch.setenv("PATH", "/synthetic/bin")
    inputs = DevelopmentInputs(
        api_url="http://127.0.0.1:8888",
        api_key="synthetic-live-key",
        expected_version="0.9.1",
        hermes_python=Path("/synthetic/hermes/python"),
        allowed_endpoints=(),
        bank_id="better-hindsight-live-synthetic",
        ownership_name="Better Hindsight live test synthetic",
    )

    environment = _child_environment(inputs, tmp_path / "hermes-home")

    assert "AWS_SECRET_ACCESS_KEY" not in environment
    assert environment["HINDSIGHT_API_KEY"] == inputs.api_key
    assert environment["PATH"] == "/synthetic/bin"
    assert environment["NO_PROXY"] == environment["no_proxy"] == "*"


def test_live_smoke_attempts_cleanup_when_create_result_is_uncertain(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs = DevelopmentInputs(
        api_url="http://127.0.0.1:8888",
        api_key="synthetic-live-key",
        expected_version="0.9.1",
        hermes_python=Path("/synthetic/hermes/python"),
        allowed_endpoints=(),
        bank_id="better-hindsight-live-synthetic",
        ownership_name="Better Hindsight live test synthetic",
    )
    cleanup_calls: list[DevelopmentInputs] = []

    def uncertain_create(_inputs: DevelopmentInputs) -> None:
        raise RuntimeError("create result uncertain")

    current_module = sys.modules[__name__]
    monkeypatch.setattr(current_module, "_development_inputs", lambda _environ: inputs)
    monkeypatch.setattr(current_module, "_with_disposable_bank", lambda _inputs: inputs)
    monkeypatch.setattr(current_module, "_create_disposable_bank", uncertain_create)
    monkeypatch.setattr(current_module, "_delete_disposable_bank", cleanup_calls.append)

    with pytest.raises(RuntimeError, match="create result uncertain"):
        test_isolated_hindsight_smoke(tmp_path)
    assert cleanup_calls == [inputs]


@pytest.mark.isolated_hindsight_live
def test_isolated_hindsight_smoke(tmp_path: Path) -> None:
    base_inputs = _development_inputs(os.environ)
    if base_inputs is None:
        pytest.skip("isolated Hindsight live proof was not requested")
    inputs = _with_disposable_bank(base_inputs)

    try:
        _create_disposable_bank(inputs)
        completed = subprocess.run(
            [
                os.fspath(inputs.hermes_python),
                "-c",
                _LIVE_CHILD_SCRIPT,
            ],
            cwd=ROOT,
            env=_child_environment(inputs, tmp_path / "hermes-home"),
            check=False,
            capture_output=True,
            text=True,
            timeout=_CHILD_TIMEOUT_SECONDS,
        )
        if inputs.api_key in completed.stdout or inputs.api_key in completed.stderr:
            raise AssertionError("live child exposed its API credential")
        try:
            payload = json.loads(completed.stdout.strip().splitlines()[-1])
        except (IndexError, json.JSONDecodeError):
            diagnostic = completed.stderr.replace(inputs.api_key, "[REDACTED]").strip()
            raise AssertionError(
                "live child returned no structured result "
                f"(exit={completed.returncode}, stderr={diagnostic[-2000:]!r})"
            ) from None
        assert completed.returncode == 0, payload
        assert payload["status"] == "ok"
        assert payload["version"] == inputs.expected_version
        assert payload["documents"] == payload["segments"]
        if inputs.expected_version in MENTAL_MODEL_API_VERSIONS:
            assert payload["tokenizer_boundary"] == "verified"
            assert payload["reflect_adapter"] == "verified"
            assert payload["mental_models"] == "verified"
        if inputs.expected_version in MULTIMODAL_AND_SUMMARY_API_VERSIONS:
            assert payload["summary_maintenance"] == "verified"
            assert payload["multimodal"] == "verified"
    finally:
        _delete_disposable_bank(inputs)
