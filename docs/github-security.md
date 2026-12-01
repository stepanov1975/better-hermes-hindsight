# GitHub security and repository hygiene

Better Hermes Hindsight uses lightweight controls for a public, Linux-only Hermes memory plugin that handles credentials, private recalled content, network requests, and a durable SQLite outbox.

## Automated checks

| File or GitHub feature | Purpose |
| --- | --- |
| `.github/workflows/ci.yml` | Tests Python 3.11–3.13 against the older reviewed Hermes commit, Python 3.14 against reviewed Hermes v0.23.0, and a scheduled/manual Hermes `main` compatibility canary. |
| `.github/workflows/security.yml` | Runs Gitleaks, actionlint, Semgrep, zizmor, and dependency audits. |
| `.github/workflows/release.yml` | Publishes an optional source-only snapshot after verified `main` CI when a new synchronized version has no existing tag. |
| `.github/dependabot.yml` | Maintains weekly Python and GitHub Actions pins with grouped updates and a cooldown. |
| `requirements-audit.txt` | Pins the minimal audit toolchain used under each supported Python version. |
| `requirements-ci.txt` | Pins the CI-only `uv` and Twine toolchain so Dependabot can maintain it. |
| `requirements-security.txt` | Pins the Python static-security scanners executed in CI. |
| `.gitleaks.toml` and `.semgrepignore` | Keep secret/static scans focused on tracked project content. |
| GitHub CodeQL default setup | Scans Python and GitHub Actions weekly without a duplicate checked-in workflow. |

All checked-in Actions use full commit SHAs, checkout credentials are not persisted, and default workflow permissions are read-only. Only the post-test source-snapshot job receives `contents: write`.

## Security domains

- **Source and workflow checks:** `Python static/security checks` runs Semgrep (`p/ci` and
  `p/secrets`) and zizmor. It remains required, alongside Gitleaks, actionlint, and CodeQL.
- **Application dependencies:** `Runtime dependency audit / Python 3.11`, `3.12`, `3.13`, and `3.14`
  audit the frozen `uv.lock` runtime export, without development dependencies or the project itself.
  These audit the application rather than the ambient scanner environment. The existing 3.11–3.13
  checks remain required; add the new 3.14 check to branch protection after its first hosted run.
- **CI and auditor dependencies:** `Toolchain dependency audit / <manifest>` separately audits
  `requirements-ci.txt` and `requirements-audit.txt`, including resolved transitive dependencies.
  These checks are not required by branch protection, but findings and execution errors still fail
  the jobs. All automated dependency audits run without advisory exceptions.

`requirements-security.txt` still supplies the required source scanners, but the separate
dependency-audit job for that manifest was removed in v0.11.0. This does not patch the scanner
dependencies or certify them as safe. The last audit reported advisories in Semgrep's `mcp`,
`opentelemetry-api`, and `wcmatch` dependencies. Triage scanner upgrades separately; for a manual
check, run `pip-audit --progress-spinner off -r requirements-security.txt` with the pinned audit
toolchain in an isolated environment. Scanner installation or execution failures still fail the
required source job. The retired exceptions and their rationale are archived in the
[v0.10.1 security policy](https://github.com/stepanov1975/better-hermes-hindsight/blob/v0.10.1/docs/github-security.md#approved-scanner-only-exceptions).

`tests/test_security_audits.py` runs the CI/auditor and runtime Bash recipes with test executables
to check inputs, absence of exceptions, and propagation of findings and execution errors.

## Repository settings

The repository should keep these settings enabled:

- dependency graph, Dependabot alerts, and Dependabot security updates;
- secret scanning and push protection;
- private vulnerability reporting;
- CodeQL default setup for Python and GitHub Actions;
- required full-length SHA pinning for Actions;
- read-only default workflow permissions;
- automatic head-branch deletion after merge; and
- protected `main` with strict required checks, conversation resolution, admin enforcement, and no force-push or deletion.

Required checks should match the emitted jobs after their first successful run:

- `Python 3.11 / Hermes pinned`;
- `Python 3.12 / Hermes pinned`;
- `Python 3.13 / Hermes pinned`;
- `Gitleaks`;
- `actionlint`;
- `Python static/security checks`;
- `Runtime dependency audit / Python 3.11`;
- `Runtime dependency audit / Python 3.12`;
- `Runtime dependency audit / Python 3.13`;
- `Analyze (python)`; and
- `Analyze (actions)`.

Keep the two `Toolchain dependency audit / <manifest>` checks out of the required-check list;
require the individual source and runtime contexts above, not an aggregate Security scans gate.
Workflow YAML does not configure branch protection: verify the emitted names in Settings → Branches
(or Rules → Rulesets) after rollout. Renaming a required source/runtime job requires a coordinated
settings change; the toolchain split preserves those names and requires no settings change when
protection already uses the list above. Review red toolchain jobs independently rather than treating
a mergeable pull request as an all-green security result.

The moving Hermes `main` canary is intentionally scheduled/manual rather than a pull-request requirement. This preserves early compatibility detection without allowing unrelated upstream changes to make an unchanged pull request nondeterministic.

## Optional source snapshots

The ordinary installation path remains `hermes plugins install --enable stepanov1975/better-hermes-hindsight`; PyPI and uploaded wheel/sdist assets are not publication targets.

After required tests pass on a `main` push, the release workflow:

1. validates synchronized version metadata and a nonempty matching changelog section;
2. exits successfully when that version already has a published release;
3. otherwise creates a draft tag/release at the exact verified commit;
4. verifies the tag target, final/prerelease state, and changelog-derived notes; and
5. publishes and reads the release back.

A tag without a release or a draft tag targeting another commit fails closed for operator review. Enable release immutability only after this workflow is merged and a no-op run against the current version succeeds.

## Local validation

```bash
uv lock --check
.venv/bin/python -m ruff check better_hermes_hindsight tests scripts __init__.py cli.py
.venv/bin/python -m ruff format --check better_hermes_hindsight tests scripts __init__.py cli.py
.venv/bin/python -m mypy
.venv/bin/python -m pytest -p no:cacheprovider

docker run --rm -v "$PWD:/repo" -w /repo \
  docker.io/rhysd/actionlint:1.7.12@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667 \
  -color

python -m pip install --requirement requirements-security.txt
zizmor .github/workflows
semgrep scan --config p/ci --config p/secrets --error --metrics=off .
```
