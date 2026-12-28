# Changelog

## [Unreleased]

## [0.3.1] - 2026-12-29

### Fixed

- `PresetCatalog.load_file` raises a `ValueError` naming the file when it is not valid YAML or not in UTF-8, where the error
  of PyYAML came through.

## [0.3.0] - 2026-12-27

### Added

- `PresetCatalog`: lists the YAML presets packaged in a library, and builds the library's settings dataclass from a
  preset or from a user's file.
