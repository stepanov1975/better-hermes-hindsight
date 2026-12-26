# Better Hermes Hindsight

[![CI](https://github.com/stepanov1975/better-hermes-hindsight/actions/workflows/ci.yml/badge.svg)](https://github.com/stepanov1975/better-hermes-hindsight/actions/workflows/ci.yml)
[![Security scans](https://github.com/stepanov1975/better-hermes-hindsight/actions/workflows/security.yml/badge.svg)](https://github.com/stepanov1975/better-hermes-hindsight/actions/workflows/security.yml)

Better Hermes Hindsight is an unofficial Hermes memory provider for supported external/self-hosted Hindsight services. It is developed against a rolling Hermes checkout for a Linux, single-principal deployment.

The provider ID is `better_hindsight`, deliberately separate from bundled `hindsight`, so the existing provider and bank remain available for rollback.

## 0.12.1 snapshot: Hermes v1.1.1

The released-host gate now targets stock [Hermes v1.1.1](https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.1)
on Linux with Python 3.14. This snapshot shows only memory tools usable by the current session,
keeps confirmed machine notifications out of automatic retention, and bypasses recall for those
notifications when the planner is active. Repeated automatic recall failures can produce a Hermes
notice. Supported Hindsight API versions, dependency constraints, and feature defaults are unchanged.
See [host compatibility](docs/compatibility.md) and the [release notes](CHANGELOG.md#0121---2026-12-25).

## 0.12.0 snapshot: private agents use Hermes access settings

Desktop and messaging chats on a private Hermes agent no longer need a separate memory allowlist.
Use `"access": "private_agent"` for an agent only you can use and let Hermes manage who can reach
it. Upgrading does not widen access for any existing configuration. Recall still uses one
configured bank, and retention remains opt-in.

## 0.11.1 snapshot: Hermes v1.0.0

Better Hindsight works with [Hermes v1.0.0](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.0)
on Linux with Python 3.14 without a Hermes core patch. CI now checks that exact release alongside
the existing Python 3.11–3.13 legacy lanes. The install commands, supported Hindsight API versions,
and default-off features are unchanged. See [host compatibility](docs/compatibility.md) and
[release notes](CHANGELOG.md#0111---2026-12-09).

## 0.11.0 snapshot: Hindsight 1.2.x and 1.3.0

This source-only snapshot adds exact **Hindsight 1.2.0, 1.2.1, 1.2.2, 1.2.3, and 1.3.0** support.
Earlier supported versions and all feature opt-ins are unchanged. Keep server-side `cl100k_base`.
Hindsight's new default CPU reranker can take longer than the client's recall deadline; the synthetic
live tests use a bounded candidate pool and do not establish production latency. See the
[exact version and server requirements](docs/compatibility.md#hindsight-compatibility) and
[release notes](CHANGELOG.md#0110---2026-12-01).

This snapshot removes the non-required scanner dependency audit. The required Semgrep/zizmor source
scans and the plugin runtime audits still run. Scanner dependencies were not patched by this change.

## 0.10.1 snapshot: narrowly scoped scanner-audit exceptions

This historical snapshot used five narrow exceptions when auditing `requirements-security.txt`.
The scanner dependency audit and its exceptions are no longer in CI as of v0.11.0.

Hermes compatibility, Hindsight support, provider behavior, feature defaults and live installations
are unchanged from 0.10.0. See [release notes](CHANGELOG.md#0101---2026-11-13).

## 0.10.0 snapshot: Hermes v0.23.0 and Hindsight 1.1.0

This source-only snapshot updates real-host integration tests for **Hermes v0.23.0** and
adds a reproducible Python 3.14 released-host CI lane alongside the older Python 3.11–3.13
lanes. Snapshot publication waits for both host lanes. The moving Hermes `main` canary
remains separate; isolated backend lanes use the reviewed v0.23.0 host.

The test harness follows Hermes's moved model-probing lookup, profile-scoped memory routing,
current credential scrubbing, and interactive install/update scanning. Test-host installation
honors the selected Hermes checkout's own dependency overrides and lock-aware consistency checks;
unknown dependency errors and separate vulnerability audits still fail. No Hermes-core patch,
provider runtime workaround, opt-in change, live installation, or gateway restart is included.

Exact **Hindsight 1.1.0** is supported across the existing text, multimodal, mental-model and
Knowledge Page gates. Keep server `HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base` and the local
500-token projection. Unreviewed 1.x versions, prereleases and `v`-prefixed API responses remain
refused at explicit gates; automatic text recall still has no version preflight.

In 1.1.0, omitted/null retention scopes inherit `default_observation_scopes`; use
`retain.observation_scopes="combined"` to preserve the older default independently of bank
configuration. Better refuses refresh/edit of summaries carrying unsupported independent
`full_refresh_cron`. Mock-LLM lifecycle proof is not hosted-model quality, decision-model,
backend-spend, or production migration proof. See the
[exact contract and validation evidence](docs/compatibility.md#exact-hindsight-110-contract).

Security maintenance updates locked `certifi` to **2026.10.19** and CI/audit `uv` to **0.13.4**.
Scanner updates are Semgrep **1.181.0**, zizmor **1.31.1**, and setup-python **7.1.0**.
The separate scanner-toolchain audit retains known upstream MCP/OpenTelemetry findings;
no advisory is suppressed and this snapshot does not upgrade Hermes's live dependency environment.
See [release notes](CHANGELOG.md#0100---2026-11-13).

## 0.9.0 snapshot: Hindsight 1.0.0 compatibility

This source-only snapshot adds exact Hindsight **1.0.0** to the reviewed API allowlists, including
multimodal memory, summary maintenance and Knowledge Pages. Older supported releases remain
supported; arbitrary newer, prerelease and `v`-prefixed API versions remain refused at explicit
feature/canary gates. Runtime dependency constraints, the Hermes pin, and defaults are unchanged.
The snapshot updates locked `aiohttp` to **3.14.4** for security fixes and `yarl` to **1.25.1**;
this does not upgrade Hermes's selected host environment or already imported dependencies.
It remains a standard Hermes Git plugin: no PyPI publication or uploaded wheel/sdist assets.
See the [0.9.0 release notes](CHANGELOG.md#090---2026-10-20).

Keep server `HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base` and Better's local 500-token
projection. Unlike older versions, 1.0.0 truncates oversized recall queries rather than
returning HTTP 400; its character fast path does **not** enforce that ceiling universally.
A successful short-query canary is not tokenizer proof. See the
[1.0.0 contract and validation limits](docs/compatibility.md#exact-hindsight-100-contract).
This source change neither upgrades production nor establishes a migration/restore rehearsal.

### Included from the 0.8.0 snapshot

The 0.8.0 snapshot introduced explicit opt-in image/file retention with attachment-aware evidence,
maintained summaries and Knowledge Pages, and planner input-scrubbing/handoff fixes since `v0.7.1`.
In 0.9.0, the binary and maintained-summary/page extensions supported exact Hindsight 0.10.2 or 1.0.0
with their documented server/policy settings; existing text paths retain their supported versions. It remains a standard
Hermes Git plugin: no PyPI publication or uploaded wheel/sdist assets. See
[release notes](CHANGELOG.md#080---2026-10-14), [multimodal requirements](docs/multimodal.md),
[summary controls](docs/mental-models.md), and
[immutable rollback](docs/rollback.md#restore-the-prior-better-snapshot). A source version alone
does not prove that a release has been published or installed; verify the tag and deployed commit.

**Merge is a release action:** a push to `main` that passes both pinned-Hermes and released-Hermes
CI jobs automatically creates any new version tag and publishes a GitHub source snapshot through
`release.yml`. That job does
not wait for the separately scheduled/manual current-Hermes, live-Hindsight, or security workflows.
Before merging a version change, verify the combined candidate against pinned/current Hermes,
packaging/security, and supported isolated live Hindsight. After publication, verify the immutable
tag and repeat the gates on its exact commit. Installation separately requires version/commit readback.

### Behavior and validation limits

The default-off mental-model tool exposes list/read/create/status plus separately opt-in refresh
and Knowledge Page browse/search/read on the [summary-capable releases](docs/compatibility.md#hindsight-compatibility). Operator-only commands maintain definitions,
refresh policy and deletion, and create pages with exact readback. No existing configuration is
automatically enabled or synchronized. Bounded page browse supports offset continuation.
Page-backed summary renames are refused without a write; use Hindsight's page interface for
synchronized page/model titles. Standalone renames and other definition edits remain supported.
Immediate failed/cancelled operations are explicit failures; acknowledged refresh IDs survive
provider deadlines. Legacy pending page bodies remain unwritten, and duplicate-page name
conflicts are known rejections. Creation requires
its own opt-in and queued work must be checked, read, and verified. Planning, rewriting, reflection,
retention, and private evaluation keep their existing defaults; this snapshot enables none of them.
Content-free ordinary logs and separately opt-in private evaluation remain unchanged. See the
[pilot configuration and limits](#opt-in-mental-model-pilot) and
[private evaluation](#jev-recall-decisions-and-private-evaluation).

The [compatibility matrix](docs/compatibility.md#hindsight-compatibility) lists exact versions for
text, binary delivery, and maintained-summary/Knowledge Page controls. Supported 0.10.0+ releases
require server-side `cl100k_base`. Binary retention additionally
needs a vision-capable server model and non-batch retention. **Attachment bytes cannot be
text-redacted** and may be sent to the configured Hindsight model/provider. Local durable admission
is not remote delivery or successful interpretation. Prior isolated proofs use the official mock LLM:
they establish synthetic lifecycle behavior, not vision/synthesis quality, hosted-model cost, or a
production migration/restore rehearsal. Revalidate the intended backend before enabling these options;
local timeouts and output targets do not cap backend spend. See [multimodal requirements](docs/multimodal.md)
and [compatibility evidence and limits](docs/compatibility.md).

Installed-host verification is distinct from the moving-Hermes canary and from real backend proof.
The current fixtures address the previously documented installer, redaction-placeholder and scanner
fixture differences; see [host compatibility](docs/compatibility.md). Lockfile updates do not upgrade
Hermes's selected host environment or replace dependencies already imported by a running process;
verify actual versions and handle any host update/restart separately.

The development security toolchain pins Semgrep 1.186.0 and zizmor 1.33.1. Source scanning is
required and separate from the application-runtime, CI, and auditor dependency audits.
See [security audit scope](docs/github-security.md#security-domains).

## Quick start

You need a working Hermes installation and a [supported external Hindsight service](docs/compatibility.md#hindsight-compatibility).
**Supported Hindsight 0.10.0+ releases require server-side `HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base`;
their default tokenizer is incompatible.**

```bash
hermes plugins install --enable stepanov1975/better-hermes-hindsight
hermes memory setup better_hindsight
hermes plugins enable better_hindsight
```

Create `$HERMES_HOME/better_hindsight/config.json` (normally
`~/.hermes/better_hindsight/config.json`) with your endpoint and bank. Use `"access": "private_agent"`
only if both prompts and replies are private. Use private DMs for messaging: even if only you can
prompt the agent in a group, other members can still see replies that use your memory.

```json
{
  "api_url": "http://localhost:8888",
  "bank_id": "hermes",
  "access": "private_agent",
  "planner": {
    "mode": "off"
  },
  "reflect": {
    "enabled": false
  },
  "retain": {
    "enabled": false
  }
}
```

Provide `HINDSIGHT_API_KEY` to both your shell and Hermes gateway through your normal secret
mechanism; never place it in the JSON file. Then verify the selected provider and passive outbox
status:

```bash
hermes config get memory.provider
hermes better_hindsight status
```

The provider should be `better_hindsight`, and status should report `"result":"ok"`. A fresh
installation normally reports `"outbox":"uninitialized"` until the first retained turn; this is
healthy, but does not verify that a particular chat can use the bank. Confirm one synthetic recall
from the chat you use before enabling retention. Existing private agents can [switch to Hermes
access settings](docs/configuration.md#principal-authorization); the upgrade does not rewrite their
configuration. See the full
[installation](docs/installation.md) and [configuration](docs/configuration.md) guides for the
remaining policy and verification options.

## Why it exists

Compared with bundled Hindsight, this plugin deliberately focuses on:

- bounded recall for the **current** user query, with a default-off context-aware planner that bypasses
  first turns and can later skip, reuse existing conversational context, or issue one rewritten historical
  query;
- up to five bounded model tools for recall, opt-in read-only reflection, durable retention admission,
  compact passive queue status, and an opt-in mental-model list/read/create/status pilot. Only tools
  enabled for the current session are shown to the model;
- opt-in automatic retention through a durable SQLite outbox;
- semantic, independently decodable retention segments with per-occurrence event identity and timestamps;
- stable replace-mode retries after timeout or restart;
- Hermes-managed access for a private agent and an explicit bank destination;
- operator status and mission management; and
- privacy-safe structured diagnostics plus opt-in synthetic canary and alert-evaluator commands.

It is narrower than bundled Hindsight. Its optional reflection tool is fixed to the configured bank,
principal, tags, budget, and bounds; it does not provide caller-selected reflection policy,
embedded/cloud service management, multi-user bank routing, previous-query background recall,
migrations, or automatic deletion.

## Hermes profile compatibility

Better Hindsight can serve multiple Hermes profiles on one host when each Better-enabled profile runs
in its own CLI or gateway process. Install, select, and configure the plugin in each profile. Its
configuration, SQLite outbox, and diagnostics remain under that profile's `$HERMES_HOME`; use a
different Hindsight `bank_id` for each profile that requires remote memory isolation.

| Profile arrangement | Support |
| --- | --- |
| Multiple profiles with separate Hermes/gateway processes | Supported; each process owns one profile-local Better runtime |
| Multiple profiles intentionally using the same bank | Supported, but their remote memory is deliberately combined |
| One multiplexed gateway with Better selected by only one profile | Supported |
| One multiplexed gateway with Better selected by multiple profiles | Unsupported; the first profile owns the one process runtime and later profiles fail open |

Hermes multiplexing (`gateway.multiplex_profiles: true`) changes the active profile inside one
process. Better intentionally accepts only one exact configuration per process, so it never reuses one
profile's destination or outbox for another. `HINDSIGHT_API_KEY` is likewise process-scoped. See the
[compatibility guide](docs/compatibility.md) for the complete boundary.

## Comparison with Hermes's bundled Hindsight provider

Hermes also ships a memory provider named `hindsight`. That provider is separate from Hermes's
built-in `MEMORY.md` / `USER.md` memory. Both providers use Hindsight for storage and retrieval; the
table compares their Hermes integration behavior rather than Hindsight's underlying knowledge graph
or retrieval quality.

| Area | Better Hindsight | Bundled Hermes Hindsight |
| --- | --- | --- |
| Installation target | Standard Git plugin for [supported external Hindsight releases](docs/compatibility.md#hindsight-compatibility) | Included with Hermes; interactive setup supports Hindsight Cloud, a local embedded service, or an external service |
| Automatic recall | Synchronous current-turn recall under character, token, response-size, and total-time bounds. Optional `pre_llm_call` planning bypasses the first turn, then uses bounded recent conversation context to skip/reuse or issue one self-contained rewritten query. | Background previous-query recall by default; optional synchronous current-query recall |
| Recalled context | Complete byte-bounded JSONL records with recalled text and available time metadata; redacted and explicitly framed in a provider-neutral envelope as stale, untrusted evidence. Explicit recall results also retain the available type. | Formatted memory text or a reflect synthesis with configurable preamble, token budget, types, and tags |
| Automatic retention | Opt-in; authorized, eligible turns are admitted all-or-none to a bounded private SQLite rollback-journal outbox before asynchronous delivery | Enabled by default; completed turns enter a process-local FIFO writer and then optional server-side async processing |
| Retained payload | Pattern-redacted, independently decodable event records with a per-admission event ID and occurrence time, hashed session identity, and bounded provenance | Labeled user/assistant transcripts with richer session, platform, user, chat, and lineage metadata |
| Crash behavior before remote delivery | Committed outbox rows survive process restart and are retried | Locally queued writer jobs are not persistent; shutdown drains them only within a bounded wait |
| Retry/document strategy | Stable IDs for every admitted occurrence segment, `update_mode="replace"`, destination binding, and bounded retry backoff | Session-scoped `update_mode="append"` where supported, with a process-unique document fallback for older APIs |
| Read-after-write freshness | Eventual: an immediately following recall can race the outbox sender | Background prefetch can wait for the local writer and server-side async retain operations before recalling |
| Model-facing tools | Bounded structured recall, default-off read-only reflection, durable local retain admission, compact passive queue status, and a default-off mental-model pilot; no caller-selected bank or policy overrides | Recall, retain, and reflect tools in tools or hybrid mode |
| Routing and authorization | One static bank for a private agent; Hermes access settings in normal setup, with existing exact gateway restrictions still supported | Static or templated banks across profile, workspace, platform, user, or session contexts |
| Bank policy operations | Explicit operator check/apply for retain and observations missions | No equivalent mission drift check/apply/readback operator command |
| Operations | Automatic recall status indicator, passive outbox status, structured diagnostics, replay, synthetic canary, watchdog evaluator, and mission drift checks | Interactive setup, recall/retain status indicators, embedded-service lifecycle, and normal provider logs |

Choose Better Hindsight when a narrow self-hosted deployment prioritizes current-query alignment,
crash-durable delivery, explicit trust framing, and operator diagnostics. Choose the bundled provider
when setup breadth, cloud or embedded operation, dynamic bank routing, broader caller-controlled
reflection, or lower independent maintenance matters more. Better Hindsight is deliberately not a
drop-in superset.

This comparison follows the current intended rolling Hermes checkout. Review the
[bundled provider source](https://github.com/NousResearch/hermes-agent/tree/main/plugins/memory/hindsight)
when upgrading either project because its behavior continues to evolve.

## Jev recall decisions and private evaluation

The default-off planner uses Jev as its sole decision path via an OpenRouter decision call
(`~typesafe/jev-latest`, decisions API, not chat completions). It sends a bounded cleaned
current-message/recent-conversation capsule; this is an additional external data and cost boundary.
Provide `OPENROUTER_API_KEY` through your normal Hermes secret mechanism. After scaffolding/envelope
filtering and bounds, the capsule uses Hermes's provider egress scrub when available; older hosts
reuse Better's existing narrow redactor. Jev, optional rewriting, and input capture receive that
scrubbed capsule. This is best-effort redaction, not a guarantee that arbitrary secrets are detected.
Optional rewriting sends context to the host-selected auxiliary model/provider; Hindsight receives
the selected projected query. `evaluation.enabled=false` disables local evidence capture, not enabled
planner/rewrite requests or their charges. Do not put secrets in conversation inputs. Local deadlines
and byte/token bounds do not guarantee backend cancellation or cap all model/retry costs.

```json
{
  "planner": {"mode": "active", "rewrite": "shadow"},
  "evaluation": {"enabled": false}
}
```

Active `skip`/`reuse` avoids both rewriting and Hindsight. On `recall`, `rewrite: false` uses
the host-normalized current query, `true` can apply a validated rewrite, and `"shadow"` records observations
without applying the rewritten query. Shadow rewriting publishes the valid gate first, so its
failure or late result cannot cancel that gate. A nonblocking daemon runs at most one shadow
rewrite per process, shared across plugin imports; there is no waiting queue. Busy/unavailable
admission drops the observation without delaying the turn or changing retrieval. Decision and rewrite
still share one deadline. The worker preserves host routing context; late results remain observations
only. A timeout-ignoring host can occupy that one slot indefinitely and incur model/retry cost, but
cannot delay prefetch, hold up shutdown, or start an unbounded backlog. Applied `rewrite: true`
remains synchronous; `false` makes no rewrite call.

With planning enabled, trusted current-row `display_kind` metadata (`delegation_closeout`,
`internal_notification`, `process_complete` or `async_delegation_complete`) bypasses Jev and
rewriting, including on a first turn. Active mode consumes a
normal deadline-fenced `skip` plan and makes no recall request; shadow observes the skip but retains
ordinary recall, and off stays unchanged. Typed internal history rows are excluded from planner
capsules. Text prefixes never establish provenance: missing/ambiguous metadata preserves normal
behavior. The terminal row must match the untouched current input exactly, either raw or after
one validated human-format gateway timestamp and its single space separator. This fixes timestamped
internal notifications without disabling timestamps or changing the recall query. It does not infer
origin from timestamp or body text. Summary-marked carriers (including reference-summary suffixes),
multimodal content, legacy ISO/unknown timestamp formats, repeated added prefixes, and arbitrary
persistence overrides fall back to ordinary behavior. No backwards provenance search is performed.
Long notifications can skip recall even when too large for the planner's conversation history.
Automatic retention independently omits confirmed machine-only turns when Hermes supplies matching
metadata. Missing or ambiguous evidence preserves normal behavior. Explicit tools are unchanged. See
[matching and compaction limits](docs/configuration.md#typed-internal-messages).

**Upgrade:** remove `planner.route` from existing configurations (including `"jev"` and `"llm"`).
It is now rejected as an unknown key; the combined LLM decision/rewrite implementation is removed.
Planning remains off by default and rewriting defaults to `false`. The host auxiliary task key
`better_hindsight_recall_planner` is retained only for existing rewrite model/provider overrides,
not for LLM decisions. Route-selector metadata is no longer emitted in logs or private captures.

Ordinary logs stay content-free. To inspect inputs and shadow output, explicitly enable
`evaluation.enabled`. Private stage JSON files live only under the profile's
`$HERMES_HOME/better_hindsight/planner_evaluation` (0700 directory, 0600 files). They correlate the
bounded cleaned input capsule, decision and returned model/usage/confidence/cost metadata, rewrite
outcome/query, and actual original/effective retrieval query with outcome/count/bytes. No retrieved
memory bodies are captured. Credentials are redacted, but conversation text remains sensitive.
Defaults retain at most 200 stage records, each at most 512 KiB, with seven-day age cleanup on writes.
A bounded process-local queue (16 waiting stages plus one in flight) feeds one daemon writer.
Filesystem work is off the planner/recall path; redaction and serialization remain synchronous.
New stages drop when the queue is full or admission is contended, and queued stages can be lost
on process exit: shutdown does not wait for capture. No extra service, durable queue, retry,
remote upload, or automatic labeling is added.

These are **observations, not automatic ground truth**: sampling them can support later private
human/AI labeling of skip/reuse/recall correctness and rewrite quality. A model's confidence,
successful recall, or nonzero result count is not a correctness label. Keep evidence private;
separate live Jev observations from controlled rewrite/backend tests. See
[configuration and capture limits](docs/configuration.md#private-planner-evaluation-capture).

## Reliability boundary

Recall fails open: timeout, service failure, invalid data, or unavailable runtime yields no external context rather than stopping Hermes. Queries are bounded by both characters and the exact `cl100k_base` token rule used by supported Hindsight servers. Recalled records are bounded, redacted, and framed as potentially stale historical evidence.

The optional planner is disabled by default. In `shadow` mode it logs only action/latency metadata and
keeps direct-query recall; private input/output capture is a separate explicit opt-in. In `active`
mode, `skip` and `reuse` avoid a Hindsight request while `recall` uses the original or validated
rewritten query according to rewrite policy. The short-lived process-local handoff stores
only query hashes, opaque correlation, and the planned action/query in memory, not the transcript. Session-scoped
reservations are consumed once, and recently consumed turn IDs remain tombstoned for the same bounded
lifetime so a retried hook cannot republish them. After validating current session/turn identity, every hook
clears that session's prior plans before testing whether the current payload is plannable, so an early return
cannot expose an older plan. A provider query mismatch permanently closes and removes the current
reservation.
A first top-level turn after an asynchronous Hermes session rotation atomically bridges the exact active
parent for only that turn; subagent lineage is excluded, a provider call that captured the old identity can
still consume that turn's plan, and the delayed callback is idempotent. A stale callback whose expected parent
no longer owns the activation is ignored, and mailbox rebinding is serialized with provider initialization,
session updates, and shutdown; bounded pending and stale-parent state retain an out-of-order descendant until
its parent arrives.
Ordinary queries above the planner's absolute maximum skip planning without being hashed; direct-query
recall remains available. A pending reservation fences out an abandoned late hook worker. Finalization
samples the clock and rejects every model-derived action after the planner deadline while holding the
registry lock; failures are not intentional skips. Missing, stale, late,
or mismatched handoff state falls back to direct current-query recall. Earlier branch-preview revisions wrote
planner decisions to SQLite. The runtime deliberately leaves that legacy path untouched: stop every Hermes
process using the profile, remove the configured database and sidecars offline, then remove the obsolete
planner keys.

### Opt-in mental-model pilot

`better_hindsight_mental_models` adds explicit `list`, `read`, `create`, and `status` actions.
A direct read reuses an existing generated summary without requesting another reflect synthesis.
The model sees this tool only when enabled for an authorized session. Calls still require the
existing authorized fixed-bank principal.
No startup/version probe, automatic prefetch, or local scheduler is added. Separately opt-in
refresh and page reads, plus confirmed operator edit/delete commands, are available on the [summary-capable releases](docs/compatibility.md#hindsight-compatibility).
Exact 0.10.2 support preserves the same narrow payload and 500-token projection; other unreviewed
patch versions remain unsupported. Its changed server-side refresh defaults can change work/cost,
so validate the intended backend before enabling creation. See the
[0.10.2 compatibility audit](docs/compatibility.md#exact-hindsight-0102-source-audit).

Merge this optional section into `$HERMES_HOME/better_hindsight/config.json`:

```json
{
  "mental_models": {
    "enabled": true,
    "create_enabled": false,
    "max_models": 20,
    "timeout_seconds": 10.0
  }
}
```

All capability gates (`enabled`, `create_enabled`, `refresh_enabled`, `pages_enabled`) default to
**false**. New refresh/page operations and operator maintenance require a summary-capable release; old pilot
list/read/create/status remain available on 0.10.0. Page search excludes standalone summaries.
See [summary maintenance and page commands](docs/mental-models.md#operator-maintenance-and-knowledge-pages)
for edit/delete confirmation, page creation, and policy examples. Set `create_enabled` to true separately only after
reviewing backend LLM/data/cost exposure. The pilot refuses configured recall/reflect tag scopes,
including explicit empty tags, rather than silently widening them to bank-wide reads.

- List returns at most 20 metadata records and a bounded `next_offset`; exact-ID read requests
  content, not full reflect traces. Results are redacted untrusted evidence, include available
  freshness (`last_refreshed_at`, `last_memory_seen_at`, server `is_stale`), and explicitly flag truncation.
- Create accepts only `name`, `source_query`, and `reason`. List first to find reusable topics.
  Name/question bounds apply both before and after credential-pattern redaction; expansion beyond
  a bound is rejected before any request, rather than truncating the question or changing its identity.
  A stable custom ID deduplicates normalized identical questions, **not semantic equivalents**.
  Existing metadata and the total-bank allowance (default 20, configurable 1–20) are checked first.
- Creation returns **queued**, not success. Check its exact operation once, then read the generated
  content and verify it before reporting success. Ambiguous writes are never automatically retried;
  the next call reconciles the exact ID. Ordinary concurrent creates serialize in the shared runtime.
  Received HTTP 422/429 rejections release the local reservation, permitting a later explicit attempt.
  This is not a transactional quota across other processes/server writers; ambiguous reservations
  are process-local, not a durable job queue.
- Auto-refresh defaults off (cron/consolidation); operator-owned creation defaults can enable one
  server-side trigger explicitly. Traces remain disabled. Default `max_tokens=1024` is an output
  target, **not a hard backend spend cap**. Generation can
  continue after a local timeout; server LLM/retrieval policy still determines work and cost.

See [mental-model configuration and usage](docs/mental-models.md) for the exact bounds,
wire contract, recovery limitations, and synthetic-only verification scope.

### Explicit multimodal durable memory

`better_hindsight_retain` now accepts optional local image/file attachments, but binary admission is
**default off** and requires both `retain.enabled` and `multimodal.enabled`, explicit narrow absolute
`multimodal.allowed_roots`, and bounded attachment count/decoded/encoded size. A single immutable
SQLite snapshot preserves admitted bytes, ordering, filename, timestamp and document identity through
source deletion, process restart and ambiguous remote writes. The sender never rereads source files;
`queued_locally` is not remote delivery. Text-only behavior and v1/v2 replay remain unchanged.

`recall.include_attachments` and `reflect.include_attachments` independently default to **false**.
When enabled on [multimodal-capable releases](docs/compatibility.md#hindsight-compatibility) they expose bounded validated fact provenance inside untrusted
evidence, not binary bytes, arbitrary chunk metadata or tool-call traces. Download routes are
bank-relative and authenticated, never public URLs. Binary contents cannot be text-redacted and are
sent to Hindsight's configured model/provider. No URL download or automatic upload retention is added.
Changing the binary admission policy blocks pending binary rows rather than replaying under new rules.
Binary delivery also requires a server-recognized vision-capable attachment model: the retain
model by default, or the separate `HINDSIGHT_API_VLM_MODEL` slot. For a genuinely vision-capable
model behind an unrecognized gateway, set server `HINDSIGHT_API_LLM_VISION=true`; this override
does not give a text-only model vision capability. Keep `HINDSIGHT_API_RETAIN_BATCH_ENABLED=false`:
Supported multimodal releases refuse inline attachments with HTTP 422 when batch retain is enabled or vision support
is false/unknown. Local `queued_locally` admission does not check these server gates or guarantee
delivery. See [multimodal server requirements, configuration and verification limits](docs/multimodal.md).

### Explicit reflection

Reflection is disabled by default and is never automatic. When enabled, `better_hindsight_reflect`
accepts one nonblank bounded query for the configured bank under the authorized principal and returns
only a redacted synthesis inside the same untrusted recalled-memory-evidence envelope, explicitly framed
as stale, untrusted generated evidence. Its configured output cap counts the complete serialized UTF-8
tool response. It does not
return Hindsight traces, full source payloads, usage details, or policy controls. The separately
opted-in attachment descriptors are the bounded provenance exception. Better's timeout and byte
limits bound the local Hermes call and returned context; Hindsight's agentic LLM work and provider cost
also require appropriate server-side iteration, context, wall-time, and completion-token limits. A
local timeout does not guarantee that backend model work is cancelled or that incurred cost is
refunded.

Retention is disabled by default. When enabled, the Hermes callback performs only bounded local redaction, segmentation, and one SQLite admission. Remote delivery runs in the background. Durability begins after admission commits; callbacks Hermes never executes are outside the guarantee.

Retries use a stable document ID and `update_mode="replace"`. A timed-out write may already have committed remotely, so the plugin does **not** claim exactly-once transport.

## Requirements

- Linux/POSIX;
- the current intended Hermes checkout;
- at most one Better-enabled profile per Hermes process;
- Python 3.11–3.14 on Linux (current Hermes requires 3.14; older pinned Hermes covers 3.11–3.13);
- a [supported external Hindsight server](docs/compatibility.md#hindsight-compatibility);
- `aiohttp>=3.14.1,<4`, `aiodns>=4.0.4,<5`, `tiktoken>=0.12,<0.15`, and `croniter>=6,<7`, which the plugin declares through Hermes's
  standard memory-plugin dependency mechanism.

The plugin packages the official hash-verified `cl100k_base` encoding table, so recall and reflection
query counting does not make a first-use network request outside the configured operation deadline.

Compatibility is behavioral rather than an exact-commit runtime requirement. CI keeps the reviewed
older host for Python 3.11–3.13 and [released Hermes v1.1.1](https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.1)
for Python 3.14, while a weekly/manual
Python 3.14 canary follows Hermes `main`. Isolated live lanes use the released host and record all
resolved identities.
This is not a guarantee for every Hermes revision; see [validation scope](docs/compatibility.md).

## Installation

Better Hermes Hindsight is a regular, self-contained Hermes memory plugin. Install it into the
current Hermes configuration with the same plugin commands used for other Git plugins:

```bash
hermes plugins install --enable stepanov1975/better-hermes-hindsight
hermes memory setup better_hindsight
hermes plugins enable better_hindsight
```

Accept current Hermes's dependency-preparation prompts. The explicit final `plugins enable`
command activates the standalone planner companion: `install --enable` may select only the memory
provider, independently of generic hook enablement. It preserves other plugin selections and does
not turn planning on; `planner.mode` still defaults to `off`.

It does not need another Hermes profile, Python environment, package installation, launcher, or
custom gateway startup procedure. Its internal HTTP adapter does not import the Hindsight Python
SDK, so the bundled provider and its client remain untouched.

See [installation](docs/installation.md), then configure the endpoint, bank, principal, and
credential. Leave reflection and retention disabled until recall and status work. See
[configuration](docs/configuration.md).

## Operator commands

```text
hermes better_hindsight status
hermes better_hindsight diagnostics list
hermes better_hindsight diagnostics replay <record-id>
hermes better_hindsight missions check
hermes better_hindsight missions apply --confirm
hermes better_hindsight summaries list
hermes better_hindsight summaries inspect <model-id>
hermes better_hindsight summaries refresh <model-id> --confirm <model-id>
hermes better_hindsight pages browse
hermes better_hindsight pages search "deployment decisions"
hermes better_hindsight canary
hermes better_hindsight watchdog --help
```

`status` reads the existing outbox without initializing or draining it. Opt-in slow-recall
diagnostics keep exact projected queries only in bounded private local files; list output is query-free,
and replay is an operator-only read against the configured bank. Mission changes are never automatic
and require explicit confirmation. There is no retry-now, row-deletion, arbitrary-bank, or
model-facing policy-change command. Reflection is available only through the default-off bounded
memory tool; there is no operator command or caller-selected reflection policy.

On Hermes hosts with a notice callback, Better requests one warning after two consecutive failed
automatic retrievals in a session. A successful retrieval, even with no matches, resets the warning.
There is no new setting. Structured recall logs distinguish automatic and tool requests and report
how many records were returned, formatted and truncated without logging their contents.

The included `hermes better_hindsight canary` and `hermes better_hindsight watchdog` commands
provide an adapter-backed synthetic E2E check and transition-only alert evaluation over
privacy-safe per-operation HTTP, lifecycle, recall, and retention events. Neither is scheduled or activated by installation.

See [operations](docs/operations.md) and [rollback](docs/rollback.md).

## Intentional limitations

The initial product is external-service-only, Linux/POSIX, one principal, one static bank, one
Better-enabled profile per process, and normal-Hermes-loop-only. It does not support multiplexed
multi-profile Better runtimes, `codex_app_server`, Windows sender election, hot reload, universal turn
provenance (only the documented typed notification exclusions), automatic bank/outbox migration, remote rewind, or exactly-once delivery. These are accepted
limits, not prerequisites for a usable version.

## Development

```bash
mkdir -p .compat
git clone --depth 1 https://github.com/NousResearch/hermes-agent.git .compat/hermes-current
uv sync --extra dev
uv pip install --python .venv/bin/python -e .compat/hermes-current
uv pip check --python .venv/bin/python
uv lock --check
.venv/bin/python -m ruff check better_hermes_hindsight tests scripts __init__.py cli.py
.venv/bin/python -m ruff format --check better_hermes_hindsight tests scripts __init__.py cli.py
.venv/bin/python -m mypy
.venv/bin/python -m pytest -p no:cacheprovider
rm -rf dist
uv build --out-dir dist
uvx --from 'twine==7.0.0' twine check dist/*.whl dist/*.tar.gz
.venv/bin/python scripts/check_sdist.py dist/*.tar.gz
```

On later runs, update the checkout with
`git -C .compat/hermes-current pull --ff-only` before reinstalling it into the development
environment. The test suite imports the real Hermes host interfaces; `uv sync` alone does not
install Hermes. Run the checks through `.venv/bin/python` rather than `uv run`, which may resync
the environment and replace dependencies selected by the current Hermes checkout.

Development follows rolling `main`; ordinary-user deployment uses Hermes's standard Git-plugin
installer. PyPI publication is not required.

Use the [recall-quality evaluator](docs/recall-quality-evaluation.md) for synthetic regression fixtures
or an owner-only historical-query capture and read-only comparison of the configured real bank with
`prefer_observations=true`. Reusable collection and capture code is tracked; private queries,
responses, IDs, and labels remain under the ignored `.hermes/` directory.

Use the [provider shadow benchmark](docs/provider-shadow-benchmark.md) for a release-gated,
public-safe comparison of the actual bundled and Better provider lifecycles against separate
disposable banks and the same synthetic corpus.

See [implementation status](IMPLEMENTATION.md), [design](DESIGN.md), [contributing](CONTRIBUTING.md),
and [GitHub security](docs/github-security.md).

## Safety

Never commit endpoints, credentials, private bank names, principal identifiers, raw memories, transcripts, databases, logs, or local runtime state. Live writes require explicit opt-in and an isolated Hindsight service/bank with synthetic content.

## License

MIT. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [SECURITY.md](SECURITY.md).
