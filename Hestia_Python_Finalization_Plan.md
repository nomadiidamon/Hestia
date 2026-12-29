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

## 0. Release housekeeping (next)

### 0.1 Fill out the new changelog
**File:** `CHANGELOG.md`
**Action:** Replace the introductory-only changelog with an initial Keep a Changelog
format containing the changes already finalized on the Python side, grouped under
`Added`, `Changed`, `Fixed`, and `Documentation` as appropriate. Preserve the
`[Unreleased]` section and document the current `0.6.0` release accurately.

---

## 1. Bugs to fix (crashes, silent incorrect behavior)

### 1.1 Discrete AMD GPUs are only detected via a function named/documented for integrated graphics (Windows)
**File:** `python/src/Hestia/hardware/gpu.py:737-792` (`_detect_integrated_windows`)
**Problem:** There is no dedicated discrete-AMD probe on Windows comparable to
`_detect_intel_windows` for Intel or NVML/nvidia-smi for NVIDIA (AMD's only dedicated
path is `rocm-smi`, which is a Linux/compute-cluster tool rarely present on consumer
Windows). `_detect_integrated_windows` queries `Win32_VideoController` unfiltered by
device class and classifies *any* adapter with "amd"/"radeon" in its name as
`AMD_ROCM` — including discrete cards. The only protection against double-counting with
`_detect_intel_windows` (which is similarly unfiltered-by-class, just name-filtered to
`*Intel*`) is `_deduplicate_gpus`'s exact-field-match signature, which is fragile
against minor field differences between the two PowerShell queries.
**Fix (minimal effort):** Rename `_detect_integrated_windows` to reflect what it
actually does (e.g. `_detect_generic_windows_video_controllers`), and update its
docstring to explicitly state it is the only discovery path for discrete AMD GPUs on
Windows absent `rocm-smi`, so the limitation is visible rather than implied. As a
slightly larger but still contained fix, extract the shared PowerShell
`Win32_VideoController` query into one helper parameterized by a name-based vendor
classifier, used by both the "Intel" and "AMD-or-other" call sites — this is also the
natural place to harden the dedup logic later if needed.
**Test to add:** A synthetic `Win32_VideoController` fixture representing a discrete
AMD GPU and assert it is reported once, correctly labeled `AMD_ROCM`, not dropped or
duplicated.
**Doc update:** `docs/Semantics.md`, Windows subsection — add a line noting that
discrete AMD GPU detection on Windows relies on device-name matching in the absence of
`rocm-smi`, same spirit as the existing "PnP device instance IDs... are not GPU UUIDs"
caveat.

### 1.2 NVIDIA detection gap on Linux without `pynvml`
**File:** `python/src/Hestia/hardware/gpu.py:42-44` (`_detect_nvidia_smi` fallback gating)
**Problem:** The `nvidia-smi` fallback (used when NVML finds zero devices) is gated to
`system_name == "Windows"` only. A Linux machine with `nvidia-smi` on `PATH` but without
the `pynvml` package installed reports **zero** NVIDIA GPUs — an asymmetry with Windows,
where the same situation falls back successfully.
**Fix:** Drop the Windows-only gate (or widen it to any platform) so the
`nvidia-smi` fallback runs whenever NVML returns an empty list, regardless of OS. The
existing no-shell/timeout discipline in `_detect_nvidia_smi` already applies uniformly,
so this is a one-line conditional change.
**Test to add:** A Linux-platform test mocking NVML as unavailable/empty and
`nvidia-smi` as present, asserting GPUs are still reported.

### 1.3 AMD GPU detection: one malformed field aborts the entire result set
**File:** `python/src/Hestia/hardware/gpu.py:382, 384` (`_detect_amd`)
**Problem:** `int(details.get("VRAM Total Memory (B)", 0))` and the adjacent free-memory
conversion are unguarded per-entry. If `rocm-smi` ever reports one GPU's field as a
non-integer numeral string (e.g. `"8589934592.0"`), the resulting `ValueError` is only
caught by the whole-function `except (..., ValueError, ...)`, which discards **all**
AMD GPUs on the system rather than just the one malformed entry. Contrast with
`_detect_nvidia_smi`, which correctly scopes its `try/except ValueError` to each row
individually (lines ~326-330).
**Fix:** Move the `int(...)` conversions for each GPU entry inside a per-entry
`try/except ValueError`, defaulting that one field to `0`/`None` and continuing to the
next entry, matching the NVIDIA pattern.
**Test to add:** A `rocm-smi` JSON fixture with two GPU entries where one has a
malformed memory field — assert the well-formed entry is still returned.

