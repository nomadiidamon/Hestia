# Hestia — Python Finalization Plan

**Purpose:** This is the punch list to clear before calling the Python implementation
"finalized." Per project direction, **v1.0.0 itself should not be tagged until the C++
tree reaches language parity** — this plan only covers what's needed to close out the
Python side so that C++ implementation work can begin against a stable, documented
contract. Nothing here is new feature work; every item closes a gap against a guarantee
the project has already written down for itself in `docs/Semantics.md`.

Items are grouped by urgency. Each item lists the affected file(s), the concrete change,
and (where relevant) the doc or test that should be updated alongside it.

---

## 1. Documentation gaps to close

### 1.1 CLI flags not fully documented
**Gap:** `docs/python/README.md` documents CLI flags individually except
`models --accelerator`/`--size`, which fall under a generic "see `--help`" catch-all.
**Action:** Add explicit documentation for these two flags alongside the others in
`docs/python/README.md`, matching the existing per-flag format.

### 1.2 `docs/HESTIA_README.md` is an undeclared duplicate of top-level `README.md`
**Gap:** Near-verbatim content fork of the root `README.md`, not mentioned anywhere in
`Architecture.md`'s documented doc layout (which lists only `Architecture.md`,
`Concepts.md`, `Semantics.md`, `cpp/README.md`, `python/README.md`).
**Action:** Determine whether this file is consumed by a doc-generation step not
visible in `.github/workflows/`. If not, delete it. If it is used for something (e.g. a
GitHub Pages landing page), add a one-line note in `Architecture.md`'s documentation
layout table explaining its purpose so it doesn't look orphaned/stale to the next
contributor.

### 1.3 `software/` package uses tabs; every other package uses spaces
**Gap:** Every file under `python/src/Hestia/software/` is indented with tabs; every
other package (`hardware/`, `models/`, `cli.py`, `types.py`, `logging.py`,
`_terminal.py`, `recommender.py`) uses spaces. `CONTRIBUTING.md` specifies PEP 8, which
calls for spaces.
**Action:** Run a formatter pass (`python scripts/format.py` per CONTRIBUTING.md, or
equivalent) over `software/` to normalize to spaces before C++ parity work begins —
purely mechanical, zero behavior risk, but worth doing once rather than carrying the
inconsistency into a "finalized" baseline.

### 1.4 Version string drift risk across three independent copies
**Files:** `project.ini:14` (`version = 0.6.0`), `Doxyfile:51`
(`PROJECT_NUMBER = 0.6.0`), `python/src/Hestia/__init__.py` (`__version__ = "0.6.0"`)
**Problem:** `setup.py` correctly reads the authoritative version from `project.ini` for
the actual build. But `Hestia.__version__` is a separate hardcoded literal, never
derived from `project.ini` at runtime. CI's `build.yml` checks `__version__` against
Doxyfile; the pre-commit hook `03-match-version` checks `project.ini` against
Doxyfile. No single check verifies all three agree — a future version bump to `project.ini` alone
would pass every existing gate while leaving the installed package's
`Hestia.__version__` (and anything introspecting it, e.g. `hestia --version`) silently
wrong.
**Fix (preferred):** Have `Hestia/__init__.py` derive `__version__` at import time via
`importlib.metadata.version("hestia-system")` (reads the installed distribution's
metadata, which setuptools already populates correctly from `project.ini` through
`setup.py`) instead of hardcoding a literal. Fall back to a hardcoded string only if
metadata lookup fails (e.g. running from source without installation). Create a Python
script named `tools/check_versions.py` in the repository's main `tools/` folder that
runs every project version check: verify `project.ini`, `Doxyfile`,
`Hestia.__version__`, and package metadata agree.
**Fix (alternative, lower effort):** Keep the hardcoded literal, but add a check (either
a new pre-commit hook step or a CI assertion) verifying `Hestia.__version__ ==
project.ini's version` directly, closing the three-way gap.
**Doc update:** `docs/Architecture.md`'s "Shared Metadata: `project.ini`" section —
note explicitly how `Hestia.__version__` is kept in sync (whichever fix is chosen).

### 1.5 No Windows-specific hardware test directory
**Gap:** `Semantics.md` documents the most platform-specific hardware behavior for
Windows of any OS (PowerShell-absent handling, NVML→nvidia-smi fallback, PnP device
IDs, single-segment PCI address omitting domain), and the test tree's convention
("platform-dependent tests are nested under each topic's `platform/` directory") is
already followed for macOS (`hardware/platform/macos/test_native_metal.py`), but there
is no `hardware/platform/windows/` directory.
**Action:** Either confirm these guarantees are actually exercised via
platform-conditional tests inside `test_nvidia.py`/`test_gpu_fallbacks.py` (if so, a
short comment noting why no dedicated `platform/windows/` dir exists is enough), or add
one, covering at minimum: PnP device ID exposure as `pnp_device_id` (not treated as a
GPU UUID), the NVML→`nvidia-smi` fallback, and single-segment PCI address formatting.

