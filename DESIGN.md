# Design

## Purpose

Better Hermes Hindsight is an unofficial memory provider optimized for one practical deployment: a Linux Hermes installation using a supported external Hindsight service. It aims to improve recall timing and retention reliability without modifying Hermes core.

“Better” is contextual, not universal. Bundled Hindsight remains preferable when embedded/cloud
operation, broader caller-controlled reflection, dynamic routing, or minimum maintenance is more
important.

## Goals

- Recall relevant memory for the current query before the model call.
- Bound recall time, input projection, output size, and exposed record fields.
- Treat recalled content as potentially stale, untrusted historical evidence.
- Keep automatic retention optional and off the remote network path of the Hermes callback.
- Persist admitted retained turns locally and retry them after restart.
- Keep model authority narrow: bounded recall, default-off read-only reflection, opt-in durable
  retention admission, and compact passive queue status only.
- Keep destination and mission changes explicit and operator controlled.
- Preserve straightforward rollback to bundled Hindsight.

## Non-goals

- Embedded or cloud Hindsight lifecycle management.
- Multi-user routing or dynamic bank templates.
- Multiplexed multi-profile Better runtimes in one Hermes process.
- Remote diagnostic replay, policy changes, or caller-selected banks/tags/reflection controls.
- Previous-query background recall.
- Bank migration, pruning, deduplication, reconsolidation, or remote rewind.
- Windows support, hot reload, or general process supervision.
- Exactly-once delivery.
- Recovering Hermes callbacks that the host never invokes.
- Inferring turn provenance from message text.

## Data flow

### Recall