### 1.4 `CommandCheck` executes a subprocess and silently discards the result
**File:** `python/src/Hestia/software/dependency/checks.py:40-99` (`CommandCheck`)
**Problem:** Supplying `version_args` without a `version_parser` (e.g.
`SystemCommandDependency("git", version_args=("--version",))`) still runs the
subprocess, but `version` always comes back `None` since there's no parser to extract
it from the output — the subprocess call (and its side effects, process spawn cost, and
latency) is wasted. The sibling type `SoftwareCommand` in `software/catalog.py:33-34`
already validates this exact pairing and raises `ValueError` ("Version arguments and
parser must be supplied together") in its `__post_init__`. `CommandCheck` has no
equivalent guard.
**Fix:** Add the same validation to `CommandCheck.__init__` (or convert it to a
`__post_init__` if it becomes a dataclass): raise `ValueError` if `version_args` is
non-empty and `version_parser` is `None`.
**Test to add:** Construct a `SystemCommandDependency`/`CommandCheck` with
`version_args` but no `version_parser` and assert `ValueError` is raised at
construction time, not silently accepted.

### 1.5 Dead enum alias: `DependencyKind.COMMAND`
**File:** `python/src/Hestia/software/dependency/core.py:13-16` (`DependencyKind`)
**Problem:** `COMMAND = "system_command"` has the same value as
`SYSTEM_COMMAND = "system_command"`. Python's `Enum` silently collapses same-valued
members into aliases, so `COMMAND` is absent from `list(DependencyKind)` and unused
anywhere in source or tests — looks like debris from a rename.
**Fix:** Delete the `COMMAND` alias entirely (grep confirms nothing references it). If
there's an external-compatibility reason to keep it, instead add a one-line comment
explaining it's an intentional back-compat alias and a test asserting
`DependencyKind.COMMAND is DependencyKind.SYSTEM_COMMAND`. Default recommendation:
delete it — simpler contract, no observed external dependents.

---

## 2. Edge cases to harden (lower severity, cheap fixes)

### 2.1 `available_for_models_gb` has no guard against `available_gb > total_gb`
**File:** `python/src/Hestia/hardware/detector.py` (around the `available_for_models_gb`
computation, ~line 50)
**Fix:** Clamp `available_gb` to `min(available_gb, total_gb)` before applying the 70%
headroom factor, guarding against the occasional cgroup/virtualization environment
where `psutil` reports an available value exceeding total. One line.

### 2.2 `DependencyRegistry.register_many` is not atomic
**File:** `python/src/Hestia/software/dependency/core.py` (`register_many`, ~line 115-117)
**Problem:** A duplicate name partway through a batch leaves earlier registrations in
place and silently drops the remainder.
**Fix:** Either validate all names up front before registering any (atomic), or
explicitly document the partial-apply-then-raise behavior in the docstring so it's a
documented contract rather than a surprise. Given the "read-only, caller-configured"
philosophy elsewhere in the codebase, documenting the current behavior is the lower-risk
choice if changing it risks behavior callers may already depend on — but note the
decision either way in `docs/Semantics.md`.

### 2.3 `Installer.plan([], {})` produces an undocumented `group_id=""` sentinel
**File:** `python/src/Hestia/software/installer/core.py` (`Installer.plan`, ~line 192)
**Fix:** Document this sentinel explicitly in the docstring, or raise `ValueError` for
an empty actions/dependencies input if an empty plan is never a meaningful caller
state. Prefer documenting unless product intent says an empty plan should be rejected.

### 2.4 Version-parsing regex inconsistencies
**Files:** `python/src/Hestia/software/catalog.py:66-81` (git/python/ollama regexes);
`python/src/Hestia/software/detection.py` vs.
`python/src/Hestia/software/dependency/checks.py`
**Problem:** The built-in version regexes anchor on `^` with no leading-whitespace
tolerance. Separately, `detection.py`'s probe-output handling doesn't `.strip()` before
parsing while `dependency/checks.py`'s does — an inconsistency between the two
independent version-probe implementations.
**Fix:** Add `.strip()` to probe output before parsing in `detection.py` to match
`dependency/checks.py`, and loosen the built-in regexes to tolerate leading whitespace
(`^\s*` prefix) for robustness against minor platform output variation.

---

## 3. Documentation gaps to close

### 3.1 No test file for `Doctor`/`DoctorReport`
**Gap:** `python/tests/software/` has dependency, installer, and inventory test
coverage but no `test_doctor.py`, despite `Semantics.md` making precise, testable
claims: `healthy` is false only for a required unsatisfied dependency or
error-severity diagnostic (warnings alone don't flip it); `failed_dependencies` lists
every unsatisfied dependency in report order, including optional ones; `to_dict()`
produces a JSON-friendly list.
**Action:** Add `python/tests/software/test_doctor.py` asserting each of the above
guarantees directly, mirroring the style of the existing installer tests.

### 3.2 No tests for `logging.py`
**Gap:** `configure_logging`/`shutdown_logging` are exported from the public facade
(`Hestia.configure_logging`, `Hestia.shutdown_logging`) but have zero behavioral
guarantees in `Concepts.md`/`Semantics.md` and no dedicated test file.
**Action:**
- Add `python/tests/test_logging.py` covering: basic configure/shutdown round-trip,
  repeated configure calls restoring the correct previous level, and any documented
  handler/formatter behavior.
- Add a short "Logging" subsection to `docs/Concepts.md` and `docs/Semantics.md`
  describing what `configure_logging`/`shutdown_logging` guarantee (e.g. idempotency,
  level restoration semantics), even briefly — currently this public API surface has
  no written contract at all.

### 3.3 `auctor-utils` dependency undocumented
**Gap:** `cli.py`, `_terminal.py`, `logging.py`, `models/model_recommender.py`, and
`software/installer/core.py` all import from the external `Auctor` package
(`Auctor.Stylus.Colors/TTY/Spinner`, `Auctor.Livy`), declared as a real runtime
dependency (`auctor-utils>=0.2.1`) in `pyproject.toml`. This is load-bearing
(colored CLI output, TTY detection, structured logging, install-progress spinners) but
appears nowhere in `docs/Architecture.md`, `Concepts.md`, or `Semantics.md`.
**Action:** Add one or two lines to `docs/Architecture.md` (e.g. under "Python Package
Layout" or a new short "External Dependencies" note) naming `auctor-utils` and what it's
used for, so a contributor reading only the docs isn't surprised by it.

### 3.4 CLI flags not fully documented
**Gap:** `docs/python/README.md` documents CLI flags individually except
`models --accelerator`/`--size`, which fall under a generic "see `--help`" catch-all.
**Action:** Add explicit documentation for these two flags alongside the others in
`docs/python/README.md`, matching the existing per-flag format.

### 3.5 `docs/HESTIA_README.md` is an undeclared duplicate of top-level `README.md`
**Gap:** Near-verbatim content fork of the root `README.md`, not mentioned anywhere in
`Architecture.md`'s documented doc layout (which lists only `Architecture.md`,
`Concepts.md`, `Semantics.md`, `cpp/README.md`, `python/README.md`).
**Action:** Determine whether this file is consumed by a doc-generation step not
visible in `.github/workflows/`. If not, delete it. If it is used for something (e.g. a
GitHub Pages landing page), add a one-line note in `Architecture.md`'s documentation
layout table explaining its purpose so it doesn't look orphaned/stale to the next
contributor.

### 3.6 `software/` package uses tabs; every other package uses spaces
**Gap:** Every file under `python/src/Hestia/software/` is indented with tabs; every
other package (`hardware/`, `models/`, `cli.py`, `types.py`, `logging.py`,
`_terminal.py`, `recommender.py`) uses spaces. `CONTRIBUTING.md` specifies PEP 8, which
calls for spaces.
**Action:** Run a formatter pass (`python scripts/format.py` per CONTRIBUTING.md, or
equivalent) over `software/` to normalize to spaces before C++ parity work begins —
purely mechanical, zero behavior risk, but worth doing once rather than carrying the
inconsistency into a "finalized" baseline.

### 3.7 Version string drift risk across three independent copies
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

### 3.8 No Windows-specific hardware test directory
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

### 3.9 Thin example coverage for CLI and recommendation filtering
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

### 3.10 Add a platform and Python-version test matrix workflow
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

## 4. Suggested execution order

1. **§0.1** (changelog) — fill out `CHANGELOG.md` first, using the finalized Python changes.
2. **§1.1–1.3** (hardware bugs) — contained, each touches one function.
3. **§1.4–1.5** (software bugs) — contained, each touches one class/enum.
4. **§2.1–2.4** (edge cases) — batch these together, all small.
5. **§3.1–3.2** (missing tests for Doctor/logging) — do right after the bug fixes they're
   adjacent to, while the code is already open.
6. **§3.3–3.10** (documentation, CI, and hygiene) — can be done in parallel with the above;
   none block the code fixes or vice versa.

Once all items above are closed, the Python implementation has no known open
discrepancies against its own documented `Semantics.md` contract, which is the
reasonable bar for calling it "finalized" and starting C++ implementation work toward
language parity and an eventual 1.0.0 release.
