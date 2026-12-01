# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.2.0] - 2026-12-01

### Added

- `envguard check --sarif FILE` writes findings as SARIF 2.1.0 for GitHub code scanning.
- `action.yml`: envguard can be used as a GitHub Action (`env-file`, `schema`, `strict`, `sarif`
  inputs); the project's own CI dogfoods it and uploads the SARIF report.

## [1.1.0] - 2026-12-01

### Added

- `list` type with `item_type`, `separator`, `min_items` and `max_items`; item options such as
  `choices`, `min`/`max`, `schemes` or `pattern` are applied to every item.
- `required_if = { VAR = "value" }` makes a variable required only when other variables match
  (booleans compare by meaning, so `yes` matches `true`).
- `${VAR}` and `${VAR:-default}` interpolation in unquoted and double-quoted values, resolved from
  earlier keys and then the process environment; `\$` escapes a dollar sign.
- `undefined-ref` warnings for references to undefined variables, and `check --no-interpolate`.
- `envguard example` documents list types and `required_if` conditions.

### Fixed

- Plain URLs (without embedded credentials) are no longer reported as high-entropy secrets.

## [1.0.0] - 2026-12-01

### Added

- `envguard check` validates a `.env` file or the process environment (`--os-env`) against
  `env.schema.toml`, with `--strict`, `--no-secrets` and `--json` options.
- Schema types `str`, `int`, `float`, `bool`, `url`, `email`, `enum`, `regex` and `port`, with
  `required`, `default`, `description`, `secret`, length, range, choices, scheme and pattern options.
- Detection of missing, empty, invalid, undeclared (`allow_extra`) and duplicate keys, reported
  with line numbers.
- `envguard init` infers a starter schema from an existing `.env` file.
- `envguard example` renders a documented `.env.example` from the schema.
- `envguard diff` compares two env files for missing, extra and changed keys.
- `envguard scan` flags likely leaked secrets using known token formats, embedded URL credentials
  and Shannon entropy.
- Dependency-free `.env` parser supporting `export`, quoting, escapes and multi-line values.
- pre-commit hooks `envguard-scan` and `envguard-check-example`.
- CI on Linux, Windows and macOS for Python 3.11 to 3.14, and a tag-triggered release workflow.

[Unreleased]: https://github.com/IvanowGG/envguard/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/IvanowGG/envguard/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/IvanowGG/envguard/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/IvanowGG/envguard/releases/tag/v1.0.0