1. When planner mode is `shadow` or `active`, the standalone companion's `pre_llm_call` hook bypasses
   ordinary Hermes-identified first turns so the provider performs direct-query recall. Exact current-row
   host metadata for [recognized notifications](docs/configuration.md#typed-internal-messages)
   instead supplies a deterministic `skip`
   without Jev or rewriting, including on first turns; shadow still recalls and off remains unchanged.
   Missing or ambiguous provenance fails open, never inferred from text. On later ordinary turns it
   excludes trivial prompts and strips skill scaffolding using Hermes's own query normalization. It
   builds a bounded capsule from that user instruction and a capped scan of clean user/assistant
   `content` fields. Provider-expanded sidecars are ignored, user-authored marker text is preserved, and
   compact serialization is rejected if it exceeds its derived UTF-8 byte ceiling. The hook asks Jev for
   `skip`, `reuse`, or `recall`. Optional applied/shadow rewriting uses host-owned `ctx.llm`
   only after `recall`, within the same remaining deadline. Typed internal history is excluded.
   Applied rewriting is synchronous. Observational rewriting runs after gate publication in a single
   process-shared daemon slot with no queue or shutdown join. Busy admission drops observations; an
   uncooperative host occupies only that slot. The worker preserves contextvars and capture correlation,
   never mutates the mailbox, and validates late results only as timeout observations.
2. After verifying that Better recall is active for the exact session, the hook reserves that turn's
   source-query digest in a short-lived profile-keyed process-local registry. It never stores the conversation
   capsule, and it finalizes the reservation with only the action and optional rewritten query.
3. Hermes invokes the normal Better provider prefetch. The provider atomically consumes at most one
   matching session/query plan and also cancels a still-pending reservation, fencing out an abandoned
   late hook thread. Shadow or missing/invalid handoff state preserves the original current query,
   while active `skip`/`reuse` returns without a Hindsight request.
4. The provider verifies enabled context and principal policy, then projects and bounds the selected
   query by characters and by Hindsight's exact `cl100k_base` input-token rule, preserving bounded
   head-and-tail context.
5. The async client performs one deadline-bounded Hindsight recall.
6. The formatter projects allowlisted fields, redacts likely credentials, removes later exact
   duplicates using normalized model-facing text plus identical occurrence metadata, frames records
   as untrusted evidence, and enforces the output-byte limit.
7. Errors and timeouts return no external context rather than failing Hermes. Missing, stale, or malformed
   handoff state preserves direct current-query recall. A shadow planner failure does the
   same in both shadow and active mode: timeout, exception, or invalid model output cancels the
   reservation and preserves direct recall. The atomic publication deadline rejects every late
   model-derived decision, including `skip`.

Hermes may import the standalone companion and exclusive memory provider under distinct module names,
but both execute in the same interpreter. A stable private `sys.modules` registry therefore provides the
shared process-local handoff without durable or cross-process coordination. The provider owns an opaque
activation token and its public `on_session_switch` callback rebinds that token across
branch/resume/reset/compression rotations. If Hermes has queued that callback behind old-session extraction,
the first top-level child-session planner hook atomically bridges the exact active parent for that turn;
subagent lineage is explicitly excluded, stale callbacks whose expected parent no longer owns the activation
are ignored, and the delayed callback is otherwise idempotent. The provider serializes each mailbox rebind
with its local session update, initialization, and shutdown so concurrent callbacks cannot restore or move
identity backward; bounded pending and stale-parent state retain an out-of-order descendant until its parent
arrives. Same-session reset or rewind clears plans. Exact profile, session, and current-query identity plus
monotonic expiry, an atomic publication deadline, and consume-once deletion prevents a consumed, late, or sibling plan from leaking into a later
turn. After validating current session/turn identity, every hook clears that session's prior plans
before configuration or model work, so an early return cannot expose an older plan. Ordinary queries above the planner's
absolute maximum skip planning before hashing. Hermes acquires its conversation-scoped turn lease before
this hook, so same-session turns cannot overlap. Deadline and expiry clocks are sampled only while holding
the registry lock. Missing state falls back to direct-query recall, and process exit removes all handoff state
automatically.
Earlier branch-preview revisions wrote planner decisions to SQLite. The runtime deliberately leaves that
legacy path untouched because an install may coexist with a still-running old gateway. Upgrading operators
must stop every Hermes process using the profile, remove the database and sidecars offline, and then remove
the obsolete planner keys.

The model-facing `better_hindsight_recall` tool reuses this configured path and returns structured
records without internal ranking or source-count telemetry. It cannot select a different bank,
destination, principal, or retention policy.

The default-off private evaluation capture is separate from routing. It writes bounded, redacted
stage evidence under the profile home, including the exact bounded input capsule except credentials.
A bounded process-local daemon queue moves filesystem work off the planner/provider path; queued
stages may drop under load or on process exit, and shutdown never waits for this writer.
An opaque owner ID follows only a matched mailbox reservation; storage failures cannot supply or
alter decisions. Independently committed stages preserve valid gate evidence when observational
rewriting fails or returns late. Captures contain no retrieved memory bodies and are not ground truth.
See [capture policy](docs/configuration.md#private-planner-evaluation-capture).

### Reflection

1. The model explicitly calls `better_hindsight_reflect`; reflection is never automatic and remains
   disabled unless the operator opts in locally.
2. The provider verifies the same exact principal policy and projects the query under independent
   character and token limits.
3. One deadline-bounded request uses the configured bank, budget, final-answer token target, tags, and
   tag mode. The caller cannot select an endpoint, bank, mission, policy, trace, response schema, or
   source payload.
4. The client enforces a raw response-byte cap and accepts only one bounded non-empty text field.
5. The formatter redacts the synthesis, keeps marker text inside one serialized JSONL record,
   truncates only its text field, and returns that complete record inside the normal untrusted
   recalled-memory-evidence envelope, while the serialized outer tool response has its own byte cap.
6. Timeouts and malformed, empty, oversized, or exceptional responses become one sanitized unavailable
   result; the provider does not retry agentic reflection automatically.

Reflection is read-only with respect to Hindsight bank memory, but it invokes Hindsight's configured
LLM and may create service-side audit/usage records. Better's local timeout and output limits do not
bound all server-side model work or cost; deployments must configure the corresponding Hindsight
iteration, context, wall-time, and completion-token limits.

### Mental-model pilot

The default-off `better_hindsight_mental_models` schema exposes only list/read/create/status.
It shares existing provider principal authorization, fixed destination, runtime deadline, and HTTP
transport. Reads/status and creation have separate opt-ins; scoped recall/reflect configuration is
refused because the supported mental-model direct-ID/list contracts do not preserve those tag boundaries. A version
check occurs only on explicit pilot calls, never automatic recall.

`mental_models.py` projects bounded metadata/content inside untrusted evidence framing, with no
reflect traces. Creation reconciles a deterministic scoped question ID, checks a complete bounded
metadata inventory against the total-bank allowance, and sends one explicit no-auto-refresh
payload. A lock and bounded process-local reservations in the shared runtime serialize ordinary
local creates and reserve ambiguous submissions. There is no new SQLite job framework, scheduler,
refresh/edit/delete tool, background prefetch, automatic POST retry, or cross-process quota claim.
Queued operation status is not generated-content success; the model must read and inspect content.
See [pilot contracts and limits](docs/mental-models.md).

### Explicit multimodal memory

The default-off binary retain extension admits one immutable canonical envelope into the same SQLite
content column, with distinct `better-hindsight-multimodal-v1` schema and full destination/admission
policy fingerprint. Operator roots and count/decoded/encoded budgets bound regular-file snapshots;
Hermes file-read policy, descriptor-based no-symlink opens and file identity/change checks protect
admission. Ordered base64 blocks, hashes, safe file basename, context and fixed timestamp are persisted;
source paths are not metadata, and the sender never reopens source files. One transaction admits all
blocks or none. Existing text v1/v2 identity, capacity, sender locking and replay remain compatible.

An explicit binary send and opt-in attachment-aware recall/reflection probe the exact API version against the multimodal allowlist,
never on startup or default text reads. Older/unknown APIs receive no lossy caption-only fallback.
Synchronous replace-mode retries preserve the original ID/timestamp/bytes after ambiguous responses,
without claiming exactly-once delivery. Changed or disabled binary policy blocks pending binary rows.

Default-off read projections validate bounded fact attachment handles and bank-relative authenticated
routes independently; malformed metadata does not discard valid text. Chunk attachment sets are not
substituted for fact provenance. Reflection optionally requests facts, never tool-call traces, and
returns only bounded attachment handles alongside synthesis. All evidence stays redacted and untrusted;
no binary download/rendering tool or automatic upload retention is introduced. Binary contents cannot
be text-redacted and cross the configured model/provider boundary. See [multimodal](docs/multimodal.md).

### Retention

1. Hermes invokes `sync_turn()` after a completed turn.
2. The provider verifies retention, context, and principal policy. It skips confirmed machine-only
   notifications when current-turn metadata is available, without storing the supplied transcript.
3. It captures one local event ID and fixed-width UTC occurrence time for the automatic admission,
   redacts the turn, and builds either one complete turn record or role/paragraph-bounded records that
   are each independently decodable. Adjacent complete paragraphs are packed together up to the
   record budget, retaining their original separators within each pack. A semantic unit that cannot fit the configured exact UTF-8 byte
   limit rejects the whole admission instead of being split arbitrarily.
4. One SQLite transaction admits every segment or none, subject to configured limits. Configuration
   proves the complete smallest segmented event fits the aggregate byte capacity. The event time is
   persisted inside each record, so sender retries and process restarts retain the original occurrence.
5. A background sender claims due rows for the current destination fingerprint or the exact compatible
   legacy v1 schema/fingerprint pair.
6. Each new row uses the distinct `better-hindsight-turn-v2` payload/fingerprint identity, a stable
   document ID, synchronous Hindsight retention, and `update_mode="replace"`; a pre-v2 sender cannot
   claim timestamp-bearing v2 rows. The upgraded sender still delivers legacy pending v1 fragments with
   a null timestamp.
7. Confirmed rows are removed; unconfirmed rows are rescheduled with bounded backoff.

The model-facing `better_hindsight_retain` tool accepts one self-contained durable memory plus an
optional short context label. It marks the source as agent-selected rather than a direct user quote,
applies the same redaction and semantic segmentation path, repeats the context on every split content
record, and returns one canonical local admission outcome. A stable content-derived model-memory
identity makes an exact reconstructed call idempotent while it remains queued; automatic callback
occurrences remain random and distinct. The tool cannot override the configured bank, tags, scopes,
limits, or retry policy. Acceptance means the outbox transaction committed; remote delivery remains
asynchronous.

The model-facing `better_hindsight_status` tool projects the operator outbox snapshot into compact
healthy state or conditionally detailed degraded state. It performs no remote call; deployment and
diagnostic detail remain operator-only.

Durability begins only after admission commits. A network timeout may be ambiguous and cause a safe replace-mode replay; this is not exactly-once transport.

## Safety boundary

- The planner uses only bounded ordinary user/assistant text, treats it as untrusted data, and never
  stores the capsule; the process-local handoff retains only a source-query digest and small decision.
- API credentials come from the environment and are not part of destination fingerprints or persisted payload metadata.
- Reflection is explicit, default-off, fixed to the configured destination/policy, and returned only as
  untrusted generated evidence; full source records, traces, directives, and usage metadata are not
  exposed to the model. Separately opted-in attachment handles are bounded provenance only.
- Outbox rows bind to a credential-free fingerprint of endpoint, bank, schema, tags, and observation scopes.
- Rows for another destination remain blocked until an operator deliberately restores the old configuration or performs a separately reviewed recovery.
- Status is passive: it uses SQLite read-only URI opens, performs no application-owned schema
  creation, migration, queue recovery, or row writes, and must surface blocked work as degraded rather
  than healthy. SQLite may update existing SHM coordination state while reading active WAL content.
- Mission application requires `--confirm`, patches only allowlisted drifted fields, and verifies readback.
- Live tests use synthetic content and an isolated Hindsight environment, never production data.

## Deployment model

Better is a self-contained standard Hermes Git plugin. Its root manifest is standalone so Hermes's
general plugin loader can register the context planner; the same root entry point detects the separate
memory-provider collector and registers only the exclusive Better provider on that path. Each
Better-enabled Hermes profile may run in its own process with profile-local configuration, outbox, and
diagnostics. One process owns one exact Better configuration and runtime; another
profile in that process fails open rather than crossing the profile boundary. The root entry point and
`better_hermes_hindsight` implementation package are installed together by `hermes plugins install`;
no second package installation or runtime environment is part of deployment. Better implements its
narrow wire contract for [supported Hindsight releases](docs/compatibility.md#hindsight-compatibility) (supported 0.10.0+ releases require server
`HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base`) over `aiohttp` with cancellable `aiodns`
resolution, uses `tiktoken` for bounded recall
and reflection query projection, and does not import the Hindsight Python SDK, so the untouched bundled
provider remains available.

The Git commit is the working identity. A tag or version bump is optional and does not define compatibility. Validation records the current Better and Hermes commits and tests behavior against that checkout.

## Accepted limitations

The intended deployment is personal Linux/POSIX with one trusted local operator/principal, one bank,
one Better-enabled profile per process, one supported external Hindsight service, a stable
Hermes-home/outbox pathname topology, and the normal Hermes memory-provider lifecycle. Passive status
is an operational snapshot under that model, not a defense
against concurrent pathname replacement or an adversarial local writer. `codex_app_server`, universal
provenance beyond the typed notification exclusions, automatic migration/deletion, and cross-platform sender election are outside the initial
product. They do not block use in the intended environment.

## Explicit maintained summaries and Knowledge Pages

The default-off mental-model tool keeps its exact-version pilot and separate gates for
refresh and page reads. A narrow operator adapter owns definition PATCH/confirmed DELETE,
policy defaults, and page creation. No local scheduler, startup reconciliation, folder deletion,
body editing or automatic page migration is introduced. Policy is operator-owned; model callers
cannot widen bank/principal/tags or select triggers/budgets. Reads remain generated-untrusted,
redacted and bounded. Backend trees are unpaginated and explicitly bounded; byte-bounded browse
projections expose offset continuation over an unchanged tree. Page search is distinct from
standalone model inventory. Refresh validates the existing fixed retrieval/trace policy, submits
once, then reads bank/model-bound operation identity. Queued/completed acknowledgements are not
content verification. Edit/delete/page creation require exact readback, including absence and
page cascade checks. Mutations after uncertain responses are never automatically retried; finite
operator runtimes and process-local reservations are not durable job queues or global quotas.
See [mental models](docs/mental-models.md#operator-maintenance-and-knowledge-pages).
