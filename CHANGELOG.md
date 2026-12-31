# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Added a generic Windows `Win32_VideoController` GPU probe for AMD Radeon and Intel adapters, including discrete AMD devices when `rocm-smi` is unavailable.
- Added Linux support for the `nvidia-smi` fallback when NVML finds no devices.
- Added `NxMb` model-tag parsing for total parameter estimates, such as `mixtral:8x7b`.
- Added dedicated tests for Doctor health and failure reporting.
- Added logging tests for Livy route replacement, shutdown, message routing, and logger-level restoration.

### Changed
- Improved model recommendation filtering to fall back from an empty tier to smaller qualifying tiers.
- Updated the Windows GPU probe name and documentation to reflect that it handles generic video controllers rather than only integrated graphics.
- Capped the RAM-derived model-memory estimate at total physical memory before applying headroom.
- Made dependency batch registration atomic when names are duplicated.
- Fixed pre-commit test and encoding hooks to prefer active or repository virtual environments instead of global Python launchers.
- Normalized software version-probe output and allowed built-in version parsers to accept leading spaces and tabs.
- Updated the project license copyright holder.

### Fixed
- Fixed model recommendation crashes for supported non-`qN` quantization labels while excluding unsupported labels safely.
- Fixed Linux Intel and generic GPU PCI bus addresses by routing sysfs `PCI_SLOT_NAME` values through normalization.
- Fixed AMD GPU detection so malformed memory fields affect only the malformed entry instead of discarding all AMD results.
- Fixed `CommandCheck` construction by requiring version arguments and a version parser as a pair.
- Removed the obsolete `DependencyKind.COMMAND` enum alias.
- Removed malformed ternary expressions from macOS GPU parsing.
- Documented the empty install-plan `group_id` sentinel and atomic dependency registration behavior.

### Documentation
- Added Python and C++ dependency tables to the root README and Architecture guide, and a Python dependency table to the Python implementation guide.
- Documented logging behavior in Concepts and Semantics.
- Updated Windows GPU and cross-platform NVIDIA fallback guarantees in Semantics.

## [0.6.0] - 2026-11-23

### Added
- Added CLI model filtering options.
- Added `auctor-utils` integration for terminal coloring and installation-progress viewing.

### Changed
- Updated project and package version metadata to 0.6.0.

## [0.5.0] - 2026-11-19

### Added
- Added the command-line interface and structured text/JSON profile and report output.
- Added CLI support for hardware, software, models, recommendations, and scan workflows.

### Changed
- Improved report formatting and output consistency.

## [0.4.0] - 2026-11-19

### Added
- Added software-discovery examples.
- Added platform-specific software queries and platform-oriented test organization.
- Organized documentation by implementation topic.

## [0.3.3] - 2026-11-19

### Fixed
- Improved macOS hardware detection logic.

## [0.3.2] - 2026-11-17

### Changed
- Refactored model recommendation and catalog behavior to support steering constraints.

### Added
- Added model catalog and recommendation examples.

## [0.3.1] - 2026-11-17

### Fixed
- Fixed GPU detection and reporting behavior.

### Added
- Expanded hardware tests and examples.

## [0.3.0] - 2026-11-12

### Changed
- Updated documentation layout and removed obsolete documentation-readme markers.
- Updated Python README documentation links.

### Added
- Added installation tracking and progress-view support.
- Added failed dependency and failed installation lists to doctor and installer reporting.
- Added dependency, doctor, and installer implementations.

## [0.2.0] - 2026-11-06

### Added
- Added the hardware subpackage, migrated from Domus-AI concepts.

### Changed
- Updated documentation and project version handling.
- Updated the Doxygen workflow and repository documentation checks.

## [0.1.0] - 2026-11-04

### Added
- Established the dual-language project structure.
- Added shared project metadata, utility scripts, and build workflow support.
- Added model catalog types, test examples, and example runner scripts.
- Added initial Doxygen documentation integration and Python package setup.

### Changed
- Centralized project information in `project.ini`.
- Added Python package packaging and source-distribution support.

