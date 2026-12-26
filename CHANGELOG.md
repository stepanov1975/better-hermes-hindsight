# Changelog

Notable user-visible changes are recorded here. The project follows rolling `main`; versions and tags are optional snapshots rather than compatibility or deployment gates.

Versioned entries below are historical release notes, not current configuration instructions.
For supported settings and migration guidance, see `docs/configuration.md`.

## Unreleased

## 0.12.1 - 2026-12-25

Source-only snapshot for the standard Hermes Git plugin; no deployment or gateway restart.

- Target stock [Hermes v1.1.1](https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.1)
  on Python 3.14 in the released-host and isolated Hindsight CI jobs. The legacy host lanes
  and scheduled Hermes `main` canary are unchanged.
- Show only memory tools the current session can use. Skip automatic retention of confirmed
  machine notifications, and skip automatic recall for those notifications in active planner mode.
  Missing or ambiguous origin metadata keeps the ordinary behavior.
- Emit a bounded Hermes notice for repeated automatic recall failures when the host supports it,
  and distinguish returned, selected and shortened records in recall diagnostics.
- Supported Hindsight API versions, dependency constraints, and feature defaults are unchanged.

**Full Changelog**: https://github.com/stepanov1975/better-hermes-hindsight/compare/v0.12.0...v0.12.1

## 0.12.0 - 2026-12-11

Source-only snapshot for the standard Hermes Git plugin; no deployment or gateway restart.

- `"access": "private_agent"` lets a private agent use Hermes's access settings without asking
  for a second list of Desktop or messaging user IDs.
- Existing allowlists and CLI-only configurations retain their current behavior. To adopt the new
  setup, replace the legacy access settings only when the agent's prompts and replies are private.
- Retention remains opt-in. Bank routing, dependencies, and supported Hermes and Hindsight releases
  are unchanged.

**Full Changelog**: https://github.com/stepanov1975/better-hermes-hindsight/compare/v0.11.1...v0.12.0

## 0.11.1 - 2026-12-09

Source-only snapshot for the standard Hermes Git plugin; no deployment or gateway restart.

- Validate the existing plugin on Linux and Python 3.14 against the exact
  [Hermes v1.0.0 release](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.0) and use
  that host for the released-host CI and isolated Hindsight jobs. Keep the legacy Python 3.11–3.13
  lanes and scheduled Hermes `main` canary. No provider behavior, Hindsight supported versions,
  dependency constraints, or feature defaults changed.
- Update the pinned uv, Semgrep, and zizmor CI tooling carried forward from `main`.

**Full Changelog**: https://github.com/stepanov1975/better-hermes-hindsight/compare/v0.11.0...v0.11.1

## 0.11.0 - 2026-12-01

Source-only Hermes Git-plugin snapshot. No production installation, migration, or restart is included.

- Add exact Hindsight **1.2.0, 1.2.1, 1.2.2, 1.2.3, and 1.3.0** to the existing canary,
  multimodal, mental-model, summary, and Knowledge Page compatibility gates and isolated live CI matrix.
  Previous versions, tokenizer policy, and feature defaults are unchanged.
