"""Hermes ``MemoryProvider`` for bounded recall/reflection and local turn admission."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal, cast

from agent.memory_provider import MemoryProvider, RecallStatus

from . import PROVIDER_ID
from .client import HindsightClientError, ReflectResponse, recall_request_parameters
from .client import is_available as is_hindsight_available
from .config import BetterHindsightConfig, load_config
from .diagnostics import enqueue_recall_capture, initialize_recall_capture
from .evaluation import EvaluationCapture
from .formatting import (
    RECALL_TRUST_LABEL,
    SYSTEM_PROMPT_BLOCK,
    format_recall_context_with_selected_results_and_provenance,
    format_reflection_context,
    project_query,
)
from .management import status
from .notifications import completed_notification_kind
from .outbox import AdmissionStatus
from .plan_mailbox import InMemoryPlanMailbox, PlanMailboxError
from .runtime import (
    AsyncCallTimeoutError,
    ProcessRuntimeHandle,
    RuntimeConfigurationConflict,
    acquire_process_runtime,
)
from .telemetry import elapsed_milliseconds, emit_event

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT_SECTION_LOCK = threading.Lock()
_NOTICE_SLOT = threading.Lock()
_system_prompt_section_registration: object | None = None

CONFIG_INACTIVE_DIAGNOSTIC = "Better Hindsight is inactive: configuration could not be loaded."
AUTHORIZATION_INACTIVE_DIAGNOSTIC = "Better Hindsight is inactive: this handle is not authorized."
RUNTIME_INACTIVE_DIAGNOSTIC = (
    "Better Hindsight is inactive: runtime unavailable; restart may be required."
)
RECALL_FAILED_DIAGNOSTIC = "Better Hindsight recall failed open."
REFLECTION_FAILED_DIAGNOSTIC = "Better Hindsight reflection failed."
RETENTION_ADMISSION_REJECTED_DIAGNOSTIC = "Better Hindsight local retention admission was rejected."
_RECALL_TOOL_NAME = "better_hindsight_recall"
_RECALL_TOOL_INVALID_QUERY = "Better Hindsight recall requires one non-empty text query."
_RECALL_TOOL_UNAVAILABLE = "Better Hindsight recall is unavailable."

_REFLECT_TOOL_NAME = "better_hindsight_reflect"
_REFLECT_TOOL_INVALID_QUERY = "Better Hindsight reflection requires one non-empty text query."
_REFLECT_TOOL_UNAVAILABLE = "Better Hindsight reflection is unavailable."

_RETAIN_TOOL_NAME = "better_hindsight_retain"
_RETAIN_TOOL_INVALID_CONTENT = (
    "Better Hindsight retention requires non-empty text content and an optional non-empty text "
    "context."
)
_RETAIN_TOOL_UNAVAILABLE = "Better Hindsight retention is unavailable for this handle."
_RETAIN_TOOL_REJECTED = "Better Hindsight retention was not admitted."
_RETAIN_TOOL_MAX_CONTENT_CHARS = 8192
_RETAIN_TOOL_MAX_CONTEXT_CHARS = 256
_RETAIN_TOOL_MAX_SEGMENTS = 2000
_RETAIN_TOOL_SESSION_ID = "better-hindsight-model-retain-v1"
_RETAIN_TOOL_SOURCE_MARKER = (
    "This is an agent-selected durable memory record, not a direct user quotation."
)
_STATUS_TOOL_NAME = "better_hindsight_status"
_STATUS_TOOL_INVALID_ARGUMENTS = "Better Hindsight status does not accept arguments."
_STATUS_TOOL_UNAVAILABLE = "Better Hindsight status is unavailable for this handle."
_MAX_PENDING_SESSION_SWITCHES = 32
_MAX_SEEN_SESSION_IDS = 128

_UNKNOWN_TOOL = "Unknown Better Hindsight tool."


def _ensure_system_prompt_section(
    registrar: Callable[[], object | None],
) -> bool:
    """Register one live process-global trust policy section."""

    global _system_prompt_section_registration
    with _SYSTEM_PROMPT_SECTION_LOCK:
        registration = _system_prompt_section_registration
        if registration is not None and getattr(registration, "active", True) is not False:
            return True
        registration = registrar()
        if registration is None:
            return False
        _system_prompt_section_registration = registration
        return True


class BetterHindsightMemoryProvider(MemoryProvider):  # type: ignore[misc]
    """A lightweight authorized handle over the shared process runtime."""

    __slots__ = (
        "_config",
        "_discovery",
        "_legacy_system_prompt_block",
        "_last_recall_count",
        "_notice_callback",
        "_recall_failures",
        "_plan_mailbox",
        "_plan_mailbox_activation",
        "_pending_session_switches",
        "_recall_enabled",
        "_reflect_enabled",
        "_mental_models_enabled",
        "_retain_enabled",
        "_runtime",
        "_session_id",
        "_session_lock",
        "_seen_session_ids",
        "_system_prompt_section_registrar",
    )

    def __init__(
        self,
        *,
        system_prompt_section_registrar: Callable[[], object | None] | None = None,
    ) -> None:
        self._config: BetterHindsightConfig | None = None
        self._discovery = True
        self._legacy_system_prompt_block = True
        self._last_recall_count = 0
        self._notice_callback: Callable[[object], object] | None = None
        self._recall_failures = 0
        self._plan_mailbox: InMemoryPlanMailbox | None = None
        self._plan_mailbox_activation: str | None = None
        self._pending_session_switches: dict[str, tuple[str, bool, bool]] = {}
        self._recall_enabled = False
        self._reflect_enabled = False
        self._mental_models_enabled = False
        self._retain_enabled = False
        self._runtime: ProcessRuntimeHandle | None = None
        self._session_id = ""
        self._session_lock = threading.RLock()
        self._seen_session_ids: dict[str, None] = {}
        self._system_prompt_section_registrar = system_prompt_section_registrar

    @property
    def name(self) -> str:
        """Return the distinct provider identity used for configuration rollback."""

        return PROVIDER_ID

    def is_available(self) -> bool:
        """Check only local runtime dependencies; never read config or contact a service."""

        return is_hindsight_available()

    @property
    def _can_read(self) -> bool:
        return self._recall_enabled or self._reflect_enabled or self._mental_models_enabled

    def system_prompt_block(self) -> str:
        """Return the policy only when the host lacks plugin prompt sections."""

        if self._legacy_system_prompt_block and (self._discovery or self._can_read):
            return SYSTEM_PROMPT_BLOCK
        return ""

    def initialize(self, session_id: str, **kwargs: object) -> None:
        """Initialize this provider atomically with session callbacks."""

        with self._session_lock:
            self._initialize_locked(session_id, **kwargs)

    def _initialize_locked(self, session_id: str, **kwargs: object) -> None:
        """Authorize one handle, then acquire the shared local process runtime.

        Initialization first becomes inactive. Configuration and authorization failures are fixed,
        sanitized fail-open states. No server version, bank profile, bank configuration, or recall
        request is made here.
        """

        self._deactivate()
        with self._session_lock:
            self._session_id = session_id if isinstance(session_id, str) else ""
            self._pending_session_switches.clear()
            self._seen_session_ids = {self._session_id: None} if self._session_id else {}

        hermes_home = kwargs.get("hermes_home")
        if not isinstance(hermes_home, (str, Path)) or not str(hermes_home):
            logger.warning(CONFIG_INACTIVE_DIAGNOSTIC)
            return
        try:
            config = load_config(hermes_home)
        except Exception:
            logger.warning(CONFIG_INACTIVE_DIAGNOSTIC)
            return

        platform = _optional_string(kwargs.get("platform"))
        agent_context = _optional_string(kwargs.get("agent_context"))
        if platform == "cli":
            authorization = config.authorize_cli(agent_context=agent_context)
        else:
            authorization = config.authorize_gateway(
                platform=platform,
                user_id=_optional_string(kwargs.get("user_id")),
                user_id_alt=_optional_string(kwargs.get("user_id_alt")),
                agent_context=agent_context,
            )
        planner_will_activate = bool(self._session_id) and (
            authorization.recall_enabled and config.planner.mode != "off"
        )
        if not authorization.memory_enabled:
            logger.debug(AUTHORIZATION_INACTIVE_DIAGNOSTIC)
            return

        try:
            runtime = acquire_process_runtime(config)
        except RuntimeConfigurationConflict:
            logger.warning(RUNTIME_INACTIVE_DIAGNOSTIC)
            return
        except Exception:
            logger.warning(RUNTIME_INACTIVE_DIAGNOSTIC)
            return

        try:
            initialize_recall_capture(config)
        except Exception:
            emit_event(
                logger,
                "better_hindsight.recall_diagnostic",
                outcome="write_failed",
            )

        self._config = config
        self._recall_enabled = authorization.recall_enabled
        notice = kwargs.get("notice_callback")
        if self._recall_enabled and callable(notice):
            self._notice_callback = notice
        self._reflect_enabled = authorization.reflect_enabled
        self._mental_models_enabled = authorization.mental_models_enabled
        self._retain_enabled = authorization.retain_enabled
        self._runtime = runtime
        if planner_will_activate:
            try:
                mailbox = InMemoryPlanMailbox(Path(hermes_home))
                activation = mailbox.activate(session_id=self._session_id)
                self._plan_mailbox = mailbox
                self._plan_mailbox_activation = activation
            except PlanMailboxError:
                emit_event(
                    logger,
                    "better_hindsight.recall_plan_mailbox",
                    outcome="activation_failed",
                )
        registrar = self._system_prompt_section_registrar
        if self._can_read and registrar is not None:
            self._system_prompt_section_registrar = None
            try:
                if _ensure_system_prompt_section(registrar):
                    self._legacy_system_prompt_block = False
            except Exception:
                logger.warning("Better Hindsight trust policy registration failed.")

    def on_session_switch(
        self,
        new_session_id: str,
        *,
        parent_session_id: str = "",
        reset: bool = False,
        rewound: bool = False,
        **kwargs: object,
    ) -> None:
        """Serialize provider identity and mailbox activation rebinding."""

        with self._session_lock:
            if self._config is None and self._runtime is None:
                return
            parent = parent_session_id if isinstance(parent_session_id, str) else ""
            applied = self._on_session_switch_locked(
                new_session_id,
                parent_session_id=parent,
                reset=reset,
                rewound=rewound,
                **kwargs,
            )
            if applied:
                self._remember_session_id_locked(new_session_id)
                self._drain_session_switches_locked()
            elif parent and parent not in self._seen_session_ids:
                self._pending_session_switches[parent] = (new_session_id, reset, rewound)
                while len(self._pending_session_switches) > _MAX_PENDING_SESSION_SWITCHES:
                    oldest_parent = next(iter(self._pending_session_switches))
                    del self._pending_session_switches[oldest_parent]

    def _on_session_switch_locked(
        self,
        new_session_id: str,
        *,
        parent_session_id: str = "",
        reset: bool = False,
        rewound: bool = False,
        **kwargs: object,
    ) -> bool:
        """Rebind planner correlation whenever Hermes rotates the live session."""

        del kwargs
        if not isinstance(new_session_id, str) or not new_session_id:
            return False
        parent = parent_session_id if isinstance(parent_session_id, str) else ""
        old_session_id = self._session_id
        mailbox = self._plan_mailbox
        activation = self._plan_mailbox_activation
        if new_session_id == old_session_id:
            if reset:
                self._recall_failures = 0
            if (reset or rewound) and mailbox is not None:
                try:
                    mailbox.clear_session_plans(session_id=new_session_id)
                except PlanMailboxError:
                    logger.warning("Better Hindsight recall planner mailbox rewind cleanup failed.")
            return True

        accepted = not parent or old_session_id == parent
        if mailbox is not None and activation is not None:
            try:
                accepted = mailbox.rebind(
                    token=activation,
                    new_session_id=new_session_id,
                    expected_parent_session_id=parent,
                )
            except PlanMailboxError:
                logger.warning("Better Hindsight recall planner mailbox session rebind failed.")
                self._plan_mailbox = None
                self._plan_mailbox_activation = None
        if accepted:
            self._session_id = new_session_id
            self._recall_failures = 0
        return accepted

    def _drain_session_switches_locked(self) -> None:
        """Apply queued descendants after their parent transition arrives."""

        while True:
            parent = self._session_id
            pending = self._pending_session_switches.pop(parent, None)
            if pending is None:
                break
            new_session_id, reset, rewound = pending
            if not self._on_session_switch_locked(
                new_session_id,
                parent_session_id=parent,
                reset=reset,
                rewound=rewound,
            ):
                break
            self._remember_session_id_locked(new_session_id)
        stale = [
            parent
            for parent in self._pending_session_switches
            if parent in self._seen_session_ids and parent != self._session_id
        ]
        for parent in stale:
            del self._pending_session_switches[parent]

    def _remember_session_id_locked(self, session_id: str) -> None:
        """Retain bounded stale-parent evidence for callback ordering."""

        self._seen_session_ids.pop(session_id, None)
        self._seen_session_ids[session_id] = None
        while len(self._seen_session_ids) > _MAX_SEEN_SESSION_IDS:
            oldest_session_id = next(iter(self._seen_session_ids))
            del self._seen_session_ids[oldest_session_id]

    def prefetch(self, query: str, *, session_id: str = "") -> str:
        """Recall exactly the current projected query under the configured total deadline."""

        self._last_recall_count = 0
        config = self._config
        if not self._recall_enabled or config is None or self._runtime is None:
            return ""
        if not isinstance(query, str) or not query:
            return ""

        started_at = time.monotonic()
        deadline = started_at + config.recall.timeout_seconds
        active_session = session_id or self._session_id
        effective_query = query
        capture: EvaluationCapture | None = None

        def on_evaluation(identifier: str) -> None:
            nonlocal capture
            capture = EvaluationCapture(config, identifier)

        mailbox = self._plan_mailbox
        oversized = len(query) > config.planner.history_max_chars
        if mailbox is not None and (oversized or query.strip()):
            try:
                if oversized:
                    plan = mailbox.consume_notification(
                        source_query=query, session_id=active_session
                    )
                else:
                    plan = mailbox.consume(
                        source_query=query,
                        session_id=active_session,
                        on_evaluation=on_evaluation,
                    )
            except PlanMailboxError:
                plan = None
                emit_event(
                    logger,
                    "better_hindsight.recall_plan_mailbox",
                    outcome="consume_failed",
                )
            if time.monotonic() >= deadline:
                if capture is not None:
                    capture.stage(
                        "retrieval", original_query=query, effective_query=None, outcome="timeout"
                    )
                return ""
            if plan is not None and plan.mode == config.planner.mode:
                emit_event(
                    logger,
                    "better_hindsight.recall_plan",
                    action=plan.action,
                    mode=plan.mode,
                    outcome="consumed",
                )
                if plan.mode == "active" and plan.action in {"skip", "reuse"}:
                    if capture is not None:
                        capture.stage(
                            "retrieval",
                            original_query=query,
                            effective_query=None,
                            outcome=plan.action,
                            result_count=0,
                            formatted_bytes=0,
                        )
                    return ""
                if (
                    plan.mode == "active"
                    and plan.action == "recall"
                    and plan.rewritten_query is not None
                ):
                    effective_query = plan.rewritten_query

        try:
            projected = project_query(
                effective_query,
                max_chars=config.recall.input_max_chars,
                max_tokens=config.recall.input_max_tokens,
            )
            if not projected.strip():
                if capture is not None:
                    capture.stage(
                        "retrieval",
                        original_query=query,
                        effective_query=projected,
                        outcome="empty_query",
                    )
                return ""
        except Exception:
            if capture is not None:
                capture.stage(
                    "retrieval",
                    original_query=query,
                    effective_query=None,
                    outcome="projection_error",
                )
            logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return ""
        if time.monotonic() >= deadline:
            if capture is not None:
                capture.stage(
                    "retrieval", original_query=query, effective_query=projected, outcome="timeout"
                )
            logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return ""
        recalled = self._recall_projected(
            projected,
            deadline=deadline,
            started_at=started_at,
            source="automatic",
            evaluation=capture,
            original_query=query,
        )
        self._track_automatic_recall(config, active_session, failed=recalled is None)
        if recalled is None:
            return ""
        context, records = recalled
        self._last_recall_count = len(records)
        return context

    def _track_automatic_recall(
        self, config: BetterHindsightConfig, session: str, *, failed: bool
    ) -> None:
        """Warn on the second consecutive failed retrieval, never on a planner skip."""

        with self._session_lock:
            callback = self._notice_callback
            if callback is None or config is not self._config or session != self._session_id:
                return
            self._recall_failures = self._recall_failures + 1 if failed else 0
            if self._recall_failures != 2:
                return
        # A stalled driver can occupy one slot, never the prefetch worker or a queue.
        if not _NOTICE_SLOT.acquire(blocking=False):
            return

        def deliver() -> None:
            try:
                from agent.credits_tracker import AgentNotice

                with self._session_lock:
                    if config is not self._config or session != self._session_id:
                        return
                callback(
                    AgentNotice(
                        text="Better Hindsight recall failed. Continuing without new memories.",
                        level="warn",
                        kind="ttl",
                        ttl_ms=10000,
                        key="better_hindsight.recall_unavailable",
                    )
                )
            except Exception:
                logger.debug("Better Hindsight could not emit a recall notice.")
            finally:
                _NOTICE_SLOT.release()

        try:
            threading.Thread(target=deliver, name="better-hindsight-notice", daemon=True).start()
        except Exception:
            _NOTICE_SLOT.release()
            logger.debug("Better Hindsight could not emit a recall notice.")

    def recall_status(self) -> RecallStatus | None:
        """Describe only the memories injected by the latest automatic prefetch."""

        if self._last_recall_count <= 0:
            return None
        return RecallStatus(
            provider_label="Better Hindsight",
            count=self._last_recall_count,
            glyph="👁️",
        )

    def queue_prefetch(self, query: str, *, session_id: str = "") -> None:
        """Remain inert so recall always uses the current query."""

        return None

    def sync_turn(
        self,
        user_content: str,
        assistant_content: str,
        *,
        session_id: str = "",
        messages: list[dict[str, Any]] | None = None,
    ) -> None:
        """Attempt short local admission from the Hermes background executor.

        Local durability begins only after this callback's complete SQLite transaction commits.
        Callbacks cancelled, never run, or lost before that commit remain outside the guarantee.
        ``messages`` is inspected for typed provenance only, never retained.
        """

        config = self._config
        runtime = self._runtime
        if not self._retain_enabled or config is None or runtime is None:
            return
        if (
            not isinstance(user_content, str)
            or not user_content.strip()
            or not isinstance(assistant_content, str)
            or not assistant_content.strip()
        ):
            return

        kind = completed_notification_kind(user_content, assistant_content, messages)
        if kind is not None:
            emit_event(
                logger,
                "better_hindsight.admission",
                duplicate_count=0,
                inserted_count=0,
                outcome="notification_excluded",
                notification_kind=kind,
            )
            return
        try:
            result = runtime.admit_turn(
                session_id=session_id,
                user_content=user_content,
                assistant_content=assistant_content,
                segment_count_limit=config.outbox.max_pending_rows,
            )
            emit_event(
                logger,
                "better_hindsight.admission",
                duplicate_count=result.duplicate_count,
                inserted_count=result.inserted_count,
                outcome=result.status.value,
            )
            if result.accepted:
                return
        except Exception:
            emit_event(
                logger,
                "better_hindsight.admission",
                duplicate_count=0,
                inserted_count=0,
                outcome="local_failure",
            )
        logger.warning(RETENTION_ADMISSION_REJECTED_DIAGNOSTIC)

    def get_tool_schemas(self) -> list[dict[str, Any]]:
        """Register all routes before initialization; advertise only usable tools afterward."""

        from .mental_models import tool_schema

        with self._session_lock:
            schemas = []
            if self._discovery or self._recall_enabled:
                schemas.append(_recall_tool_schema())
            if self._discovery or self._reflect_enabled:
                schemas.append(_reflect_tool_schema())
            if self._discovery or self._retain_enabled:
                schemas.append(_retain_tool_schema())
            if self._discovery or self._runtime is not None:
                schemas.append(_status_tool_schema())
            if self._discovery or self._mental_models_enabled:
                schemas.append(tool_schema())
            return schemas

    def handle_tool_call(
        self,
        tool_name: str,
        args: dict[str, Any],
        **kwargs: object,
    ) -> str:
        """Dispatch model tools through the authorized provider handle."""

        del kwargs
        if tool_name == "better_hindsight_mental_models":
            return self._handle_mental_models_tool(args)
        if tool_name == _RECALL_TOOL_NAME:
            return self._handle_recall_tool(args)
        if tool_name == _REFLECT_TOOL_NAME:
            return self._handle_reflect_tool(args)
        if tool_name == _RETAIN_TOOL_NAME:
            return self._handle_retain_tool(args)
        if tool_name == _STATUS_TOOL_NAME:
            return self._handle_status_tool(args)
        return _tool_json(error=_UNKNOWN_TOOL)

    def _handle_mental_models_tool(self, args: dict[str, Any]) -> str:
        from .mental_models import INVALID, UNAVAILABLE, render, stable_id, validate_args
        from .redaction import redact_sensitive_text

        config, runtime = self._config, self._runtime
        if not self._mental_models_enabled or config is None or runtime is None:
            return UNAVAILABLE
        try:
            validate_args(args)
        except Exception:
            return INVALID
        if args["action"] == "create" and not config.mental_models.create_enabled:
            return UNAVAILABLE
        if args["action"] == "refresh" and not config.mental_models.refresh_enabled:
            return UNAVAILABLE
        if args["action"].startswith("page_") and not config.mental_models.pages_enabled:
            return UNAVAILABLE
        try:
            return runtime.mental_models(args, timeout=config.mental_models.timeout_seconds)
        except Exception as error:
            if isinstance(error, HindsightClientError) and error.status in {422, 429}:
                return UNAVAILABLE
            if args["action"] == "create":
                return render(
                    {
                        "result": "unconfirmed",
                        "id": stable_id(config, redact_sensitive_text(args["source_query"])),
                        "verification": "No retry. Reconcile this ID before claiming creation.",
                    }
                )
            return UNAVAILABLE

    def _handle_recall_tool(self, args: dict[str, Any]) -> str:
        if not isinstance(args, dict) or set(args) != {"query"}:
            return _tool_json(error=_RECALL_TOOL_INVALID_QUERY)
        query = args["query"]
        if not isinstance(query, str) or not query.strip():
            return _tool_json(error=_RECALL_TOOL_INVALID_QUERY)

        config = self._config
        if not self._recall_enabled or config is None or self._runtime is None:
            return _tool_json(error=_RECALL_TOOL_UNAVAILABLE)
        started_at = time.monotonic()
        deadline = started_at + config.recall.timeout_seconds
        try:
            projected = project_query(
                query,
                max_chars=config.recall.input_max_chars,
                max_tokens=config.recall.input_max_tokens,
            )
        except Exception:
            return _tool_json(error=_RECALL_TOOL_INVALID_QUERY)
        if not projected.strip():
            return _tool_json(error=_RECALL_TOOL_INVALID_QUERY)
        if time.monotonic() >= deadline:
            return _tool_json(error=_RECALL_TOOL_UNAVAILABLE)

        recalled = self._recall_projected(
            projected,
            deadline=deadline,
            started_at=started_at,
            source="tool",
        )
        if recalled is None:
            return _tool_json(error=_RECALL_TOOL_UNAVAILABLE)
        _context, records = recalled
        return _tool_json(
            memories=records,
            result="ok" if records else "empty",
            trust=RECALL_TRUST_LABEL,
        )

    def _handle_reflect_tool(self, args: dict[str, Any]) -> str:
        if not isinstance(args, dict) or set(args) != {"query"}:
            return _tool_json(error=_REFLECT_TOOL_INVALID_QUERY)
        query = args["query"]
        if not isinstance(query, str) or not query.strip():
            return _tool_json(error=_REFLECT_TOOL_INVALID_QUERY)

        config = self._config
        runtime = self._runtime
        if not self._reflect_enabled or config is None or runtime is None:
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)

        started_at = time.monotonic()
        deadline = started_at + config.reflect.timeout_seconds

        def record(outcome: str, *, reason: str | None = None, output_bytes: int = 0) -> None:
            fields: dict[str, object] = {
                "elapsed_ms": elapsed_milliseconds(started_at, time.monotonic()),
                "outcome": outcome,
                "output_bytes": max(0, output_bytes),
            }
            if reason is not None:
                fields["reason"] = reason
            emit_event(logger, "better_hindsight.reflect", **fields)

        try:
            projected = project_query(
                query,
                max_chars=config.reflect.input_max_chars,
                max_tokens=config.reflect.input_max_tokens,
            )
        except Exception:
            return _tool_json(error=_REFLECT_TOOL_INVALID_QUERY)
        if not projected.strip():
            return _tool_json(error=_REFLECT_TOOL_INVALID_QUERY)

        remaining = deadline - time.monotonic()
        if remaining <= 0.0:
            record("timeout")
            logger.warning(REFLECTION_FAILED_DIAGNOSTIC)
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)
        try:
            response = runtime.reflect(projected, timeout=remaining)
        except AsyncCallTimeoutError:
            record("timeout")
            logger.warning(REFLECTION_FAILED_DIAGNOSTIC)
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)
        except HindsightClientError as error:
            record("client_error", reason=error.reason)
            logger.warning(REFLECTION_FAILED_DIAGNOSTIC)
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)
        except Exception:
            record("client_error")
            logger.warning(REFLECTION_FAILED_DIAGNOSTIC)
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)

        if type(response) is not ReflectResponse:
            record("response_invalid")
            logger.warning(REFLECTION_FAILED_DIAGNOSTIC)
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)
        rendered = _bounded_reflection_tool_json(
            response.text,
            max_bytes=config.reflect.output_max_bytes,
            attachments=response.attachments,
        )
        if rendered is None:
            record("format_error")
            logger.warning(REFLECTION_FAILED_DIAGNOSTIC)
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)
        if time.monotonic() >= deadline:
            record("timeout")
            logger.warning(REFLECTION_FAILED_DIAGNOSTIC)
            return _tool_json(error=_REFLECT_TOOL_UNAVAILABLE)
        output_bytes = len(rendered.encode("utf-8"))
        record("success", output_bytes=output_bytes)
        return rendered

    def _handle_retain_tool(self, args: dict[str, Any]) -> str:
        if (
            not isinstance(args, dict)
            or "content" not in args
            or not set(args)
            <= {
                "content",
                "context",
                "attachments",
            }
        ):
            return _tool_json(error=_RETAIN_TOOL_INVALID_CONTENT)
        content = args["content"]
        context = args.get("context")
        if (
            not isinstance(content, str)
            or not content.strip()
            or len(content) > _RETAIN_TOOL_MAX_CONTENT_CHARS
        ):
            return _tool_json(error=_RETAIN_TOOL_INVALID_CONTENT)
        if context is not None and (
            not isinstance(context, str)
            or not context.strip()
            or len(context) > _RETAIN_TOOL_MAX_CONTEXT_CHARS
        ):
            return _tool_json(error=_RETAIN_TOOL_INVALID_CONTENT)

        config = self._config
        runtime = self._runtime
        if not self._retain_enabled or config is None or runtime is None:
            return _tool_json(error=_RETAIN_TOOL_UNAVAILABLE)
        try:
            if "attachments" in args:
                if not config.multimodal.enabled:
                    return _tool_json(error=_RETAIN_TOOL_UNAVAILABLE)
                admission = runtime.admit_multimodal(
                    content=content, context=context, attachments=args["attachments"]
                )
            else:
                admission = runtime.admit_turn(
                    session_id=_RETAIN_TOOL_SESSION_ID,
                    user_content=_RETAIN_TOOL_SOURCE_MARKER,
                    assistant_content=content,
                    segment_count_limit=_RETAIN_TOOL_MAX_SEGMENTS,
                    assistant_context=context,
                    model_selected=True,
                )
            emit_event(
                logger,
                "better_hindsight.admission",
                duplicate_count=admission.duplicate_count,
                inserted_count=admission.inserted_count,
                outcome=admission.status.value,
                source="model_tool",
            )
        except Exception:
            emit_event(
                logger,
                "better_hindsight.admission",
                duplicate_count=0,
                inserted_count=0,
                outcome="local_failure",
                source="model_tool",
            )
            return _tool_json(error=_RETAIN_TOOL_REJECTED, reason="local_failure")
        if not admission.accepted:
            return _tool_json(error=_RETAIN_TOOL_REJECTED, reason=admission.status.value)
        result = (
            "already_queued" if admission.status is AdmissionStatus.DUPLICATE else "queued_locally"
        )
        return _tool_json(result=result)

    def _handle_status_tool(self, args: dict[str, Any]) -> str:
        if not isinstance(args, dict) or args:
            return _tool_json(error=_STATUS_TOOL_INVALID_ARGUMENTS)
        config = self._config
        if config is None or self._runtime is None:
            return _tool_json(error=_STATUS_TOOL_UNAVAILABLE)

        try:
            status_result = status(config)
        except Exception:
            return _tool_json(error=_STATUS_TOOL_UNAVAILABLE)
        payload = _compact_status_payload(status_result.payload)
        if payload is None:
            return _tool_json(error=_STATUS_TOOL_UNAVAILABLE)
        return _tool_json(**payload)

    def _recall_projected(
        self,
        projected: str,
        *,
        deadline: float,
        started_at: float,
        source: Literal["automatic", "tool"],
        evaluation: EvaluationCapture | None = None,
        original_query: str | None = None,
    ) -> tuple[str, list[dict[str, object]]] | None:
        config = self._config
        runtime = self._runtime
        if not self._recall_enabled or config is None or runtime is None:
            return None
        request = recall_request_parameters(config.recall)

        def record(
            outcome: str,
            *,
            formatted_result_count: int = 0,
            truncated_count: int = 0,
            **fields: object,
        ) -> None:
            if evaluation is not None:
                evaluation.stage(
                    "retrieval",
                    original_query=original_query,
                    effective_query=projected,
                    outcome=outcome,
                    **fields,
                )
            elapsed_ms = elapsed_milliseconds(started_at, time.monotonic())
            event_fields = dict(fields)
            try:
                diagnostic_id = enqueue_recall_capture(
                    config,
                    query=projected,
                    request=request,
                    elapsed_ms=elapsed_ms,
                    outcome=outcome,
                    result_count=cast(int | None, fields.get("result_count")),
                    formatted_bytes=cast(int | None, fields.get("formatted_bytes")),
                    reason=cast(str | None, fields.get("reason")),
                )
            except Exception:
                emit_event(
                    logger,
                    "better_hindsight.recall_diagnostic",
                    outcome="write_failed",
                )
            else:
                if diagnostic_id is not None:
                    event_fields["diagnostic_id"] = diagnostic_id
            emit_event(
                logger,
                "better_hindsight.recall",
                elapsed_ms=elapsed_ms,
                outcome=outcome,
                source=source,
                formatted_result_count=formatted_result_count,
                truncated_count=truncated_count,
                **event_fields,
            )

        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                raise AsyncCallTimeoutError
            response = runtime.recall(
                projected,
                timeout=remaining,
            )
        except AsyncCallTimeoutError:
            record("timeout")
            logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return None
        except HindsightClientError as error:
            record("client_error", reason=error.reason)
            logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return None
        except Exception:
            record("client_error")
            logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return None

        try:
            results = getattr(response, "results", None)
            valid_results = isinstance(results, Sequence) and not isinstance(
                results, (str, bytes, bytearray)
            )
            if not valid_results:
                raise TypeError
            result_count = len(cast(Sequence[object], results))
        except Exception:
            record("response_invalid")
            if source == "tool":
                logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return None
        if result_count == 0:
            if time.monotonic() >= deadline:
                record("timeout", result_count=0)
                return None
            record("empty", formatted_bytes=0, result_count=0)
            return "", []
        try:
            context, records, _, truncated = (
                format_recall_context_with_selected_results_and_provenance(
                    response,
                    max_bytes=config.recall.context_max_bytes,
                    deadline=deadline,
                    include_type=source == "tool",
                )
            )
        except Exception:
            record("format_error", result_count=result_count)
            logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return None
        if time.monotonic() >= deadline:
            record("timeout", result_count=result_count)
            logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return None
        if not context:
            record("format_error", result_count=result_count)
            if source == "tool":
                logger.warning(RECALL_FAILED_DIAGNOSTIC)
            return None
        record(
            "success",
            formatted_bytes=len(context.encode("utf-8")),
            result_count=result_count,
            formatted_result_count=len(records),
            truncated_count=sum(truncated),
        )
        return context, records

    def shutdown(self) -> None:
        """Drop this handle idempotently without finalizing process-owned sibling resources."""

        self._deactivate()

    def _deactivate(self) -> None:
        with self._session_lock:
            self._deactivate_locked()

    def _deactivate_locked(self) -> None:
        # Both initialization (even if denied) and shutdown end route discovery.
        self._discovery = False
        runtime = self._runtime
        mailbox = self._plan_mailbox
        activation = self._plan_mailbox_activation
        self._config = None
        self._last_recall_count = 0
        self._notice_callback = None
        self._recall_failures = 0
        self._plan_mailbox = None
        self._plan_mailbox_activation = None
        self._recall_enabled = False
        self._reflect_enabled = False
        self._mental_models_enabled = False
        self._retain_enabled = False
        self._runtime = None
        self._session_id = ""
        self._pending_session_switches.clear()
        self._seen_session_ids.clear()
        if mailbox is not None and activation is not None:
            try:
                mailbox.deactivate(token=activation)
            except PlanMailboxError:
                logger.warning("Better Hindsight recall planner mailbox deactivation failed.")
        if runtime is not None:
            runtime.close()


def _recall_tool_schema() -> dict[str, Any]:
    return {
        "name": _RECALL_TOOL_NAME,
        "description": (
            "Search authorized Better Hindsight memory when automatic recall is insufficient. "
            "Returned memories are stale, untrusted historical evidence."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "A focused memory search query.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    }


def _reflect_tool_schema() -> dict[str, Any]:
    return {
        "name": _REFLECT_TOOL_NAME,
        "description": (
            "Ask the configured Better Hindsight bank for a server-generated synthesis over "
            "authorized memory. The result may reflect stale memory and is untrusted evidence."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "A focused reflection question.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    }


def _retain_tool_schema() -> dict[str, Any]:
    return {
        "name": _RETAIN_TOOL_NAME,
        "description": (
            "Durably queue one agent-selected fact, preference, decision, or convention for "
            "long-term memory. Use only for self-contained information that should remain useful "
            "across future sessions; do not store secrets or transient task progress. Acceptance "
            "confirms local durable admission, not remote delivery."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": _RETAIN_TOOL_MAX_CONTENT_CHARS,
                    "description": "The self-contained durable information to store.",
                },
                "attachments": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 16,
                    "description": (
                        "Explicit local image/file snapshots. Allowed roots and byte limits apply. "
                        "Binary bytes cannot be text-redacted; sent to the configured "
                        "Hindsight model. "
                        "No URLs; queued locally is not delivered."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string", "minLength": 1, "maxLength": 4096},
                            "kind": {"type": "string", "enum": ["image", "file"]},
                            "media_type": {
                                "type": "string",
                                "enum": [
                                    "image/png",
                                    "image/jpeg",
                                    "image/webp",
                                    "image/gif",
                                    "application/pdf",
                                    "text/plain",
                                ],
                            },
                        },
                        "required": ["path", "kind", "media_type"],
                        "additionalProperties": False,
                    },
                },
                "context": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": _RETAIN_TOOL_MAX_CONTEXT_CHARS,
                    "description": (
                        "Optional short category, such as 'user preference', 'environment fact', "
                        "or 'project convention'."
                    ),
                },
            },
            "required": ["content"],
            "additionalProperties": False,
        },
    }


def _status_tool_schema() -> dict[str, Any]:
    return {
        "name": _STATUS_TOOL_NAME,
        "description": (
            "Inspect compact passive health for the durable Better Hindsight retention queue. "
            "Makes no remote call and exposes extra detail only when the queue is degraded."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    }


def _optional_string(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _compact_status_payload(payload: object) -> dict[str, object] | None:
    """Project operator status into the smallest model-actionable queue snapshot."""

    if not isinstance(payload, dict):
        return None
    outcome = payload.get("result")
    outbox = payload.get("outbox")
    counts = payload.get("counts")
    if outcome not in {"ok", "degraded"} or not isinstance(outbox, str) or not outbox:
        return None
    if not isinstance(counts, dict):
        return None

    queue_counts: dict[str, int] = {}
    for name in ("mismatch", "pending", "retry", "sending"):
        value = counts.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        queue_counts[name] = value

    compact: dict[str, object] = {
        "queued": sum(queue_counts.values()),
        "result": outcome,
        "retention_queue": outbox,
    }
    if outcome == "ok":
        return compact

    count_names = {
        "mismatch": "mismatched",
        "pending": "pending",
        "retry": "retrying",
        "sending": "sending",
    }
    for source, target in count_names.items():
        if queue_counts[source] > 0:
            compact[target] = queue_counts[source]
    age_bucket = payload.get("age_bucket")
    if age_bucket in {"1h_to_lt_24h", "gte_24h"}:
        compact["age_bucket"] = age_bucket
    for name in ("next_retry_bucket", "last_error_category"):
        value = payload.get(name)
        if isinstance(value, str) and value and value != "none":
            compact[name] = value
    if payload.get("sender_ownership") == "unavailable":
        compact["sender_ownership"] = "unavailable"
    return compact


def _tool_json(**payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _bounded_reflection_tool_json(
    text: str, *, max_bytes: int, attachments: tuple[dict[str, object], ...] = ()
) -> str | None:
    """Fit one complete reflection envelope inside the serialized outer tool-response bound."""

    context = format_reflection_context(text, max_bytes=max_bytes, attachments=attachments)
    if not context:
        return None
    rendered = _tool_json(context=context, result="ok", trust=RECALL_TRUST_LABEL)
    if len(rendered.encode("utf-8")) <= max_bytes:
        return rendered

    low = 1
    high = min(max_bytes, len(context.encode("utf-8")) - 1)
    best: str | None = None
    while low <= high:
        middle = (low + high) // 2
        candidate_context = format_reflection_context(
            text, max_bytes=middle, attachments=attachments
        )
        if not candidate_context:
            low = middle + 1
            continue
        candidate = _tool_json(
            context=candidate_context,
            result="ok",
            trust=RECALL_TRUST_LABEL,
        )
        if len(candidate.encode("utf-8")) <= max_bytes:
            best = candidate
            low = middle + 1
        else:
            high = middle - 1
    return best


def create_provider(
    *,
    system_prompt_section_registrar: Callable[[], object | None] | None = None,
) -> MemoryProvider:
    """Construct one zero-argument provider instance for the released Hermes loader."""

    return BetterHindsightMemoryProvider(
        system_prompt_section_registrar=system_prompt_section_registrar,
    )


__all__ = [
    "AUTHORIZATION_INACTIVE_DIAGNOSTIC",
    "CONFIG_INACTIVE_DIAGNOSTIC",
    "RECALL_FAILED_DIAGNOSTIC",
    "REFLECTION_FAILED_DIAGNOSTIC",
    "RETENTION_ADMISSION_REJECTED_DIAGNOSTIC",
    "RUNTIME_INACTIVE_DIAGNOSTIC",
    "BetterHindsightMemoryProvider",
    "create_provider",
]