### 1.6 Thin example coverage for CLI and recommendation filtering
**Gap:** Only `examples/python/cli/cli_01_report_json.py` and `cli_02_report_text.py`
exist, covering just the `report` command. None of `hardware`, `software`, `models`,
`recommend`, or `scan` (or the `--no-version-probes` flag) has a dedicated example,
despite examples doubling as rendered documentation (Doxygen `@example` markers per
Architecture.md) and being run by `test_examples.py`. Similarly, the model-recommender
examples (`recommendation_01_basic.py`, `_02_constraints.py`) cover numeric caps but not
family/capability include/exclude filtering — probably the single most complex public
API surface in the package.
**Action:** Add one short example per remaining CLI command (4-5 files, following the
existing `cli_0N_<topic>.py` naming convention), and one example demonstrating
`ModelRecommendationWeight`'s family/capability filtering. `test_examples.py` already
picks up new files automatically via its glob, so no test-harness change is needed —
just add the files.

### 1.7 Add a platform and Python-version test matrix workflow
**Gap:** The project currently has no dedicated tests workflow covering the Python
package across multiple operating systems and supported Python runtimes.
**Action:** Add a new `.github/workflows/tests.yml` workflow that runs the Python test
suite in a matrix across Linux, Windows, and macOS and across the project's supported
Python versions (starting at `3.10` and including the newest supported release). The
workflow should install the package and test dependencies, run the full
`python/tests/` suite, and use actions/checkout and actions/setup-python for portable
setup. Failures should be visible as required status checks before Python finalization
is considered complete.

---

## 2. CI and project tools

### 2.1 Optimize testing and test runners
**Gap:** Test and example execution currently spans several scripts and work across
multiple local shells and CI interpreters. The suite is now faster, but it can still
run more reliably and avoid redundant setup or subprocess work.
**Action:**
- Keep local Python/BAT/Shell runners on the active or repository virtual environment;
  do not silently fall back to an interpreter that lacks project dependencies.
- Stream pytest output directly, retain a captured `test_output.txt` for automation only,
  and make every runner return the real pytest exit status.
- Avoid duplicate example subprocess execution through caching or focused test collection;
  keep individual examples executable but do not recursively run runner scripts in
  `test_example_runs`.
- Evaluate pytest parallelism or suite partitioning in CI. Partitioning should preserve
  full coverage and avoid running the slow example subprocess group for every matrix job.
- Verify the models, hardware, and software runner scripts in both Windows and POSIX
  shells as part of the test workflow.

### 2.2 Add cross-platform CI test coverage
**Gap:** The existing build workflow verifies and builds the package but does not provide
its own public pull-request test matrix, and branch protection is not yet backed by a
stable set of required status checks.
**Action:** Add or update `.github/workflows/tests.yml` to run pull requests and relevant
pushes across a matrix of Ubuntu, Windows, and macOS plus supported Python versions.
Install editable package plus `[dev]`, run only the appropriate test partitions or the
full suite once, cache pip/virtual environment artifacts safely, and publish a clear
job name for each matrix combination.

### 2.3 Optimize builds and build validation
**Gap:** Release builds validate versions and distributions, but project builds and tests
can be redundant or may not provide fast feedback before a full release build starts.
**Action:** Update `.github/workflows/build.yml` and project build tools to:
- cache dependencies and build artifacts without caching an environment across OS/Python combinations,
- run a cheap version/check step before expensive builds,
- build wheel and source distributions through the existing project toolchain,
- run wheel/sdist smoke tests by installing the artifact in a clean environment,
- use `twine check` and artifact upload consistently,
- fail tag releases immediately when project, package, Doxyfile, or tag versions disagree,
- keep C++ build validation ready when the placeholder implementation gains real targets.

### 2.4 Configure branch protections and merge requirements
**Gap:** CI output exists, but repository settings and final status-check names determine
whether tests actually block merging.
**Action:** Protect `main` and `dev` with repository rules or rulesets requiring pull
requests and successful required checks before merge. Require at least one review,
conversation resolution, linear or conventional merge policy as appropriate, and no
force-pushes or direct deletions. Include a stable cross-platform test matrix status,
build/distribution validation, documentation validation, and version checks in the
required list. Document the protected-branch policy in `CONTRIBUTING.md`.

### 2.5 Improve project tools and developer commands
**Gap:** Project tooling is spread across BAT/Shell wrappers and several Python helpers,
which can drift across platforms and duplicate setup logic.
**Action:** Consolidate common interpreter discovery, virtualenv selection, test targets,
version checks, cleanup, formatting, build, and package smoke checks into maintainable
`python/tools/` entry points and thin platform wrappers. Add a project-wide tool for
running all version checks, optimize it for fast local use, and document the canonical
commands in `CONTRIBUTING.md` and the Python implementation guide.

---

## 3. Suggested execution order

1. **§1.1–1.7** (documentation, CI, and hygiene) — can be handled in parallel.
2. **§2.1–2.3** (testing and build optimization) — standardize local and CI execution,
   then reduce duplicate or slow work.
3. **§2.4–2.5** (branch protection and project tooling) — apply repository rules and
   consolidate developer commands after the workflows and tools are stable.

Once all items above are closed, the Python implementation has no known open
discrepancies against its own documented `Semantics.md` contract, which is the
reasonable bar for calling it "finalized" and starting C++ implementation work toward
language parity and an eventual 1.0.0 release.
