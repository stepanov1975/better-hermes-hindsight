# Installation

Better Hermes Hindsight is a standard, self-contained Hermes memory plugin. It installs into the
currently active Hermes configuration and uses Hermes's normal plugin lifecycle. It does not need a
separate profile, Python environment, package installation, launcher, or custom gateway startup
procedure.

## Prerequisites

- Hermes installed and working on its required Python (3.14 for current Hermes;
  Better also supports 3.11–3.13 with the reviewed older host);
- an external service on one of the [supported Hindsight releases](compatibility.md#hindsight-compatibility);
- for supported 0.10.0+ releases, **server-side** `HINDSIGHT_API_TOKENIZER_ENCODING=cl100k_base` before startup;
  the default `o200k_base` is unsupported (see [compatibility](compatibility.md));
- `git` available for Hermes's Git-plugin installer.

The plugin declares `aiohttp>=3.14.1,<4`, `aiodns>=4.0.4,<5`, and `tiktoken>=0.12,<0.15` in `plugin.yaml`. Hermes checks
and installs declared memory-plugin dependencies through its normal memory setup command. Better
uses `tiktoken` for bounded recall and reflection query projection; it does not import or
replace Hermes's bundled Hindsight client.

The official `cl100k_base` encoding table is packaged with Better and verified by SHA-256 before
use. Tokenizer initialization therefore does not depend on a first-use download from an external
encoding service.

## Install

Run the standard Hermes plugin commands:

```bash
hermes plugins install --enable stepanov1975/better-hermes-hindsight
hermes memory setup better_hindsight
hermes plugins enable better_hindsight
```

Accept current Hermes's dependency-preparation prompts. The first two commands acquire the plugin,
install/check its dependencies, and select `better_hindsight` as the memory provider. On modern
Hermes, `install --enable` can select that provider without enabling generic plugin hooks.
The final, idempotent `plugins enable` command separately admits the standalone planner companion
and preserves other plugin selections. Its hook remains inert while the default `planner.mode`
is `off`; this does not enable planning, reflection or retention. No custom installer or additional
runtime is involved.

### Multiple Hermes profiles

Repeat installation, selection, configuration, and verification for every profile that should use
Better. For example:

```bash
hermes -p coder plugins install --enable stepanov1975/better-hermes-hindsight
hermes -p coder memory setup better_hindsight
hermes -p coder plugins enable better_hindsight
hermes -p coder better_hindsight status
```

Multiple Better-enabled profiles are supported when their CLI or gateways run as separate processes.
Give each profile a distinct `bank_id` unless their remote memories are intentionally shared. Do not
select Better in more than one profile routed through a single gateway with
`gateway.multiplex_profiles: true`; Better owns one exact runtime per process and later profile
initializations fail open. See [compatibility](compatibility.md).

The plugin does not create a Hindsight bank, store a credential, enable retention, start or restart
a gateway, or schedule its optional canary and watchdog.

## Configure

Create the Better Hindsight configuration under the same Hermes home used by the rest of the
current installation. Configure the endpoint, bank, and API-key environment variable as described in
[configuration](configuration.md). A private agent uses Hermes access settings without a separate
memory allowlist. Keep `planner.mode="off"`,
`reflect.enabled=false`, and `retain.enabled=false` initially.

## Verify before retention

```bash
hermes plugins list
hermes config get memory.provider
hermes better_hindsight status
hermes better_hindsight missions check
```

The plugin should appear as installed, and `memory.provider` should be
`better_hindsight`. General-plugin enablement is required only for the optional planner companion; the
memory-provider path remains separately selected through `memory.provider`. An absent outbox is reported
as `uninitialized`; that is normal before the first admitted retained turn.

Verify one synthetic recall against the configured Hindsight bank. Then explicitly enable
reflection only if the profile needs Hindsight synthesis and the service's LLM/cost policy has been
reviewed; test it with a synthetic query and no private data. Enable retention separately and verify
one synthetic completed turn reaches that bank. A non-zero status caused by destination-mismatched
rows is degraded and must be inspected rather than ignored.

## Update

Use Hermes's standard plugin update command:

```bash
hermes plugins update better_hindsight
hermes plugins enable better_hindsight
hermes memory setup better_hindsight
hermes better_hindsight status
```

The explicit enable step is required for installations created before the standalone planner companion
was added; update preserves existing enablement state and does not opt an older installation in.

If upgrading from a pre-0.2.0 installation that copied only bridge files, replace it once with the
standard Git plugin:

```bash
hermes plugins install --enable stepanov1975/better-hermes-hindsight --force
hermes memory setup better_hindsight
```

Updating the plugin does not migrate or delete Hindsight banks, drain or delete the local outbox,
or restart Hermes. Verify status and one synthetic recall before restarting normal use.

## Remove

Select another memory provider before removing Better:

```bash
hermes memory setup hindsight
hermes plugins remove better_hindsight
```

Removing the plugin does not delete its configuration, outbox, or remote memories. See
[rollback](rollback.md) before deleting any preserved state.