- Keep `HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base` for the new versions. Each exact image passed
  the synthetic live lifecycle with the mock LLM and real local embeddings/reranking. The test
  reranker is bounded; the results do not establish production latency, hosted-model quality, or
  migration safety. See the [compatibility notes](https://github.com/stepanov1975/better-hermes-hindsight/blob/v0.11.0/docs/compatibility.md#hindsight-120-through-130-local-reranking-latency).
- Remove the non-required source-scanner dependency audit and its override list. Required source
  scans and the remaining dependency audits still run. No dependency pins changed.

**Full Changelog**: https://github.com/stepanov1975/better-hermes-hindsight/compare/v0.10.1...v0.11.0

## 0.10.1 - 2026-11-13

Source-only CI policy follow-up; runtime dependencies, provider behavior and feature defaults are
unchanged. No deployment or gateway restart is included.

- Apply five explicitly approved non-applicability exceptions **only** to the
  `requirements-security.txt` dependency audit: Semgrep's unused MCP client/server paths and disabled
  tracing context propagation. Document exact advisory IDs, affected pins and removal conditions.
- Keep every other manifest, frozen application-runtime export, unrelated advisory and audit
  execution error strict. Regression tests execute the actual workflow shell recipe, proving
  exception scoping and nonzero failure propagation.
- The exceptions do not patch Semgrep's MCP/OpenTelemetry dependencies. Remove them after a
  compatible upstream fix or before changing the scanner command to expose the affected paths.

## 0.10.0 - 2026-11-13

Source-only snapshot for the standard Hermes Git plugin; no PyPI publication, uploaded package
assets, automatic live installation, feature enablement, or gateway restart.

### Hermes compatibility

- Update real-host integration fixtures for Hermes v0.23.0's moved Ollama lookup, profile-scoped
  memory routing, host credential scrubbing, and interactive plugin update scanner.
- Explicitly enable the standalone planner companion after memory setup and verify its real
  auxiliary-task registration. Modern Hermes can select the memory provider without enabling
  generic hooks, even with `install --enable`; planning itself remains off by default.
- Honor the selected test host's own dependency overrides and lock-aware consistency checks;
  unknown failures still fail, without new advisory exceptions. Keep tests in their selected
  interpreter rather than allowing bootstrap re-execution into another managed environment.
- Run Python 3.14 against reviewed Hermes v0.23.0 for every PR and before snapshot publication,
  retaining older Python 3.11–3.13 lanes and a separate moving-main canary. Backend live lanes use
  the reviewed released host. No Hermes-core patch or provider runtime workaround is introduced.
- Incorporate setup-python 7.1.0, Semgrep 1.181.0 and zizmor 1.31.1 from the reviewed dependency PRs,
  preserving patched uv 0.13.4 instead of reintroducing 0.13.1.

### Hindsight compatibility and security maintenance

- Add exact Hindsight **1.1.0** to text/canary, multimodal, mental-model and summary/page
  gates, with a digest-pinned isolated CI lane and backward-compatible behavioral regressions.
  Require server `cl100k_base` and the existing 1.0-style tokenizer trace oracle.
- Document 1.1.0's bank-default retention scopes, explicit recall-preference behavior,
  decision-model and cancellation changes. Refuse refresh/edit of summaries carrying the new
  unsupported independent `full_refresh_cron`. No opt-in, direct runtime dependency constraint,
  or production installation change. Source/fake tests do not establish live-server compatibility;
  see [the exact contract and proof limits](docs/compatibility.md#exact-hindsight-110-contract).
- Update locked `certifi` from **2026.7.22 to 2026.10.19** and CI/audit tooling `uv` from
  **0.13.0 to 0.13.4** for security fixes. This does not upgrade Hermes's selected host environment.
  Runtime and uv-toolchain audits pass; the separate scanner-toolchain audit remains blocked by
  Semgrep's incompatible `mcp` and `opentelemetry-api` pins. No audit is suppressed.

## 0.9.0 - 2026-10-20

Optional source-only snapshot for the standard Hermes Git plugin, adding backward-compatible
Hindsight support since `v0.8.0`. No PyPI publication, uploaded wheel/sdist assets, automatic
deployment, or changed opt-in defaults are included.

### Added

- Support exact Hindsight **1.0.0** across text recall/retention/reflection, multimodal memory,
  the mental-model pilot, maintained summaries, Knowledge Pages, and the synthetic canary.
  Older supported versions remain supported; arbitrary newer, prerelease, and `v`-prefixed API
  versions remain refused at explicit feature/canary gates. Runtime dependency constraints and the
  Hermes pin are unchanged. See [compatibility](docs/compatibility.md#exact-hindsight-100-contract).

### Security maintenance

- Update locked `aiohttp` from **3.14.3 to 3.14.4** for **GHSA-2g87-pp6c-29x5**,
  **GHSA-5wr8-gcqf-gqf3**, and **GHSA-494j-54xm-rwp3**, together with locked `yarl`
  from **1.24.5 to 1.25.1**. Dependency constraints are unchanged. The plugin lockfile does not
  upgrade Hermes's selected host environment or replace already imported dependencies;
  verify actual runtime versions and handle host maintenance separately.

### Requirements and validation limits

- Keep server `HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base` and Better's local 500-token
  projection. Hindsight 1.0.0 truncates oversized recall queries instead of returning HTTP 400;
  its character fast path does not universally enforce that ceiling. A successful short-query
  canary does not prove the tokenizer setting.
- Preserve all existing opt-ins and data/cost boundaries. Binary retention still requires a
  vision-capable server model and non-batch retention; attachment bytes cannot be text-redacted.
  Synthetic mock-LLM lifecycle checks do not establish hosted-model quality/cost, production
  scale, or migration/restore safety. No production upgrade or restart is included.
- Keep pinned-Hermes CI separate from the moving-Hermes canary and runtime dependency audits
  separate from scanner-toolchain audits. Existing moving-host compatibility failures and
  non-required scanner-toolchain advisory debt are not an all-green validation claim.

## 0.8.0 - 2026-10-14

Optional source-only snapshot for the standard Hermes Git plugin, collecting the changes since
`v0.7.1`. No PyPI publication, uploaded wheel/sdist assets, automatic deployment, or changed opt-in
defaults are included.

### Added

- Explicit opt-in image/file retention and attachment-aware recall/reflection on exact Hindsight
  **0.10.2**. Authorized local files are snapshotted into the existing durable outbox; retries reuse
  the committed bytes even if source files change or disappear. Narrow allowed roots, size limits,
  separate admission/read opt-ins, and the existing principal/bank policy still apply. Binary bytes
  cannot be text-redacted. The server needs a vision-capable model, `cl100k_base`, and non-batch
  retention; local admission is not delivery or successful interpretation. See
  [multimodal requirements and limits](docs/multimodal.md).
- Maintained-summary and Knowledge Page controls on exact Hindsight **0.10.2**, including separately
  enabled model-facing refresh and bounded page browse/search/read. Operator-only commands manage
  definition edits, refresh policy, deletion, and page creation with readback. Optional server-side
  triggers can incur cost while Hermes is stopped; configured creation policy affects future creations
  unless an operator explicitly patches an existing definition. Existing configurations are not
  automatically synchronized or enabled. Generated content remains untrusted; queued or completed
  work is not content verification. See [summary controls](docs/mental-models.md).

### Fixed

- Reuse Hermes's provider scrub for the bounded planner capsule before Jev decisions, auxiliary
  rewriting, and input capture, including ordinary text beginning with `data:`. Current/history text
  shares the host's token learning; older hosts retain Better's existing narrow redactor. This is
  best-effort credential redaction, not arbitrary-secret detection.
- Normalize planner reservations independently to match the host's provider-prefetch query, avoiding
  lost skip/reuse/recall handoffs after host redaction or skill-scaffolding extraction. Preserve
  consume-once behavior, direct-recall fallback, and applied/unapplied/shadow rewrite semantics.

### Maintenance and validation limits

- Update locked `multidict` to **6.9.1** for **CVE-2026-104874 / GHSA-54p9-h82j-f925**. A plugin lockfile
  does not upgrade Hermes's selected host environment or replace already imported dependencies;
  verify the actual runtime and handle any required host update/restart separately.
- Update CI/auditing tools to `uv` **0.12.18** and Semgrep **1.179.0**, allowing patched PyJWT
  resolution. Application-runtime and scanner-toolchain audits remain separate; no advisory is suppressed.
- Keep required Linux CI on the reviewed Hermes commit with Python **3.11–3.13**, and keep the
  separately scheduled/manual Python **3.14** moving-Hermes and isolated live lanes. Focused v0.22.0
  planner/handoff checks passed, but known installer/redaction/scanner fixture differences remain in
  its full suite. This snapshot does not claim an all-green latest-Hermes suite, new live synthesis
  quality/cost evidence, or a production migration/restore proof. See [compatibility](docs/compatibility.md).
- Preserve existing text-path support and opt-in policy. New binary and summary/page capabilities
  remain off by default; enabling backend synthesis still requires deliberate data/cost review.

## 0.7.1

Optional source-only snapshot for the standard Hermes Git plugin. This release does not publish
wheel/sdist assets or a PyPI package, deploy the plugin, or change existing opt-in defaults.

### Added

- Add the default-off `better_hindsight_mental_models` pilot for exact Hindsight 0.10.0/0.10.2:
  bounded fixed-bank `list`, `read`, `create`, and `status` under the existing principal policy.
  Reads reuse generated summaries without another reflect synthesis. Creation requires a separate
  opt-in, refuses configured tag scopes, reconciles stable question IDs, and disables auto-refresh
  and traces. Queued creation is not success: check the operation, then read and verify the content.
  No refresh/edit/delete, scheduler, automatic write retries, or cross-process quota is added.
- Support exact Hindsight 0.10.2 alongside 0.8.5, 0.9.1, 0.9.2, and 0.10.0. Both 0.10 versions
  require server-side `HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base`; their default tokenizer and
  unreviewed patch releases remain unsupported. Keep Better's existing HTTP adapter, packaged
  tokenizer, and runtime dependency ranges.

### Fixed

- Keep newly generated mental-model IDs within Hindsight's 64-character history limit so
  asynchronous generation can complete on 0.10.0 and 0.10.2. Existing overlong IDs remain readable
  and count toward the allowance; they are not automatically renamed, migrated, or deleted.
- Classify passive outbox inspection failures without treating SQLite contention as an empty queue;
  retry only transient inspection contention in tests. Close provider fixtures before removing
  their temporary directories to avoid background sender races.

### Validation and maintenance

- Add Python 3.14 metadata and move current-Hermes canary/live lanes to 3.14, retaining
  the reviewed Python 3.11–3.13 pinned-host lanes. Extend application-runtime auditing to 3.14
  without changing runtime dependency ranges. Adapt integration fixtures to current Hermes's
  tool/client lookup sites, bounded host loader threads, and interactive dependency consent;
  provider behavior and strict no-network/no-sender assertions remain unchanged.
- The local Python 3.14.6 suite against Hermes `234badf4012af380d23c91eae55d045a69c69ffb`
  passed **1422 tests**, with the explicitly gated live test skipped. Prior live proofs below
  do not establish live compatibility for this newer host; rerun the isolated live matrix.
- Extend the scheduled/manual isolated live matrix to 0.10.2 and require mental-model
  create/status/read/reuse on both 0.10 versions. Prior isolated proofs used real local
  embeddings/reranking and the official mock LLM, covering tokenizer boundaries, durable
  retention/replay, recall, missions, reflection, mental-model persistence, and cleanup.
  This is synthetic lifecycle compatibility evidence, not hosted-LLM quality/cost evidence,
  a production migration/restore rehearsal, or authorization to deploy. Backend generation work
  may continue after local timeouts; 0.10.2 refresh defaults can change cost. See
  [compatibility](docs/compatibility.md#exact-hindsight-0102-source-audit).
- Update the locked `urllib3` dependency to 2.8.0. Separate required application-runtime audits
  from nonblocking CI/scanner/auditor dependency audits. The known Semgrep/PyJWT scanner-toolchain
  audit failure remains visible and is not an application-runtime finding or an all-green security
  claim; no advisory is suppressed. See [security audit scope](docs/github-security.md#security-domains).

## 0.7.0

Optional snapshot for deployment identification after the post-0.6.2 planner changes;
this version does not establish a permanent Hermes compatibility matrix.

### Added

- Default-off private planner evaluation captures bounded cleaned conversation inputs, decision
  metadata, rewrite observations, and effective retrieval queries (not retrieved memory bodies).
  Profile-local files are sensitive, best-effort observations, not correctness labels; capture
  is bounded and can drop under load or at shutdown.

### Changed

- Remove the combined LLM decision/rewrite planner and its route selector. Jev is now the
  sole decision path; remove `planner.route` from existing configurations. The rewrite-only
  auxiliary task retains its existing key. Independent rewriting (`false`/`true`/`shadow`),
  planner modes, ordinary first-turn bypass, bounded direct fallback, and private evaluation remain
  supported. Planning defaults to `off`, rewriting to `false`. `true` applies a validated rewrite
  only in active mode; `"shadow"` observes without applying. A Jev `skip`/`reuse` in active mode
  avoids rewriting and Hindsight. Planner failure is not a skip and preserves direct recall.
- Jev sends a bounded cleaned conversation capsule to OpenRouter's decisions API; optional rewriting
  sends context through the Hermes auxiliary model route. Cleaning is not outbound credential
  redaction. Disabling private capture does not disable these requests, Hindsight query egress,
  or provider charges. Local deadlines and output bounds are not complete backend cost caps.
- Suppress automatic recall in active planner mode for exactly matched trusted current-row
  `delegation_closeout`/`internal_notification` metadata, including supported gateway timestamps
  and first turns. Exclude typed internal history from planner inputs. Shadow mode still recalls;
  off mode, explicit tools, and retention are unchanged. Missing/ambiguous provenance, summary
  carriers, multimodal rows, and unsupported timestamps retain ordinary behavior: this is not
  universal internal-turn exclusion and never infers provenance from text.

- Support exact Hindsight 0.10.0 in server-side `cl100k_base` compatibility mode, preserving
  support for 0.8.5, 0.9.1 and 0.9.2. The new server's default `o200k_base` tokenizer remains
  unsupported; no Better runtime dependency or tokenizer changes are required.
- Extend isolated live proof and the scheduled/manual CI matrix to 0.10.0, including a real
  tokenizer-boundary check, reflection adapter decoding, durable retention/replay and cleanup.
  Use digest-pinned PostgreSQL 18.4 / pgvector 0.8.5 and curl-independent readiness probes.

### Fixed

- Publish the Jev gate before observational rewriting and run shadow rewriting in one process-shared
  daemon slot without a waiting queue. Busy or late observations cannot delay recall or change its
  decision; an uncooperative host may still occupy the slot and incur model/retry cost.
- Use version-appropriate bank listings for live-test existence and ownership checks instead of
  the `/profile` endpoint removed in 0.10.0; validate pagination before claiming absence.
- Check useful automatic recall and typed explicit recall on their respective public surfaces.

## 0.6.2 - 2026-09-07

### Changed

- Require `aiodns` so HTTP deadlines also bound DNS resolution without waiting for a system-resolver executor during event-loop shutdown.

- Expanded the supported tokenizer range through `tiktoken` 0.14 and aligned the host-facing plugin
  manifest, package metadata, lockfile, installation guide, and contract tests.

### Fixed

- Pack adjacent retention paragraphs into bounded documents instead of emitting one request per
  paragraph after an oversized turn; retain existing semantic-unit and queue-capacity checks.
  Count escaped bytes incrementally to keep packing linear for many short paragraphs.
- Treat fresh error-free in-flight sends as healthy while preserving alerts for retries, missing
  sender ownership, stale work, and destination mismatches.
- Normalize skill-expanded planner queries using Hermes's instruction extraction, skip trivial
  prompts, and fall back to direct recall on planner failure in both shadow and active mode.
  Ignore non-text history before calling the host skill-message extractor.
- Bound canary health/version/cleanup HTTP requests by total deadlines and report the exact
  synthetic document ID when cleanup fails.
- Carry the runtime shutdown deadline through client close and event-loop join, preserving
  unsettled-operation safety; share the existing capped retry-delay calculation.
- Report unconfigured mission fields as `unmanaged`, so checks of a partial configuration succeed
  when its managed field matches.

## 0.6.1 - 2026-09-06

### Changed

- Bypass context-aware planning on Hermes-identified first turns and preserve ordinary direct-query recall;
  first-turn rewriting remains excluded until retrieval-quality evaluation demonstrates a benefit.

## 0.6.0 - 2026-09-05

### Added

- Added a default-off context-aware automatic-recall planner that runs through Hermes's public
  `pre_llm_call` and `ctx.llm` plugin surfaces, chooses `skip`, `reuse`, or one self-contained recall
  query from bounded ordinary user/assistant history, and hands the decision to the memory provider
  through a profile-keyed, short-lived process-local reservation registry. After validating current
  session/turn identity, every hook clears that session's prior plans before checking whether the current
  payload is plannable. Queries above the planner's absolute maximum skip planning before hashing. Pending
  reservations fence out late hook workers and are removed on provider-query mismatch; consumed turn IDs
  remain bounded tombstones so hook retries cannot republish them. Publication deadlines are sampled and
  enforced while holding the registry lock. Queued Hermes session rotations are
  bridged from the exact active parent for only that top-level turn; subagent lineage is excluded, stale
  callbacks are ignored, and provider initialization, identity updates, mailbox rebinding, and shutdown are
  serialized. Bounded pending and stale-parent state retain out-of-order descendants until their parent
  arrives. Legacy branch-preview SQLite settings remain loadable but no longer configure the handoff. The runtime does not mutate those
  paths; the documented upgrade requires stopping profile users before explicit offline file cleanup.
  Shadow mode records only safe action/latency metadata. Missing, stale, or mismatched handoff state
  preserves direct current-query recall. In active mode, a planner timeout, exception, or invalid result
  finalizes a bounded `skip` while the reservation remains. The atomic publication deadline rejects late
  model-derived `recall` or `reuse` decisions without blocking that deterministic failure policy.

### Changed

- Replaced the provider-specific automatic-recall markers with the provider-neutral
  `RECALLED_MEMORY_EVIDENCE` envelope, while continuing to strip legacy envelopes from recall
  queries during migration.
- Removed Hindsight's `type` label from automatic recall records to reduce repeated model-facing
  metadata. Explicit `better_hindsight_recall` results continue to include the type when available.

## 0.5.0 - 2026-09-01

### Added

- Added a weekly and manually dispatchable isolated live CI proof against the digest-pinned Hindsight
  0.9.2 release image and current Hermes `main`, using an ephemeral datastore and deterministic mock LLM
  while recording exact Better, Hermes, and Hindsight identities and exercising mission round-trip and
  real-service error mapping alongside retain, restart recovery, recall, and cleanup.
- Added default-off `better_hindsight_reflect`, a fixed-bank, principal-authorized, read-only model
  tool with independent query, deadline, raw-response, decoded-text, and serialized-output bounds.
  It returns only redacted Hindsight synthesis inside the existing untrusted historical-evidence
  envelope and exposes no caller-selected destination, tags, policy, trace, or source payload.
- Added deterministic reflection contract coverage for the shared Hindsight 0.8.5/0.9.1/0.9.2
  endpoint and minimal request/response fields.
- Added explicit support for Hindsight API version 0.9.2 after review of Better's narrow HTTP
  contract and an isolated live retain, outbox restart recovery, recall, replay, and cleanup proof.
- Added contract coverage confirming Better continues to omit the optional 0.9.2 retain
  `resolve_entities` field.
- Added a strict privacy-preserving recall-quality evaluator with a synthetic regression fixture and a
  read-only comparison mode that changes only `prefer_observations`.
- Added a release-gated, public-safe bundled-vs-Better provider shadow benchmark with separate owned
  disposable banks, aligned synthetic corpus/missions/policies, aggregate quality and latency metrics,
  bounded host fail-open evidence, immutable source/model/build identities, and verified cleanup.
- Added an owner-only historical-query collector and private live-response capture so real-bank
  evaluations can be labeled and scored without committing or printing queries, recalled text, IDs,
  or labels.

### Fixed

- Enable SQLite `secure_delete` on every outbox writer connection so confirmed-row deletion
  overwrites payload cells in the live database, document the remaining storage and backup residue
  boundary, and correct the outbox journal-mode description from WAL to the actual rollback journal.
- Reduced model-facing output to actionable state: recall omits internal score and source-count
  metadata, explicit recall returns structured memories, retain returns one canonical local-admission
  outcome, and status no longer exposes operator-only diagnostic records or healthy-path internals.
- Report the active standard Git plugin commit in passive status by reading Hermes installation
  metadata, with a read-only local checkout fallback for legacy installs.
- Register the recall trust policy through Hermes's cache-safe plugin system-prompt section when
  available, while retaining the provider-block fallback for older or generic host contexts. This
  keeps automatic recall evidence governed when model-facing memory tools are disabled.
- Remove later exact duplicates from automatic and explicit model-facing recall after redaction,
  Unicode compatibility normalization, and whitespace collapsing while preserving first rank and
  distinct occurrence metadata.
- Make recall formatting linear in emitted JSONL bytes and apply one deadline across query
  projection, network/decode, redaction, and formatting. Bound recall response bytes, result and
  nested-collection counts, and per-record input before synchronous processing.
- Preserve retained-event occurrence time and repeated-event identity across delayed delivery and
  restart retries while continuing to deliver legacy pending v1 rows safely.
- Replace arbitrary UTF-8 byte slicing with independently decodable role/paragraph-bounded retained
  records, including common blank-line conventions; reject unusable enabled segment limits at
  configuration and reject admissions when a semantic unit still cannot fit.
- Bound automatic segment construction by the configured queue row limit, validate one-row envelope
  feasibility and aggregate byte capacity for the complete smallest segmented event, and reject
  surrogate tags through the sanitized configuration boundary.
- Bind timestamp-bearing retained records to a distinct v2 payload/fingerprint so pre-v2 senders cannot
  claim them while upgraded senders continue to drain exact legacy v1 rows.
- Preserve model-retain retry idempotency with a stable model-memory identity and repeat optional context
  on every split content record instead of retaining a standalone context-only document.

## 0.4.0 - 2026-08-22

### Added

- Added `better_hindsight_retain`, an agent-oriented write tool that accepts self-contained durable
  content plus an optional context label and reuses the authorized redacted SQLite outbox path. Its
  structured result reports local admission separately from asynchronous remote delivery.
- Added `better_hindsight_status`, a no-argument passive health tool combining outbox state with
  bounded query-free diagnostic summaries; it makes no remote call and cannot replay captured queries.

### Fixed

- Bounded model-directed retention before segment hashing with explicit content, context, and
  canonical-segment limits, preventing pathological small segment settings from turning one rejected
  tool call into unbounded construction work.

## 0.3.2 - 2026-08-21

### Added

- Automatic recall now uses Hermes's deterministic memory indicator to report the number of
  memories actually injected after Better Hindsight's output-byte bound is applied.

## 0.3.1 - 2026-08-21

### Added

- Added a prominent Quick Start and corrected contributor setup against the current rolling Hermes
  checkout.
- Added a balanced functionality comparison with Hermes's bundled Hindsight provider.
- Documented and regression-tested the profile boundary: separate profile processes are supported,
  while multiple Better-enabled profiles in one multiplexed gateway fail open.

### Changed

- Expanded the supported tokenizer range through `tiktoken` 0.13 and aligned the host-facing plugin
  manifest, package metadata, lockfile, installation guide, and contract tests.
- Expanded the development build range through `setuptools` 84.
- Made profile configuration, outbox, and diagnostics isolation explicit, including guidance to use
  distinct Hindsight banks when remote memory must remain separate.

### Fixed

- The development lock now actually resolves `tiktoken` 0.13 instead of widening only the project
  constraint.
- Standard Git-plugin installation now passes Hermes 0.20.5's default repository security scan;
  contributor rules and synthetic test fixtures no longer resemble scanner-reserved persistence or
  credential patterns, and a compatibility test guards the install-time verdict.

## 0.3.0 - 2026-08-16

### Added

- Added opt-in bounded local capture of exact projected queries and credential-free request parameters
  for slow or failed recalls, plus operator list/replay commands that use Hindsight's existing trace
  response to report privacy-safe phase timings and candidate-collection counts.
- Diagnostic replay results are saved back to the private record while ordinary logs and command output
  remain query-free. This is a plugin-only best-effort mechanism; timed-out server phases are available
  only when a later trace-enabled replay completes.

### Fixed

- Diagnostic listing now reports unreadable or corrupt stores as unavailable instead of empty, and
  replay rejects captured request data that no longer exactly matches the current typed recall policy
  before making a network request.

## 0.2.3 - 2026-08-14

### Fixed

- Recall query projection now enforces Hindsight's `cl100k_base` input-token ceiling in addition to
  the existing character ceiling, preventing long token-dense queries from being rejected with HTTP
  400 while preserving bounded head-and-tail context.

## 0.2.2 - 2026-08-14

### Added

- Added explicit support for exact Hindsight API version 0.9.1 after contract review and a live
  retain, restart recovery, recall, stable replay, and cleanup proof against the official image.
- Added regression coverage for the optional 0.9.1 `source_facts_truncated` recall field and the
  optional retain `operation_id` request field.

### Changed

- The canary accepts only the supported Hindsight API versions 0.8.5 and 0.9.1 and reports the
  observed version.
- The isolated live proof requires an explicit expected Hindsight version.

### Fixed

- The isolated live proof now copies the complete self-contained plugin payload into its temporary
  Hermes home and finalizes the runtime module actually loaded by Hermes.

## 0.2.1 - 2026-08-14

### Fixed

- Standard memory setup can now discover the provider before Hermes installs the manifest-declared
  `aiohttp` dependency. The HTTP dependency is imported only when the runtime client is created.
- Contributing commands use the self-contained top-level package layout rather than the removed
  `src/` tree.

### Changed

- Release metadata now identifies final releases as production/stable.
- Gateway guidance distinguishes installation from a separately authorized normal restart of an
  already-running process.

## 0.2.0 - 2026-08-14

### Changed

- Converted Better Hermes Hindsight into a self-contained standard Hermes Git plugin.
- Replaced the custom release installer with `hermes plugins install` and `hermes memory setup`.
- Bundled the implementation with the plugin entry points so no second package installation is
  required.
- Removed the dedicated installation launcher and all deployment-isolation requirements.
- Changed source layout from `src/better_hermes_hindsight` to the repository-root plugin package.

### Fixed

- Plugin loading no longer depends on an independently installed Better Python distribution.
- Source identity now comes from the self-contained plugin version rather than unrelated installed
  package metadata.

## 0.1.0a5 - 2026-08-14

### Fixed

- Release installation now tolerates an unchanged set of unrelated, pre-existing Hermes
  environment dependency incompatibilities while still rejecting any conflict introduced by
  Better.

## 0.1.0a4 - 2026-08-14

### Changed

- Replaced the `hindsight-client==0.8.5` runtime dependency with a narrow asynchronous HTTP adapter for the four Hindsight 0.8.5 operations Better uses.
- Better can share Hermes with bundled `hindsight-client==0.6.1` without importing that SDK.
- Added privacy-safe per-operation adapter outcomes, lifecycle diagnostics, precise sender/recall
  reasons, broader low-noise watchdog coverage, and an adapter-backed E2E canary.

### Fixed

- HTTP failures, malformed or oversized JSON, cancellation, and response-schema errors preserve Better's bounded fail-open and durable-retry behavior without exposing raw service errors.

## 0.1.0a3 - 2026-08-13

### Fixed

- Canary now accepts Hindsight 0.8.5 synthesized recall text while still requiring the exact source document ID and unique canary tag.

## 0.1.0a2 - 2026-08-13

### Added

- Bounded read-only `better_hindsight_recall` model tool that reuses the configured automatic-recall policy without exposing caller-selected banks or writes.
- Degraded/non-zero operator status when destination-mismatched outbox rows cannot be delivered safely.

### Changed

- Replaced exact Hermes commit/release assertions with behavioral testing against the intended current checkout.
- Reduced CI to the maintained Python runtime tested against current Hermes `main`.
- Development continues to follow rolling Git commits.
- Simplified development documentation, isolated live validation, and repository tests.
- Removed canonical-plan hashes, release-gate prose contracts, historical compatibility blockers, and version bumps as a per-commit requirement.

### Fixed

- Generic Hermes doctor registration no longer mistakes the exclusive memory-provider bridge
  for a general plugin failure.
- Public installation does not require private repository access.

## 0.1.0a1 - 2026-08-10

### Added

- Current-query, fail-open recall through Hermes's memory-provider lifecycle.
- Opt-in redacted turn retention with bounded SQLite admission, asynchronous delivery, stable replace-mode replay, and reconstructable segmented source metadata.
- Passive status diagnostics and confirmation-gated mission management.
- Thin root bridges for Hermes Git-plugin discovery and CLI registration.

### Known limitations

- External/self-hosted Hindsight 0.8.5 only.
- Linux/POSIX, one principal, one static bank, and normal Hermes loop only.
- Better and bundled Hindsight need incompatible client SDK versions in one interpreter.
- No model-facing writes/reflection, migration framework, automatic deletion, Windows sender election, or exactly-once guarantee.
