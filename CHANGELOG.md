# Changelog

All notable changes to this project are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). No
fabricated history — entries below `[Unreleased]` only exist once they are
part of a tagged release; this file was added during an OSS-hygiene pass and
does not retroactively reconstruct every prior release's notes (see `git log`
for the real commit history).

## [Unreleased]

## [0.6.0] - 2026-12-14

### Added
- `pysynthdata family [--json] [--inbox DIR] [--no-probe]`: which tools of the Data Pipeline
  Reliability & Quality family are installed (versions, what each covers, and any found on
  `PATH` that cannot run), which pipeline phases none of them covers, and each tool's newest
  report in the findings inbox. Every PAIF report carries the same view under
  `provenance.family` (`PAIF_FAMILY=0` leaves it out).
- `generate --paif PATH`: nullability and uniqueness checks, row counts per entity, constraint
  violations (`SYNTH.QUALITY.*`), low fidelity, row-count mismatches and differential-privacy
  spend. Part of the Data Pipeline Reliability & Quality family: findings are written as PAIF 1.0, the family's shared format, and with `PAIF_OUTPUT_DIR` set a copy goes to the family's inbox, where PyTaskWireCheck merges them.
- `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`,
  `docs/internal/ROADMAP_HONEST.md`, `.github/dependabot.yml`,
  `.github/ISSUE_TEMPLATE/bug_report.yml`,
  `.github/ISSUE_TEMPLATE/feature_request.yml`,
  `.github/pull_request_template.md`.
- CI: a `python-tests` job that builds the extension with `maturin develop`
  and runs `pytest python/tests` (previously CI built wheels but never ran
  the Python test suite). A `dependency-audit` job running `cargo audit`
  (unverified — this sandbox has no network access to crates.io/PyPI, so it
  has not actually been executed against the current dependency tree).
- CI: a `python-lint` job running `ruff check .`. Added because, after the
  E501 fixes above, `ruff check .` is genuinely clean under the project's
  configured ruleset (`select = ["E", "F", "W"]`) — verified `black --check`
  and `mypy` separately still have real, pre-existing debt (5 files need
  reformatting under `black`; 29 `mypy --strict` errors), so only `ruff` was
  wired into CI as a gate; `black`/`mypy` are left as documented, unenforced
  debt in `docs/internal/ROADMAP_HONEST.md`.

See `docs/internal/ROADMAP_HONEST.md` for what is and isn't implemented, and for
technical-debt items intentionally left unfixed in this pass.

### Fixed
- A release with no PyPI publishing method configured (no `PYPI_API_TOKEN` secret, no trusted
  publisher) now fails, saying what is missing. Before, it passed green with nothing on PyPI.
- `--faker` ran after the quality report and could overwrite keys, break constraints or duplicate
  unique fields while fidelity still read 1.0. Key and constrained fields are refused with a clear
  error, and unique fields use `Faker.unique`.
- `python/pysynthdata/__init__.py` `__version__` was hardcoded to `"0.4.0"`
  while `Cargo.toml`/`pyproject.toml` were both at `0.5.0`. Bumped to
  `"0.5.0"` to match.
- Fixed all 19 `ruff` E501 (line-too-long) findings flagged in
  `docs/internal/ROADMAP_HONEST.md`: 15 in `pysynthdata/_mcp_tools.py` (wrapped long
  MCP tool-schema dict literals and f-string error messages across
  multiple lines), 2 in `python/pysynthdata/api.py` (wrapped docstring
  `>>> ` example lines), 1 in
  `python/pysynthdata/scripts/post_install.py` (simplified an
  overly-defensive `hasattr` version-print example, since `__version__`
  is always set), and 1 in `python/tests/test_privacy_and_streaming.py`
  (wrapped a chained `pyarrow` method call). `ruff check .` is now clean
  (`All checks passed!`).
- `pyproject.toml`'s `[tool.ruff]` used the deprecated top-level
  `select` key, which printed a deprecation warning on every `ruff`
  invocation. Moved `select` into a `[tool.ruff.lint]` table; behavior
  is unchanged, warning is gone.

### Removed
- Deleted a top-level `pysynthdata/` directory tree (`cli.py`,
  `cli_dashboard.py`, `_mcp_connector.py`, `scripts/post_install.py`,
  `scripts/setup_shortcuts.sh`, `scripts/test_dashboards_crossplatform.sh`)
  and the root `pysynthdata.toml`. This was leftover boilerplate copy-pasted
  from an unrelated sibling project: `_mcp_connector.py` imported a
  nonexistent `statguardian` package and shelled out to a `dab` binary that
  doesn't exist here; `cli_dashboard.py` printed fabricated metrics ("2.3M
  total", "185K records/min", "97.2%" quality) as if they were real
  generation output; `post_install.py` advertised `pysynthdata generate`,
  `pysynthdata dashboard`, and `pysynthdata export` subcommands that have
  never existed in the real CLI; `test_dashboards_crossplatform.sh` tested
  imports of `pystreamai`, `pystreammcp`, `pystreampdf`, `pystreamxl`,
  `statguardian`, `pyreverseetl`, `pyterrainmap`, `pyroboreplay`,
  `pyrobosimulator` — none of which are PySynthData. None of this was part
  of the built/published package (`pyproject.toml`'s `python-source =
  "python"` only ever packaged `python/pysynthdata/`), so nothing installed
  from PyPI was affected. `pysynthdata/_mcp_tools.py` (the one honest file
  in that tree — real tool schemas backed by the real generation engine) was
  kept, but is now explicitly documented in the README as dead code with no
  server that loads it.
- Deleted `src/main.rs`, an untouched `cargo new` "Hello, world!" stub that
  built a useless default binary target alongside the real `cli` binary
  (`src/bin/cli.rs`). Confirmed nothing (`README.md`, CI, docs) invoked
  `cargo run`.

## [0.5.3] - 2026-10-23

### Added
- Exported governance and quality native types from the public API.

## [0.5.2] - 2026-10-18

### Fixed
- Include `pyyaml>=6.0` in `[project.optional-dependencies.dev]` and CI test install so `test_db_schema.py` collects cleanly in CI (RECHECK-037).

## [0.5.1] - 2026-10-17

### Fixed
- Audit remediation: security hardening, correctness fixes, and lint/CI gates.

