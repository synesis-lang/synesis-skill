# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-11-24

First public release.

### Added

- The `synesis` skill, packaged as a Claude Code plugin: installs the Synesis tools with exact
  pinned versions (`uv`), designs templates with GUIDELINES in every field, codes sources with
  `synesis-coder` (API key or **handoff** to the researcher's own Claude session), validates,
  anchors every quotation in its source, and builds an offline audit dashboard.
- **Project view** (`sk.py view`, `view/index.html`): a friendly offline page where every block of
  the Synesis files is a card, with fields and values colored like in the VS Code extension, codes
  as pills, chains as `concept → RELATION → concept`, and the coder's proposals listed under
  "Awaiting your acceptance". It refreshes after `check`, a finished `code` run and `accept`.
- **Reference guide access** (`sk.py help`): searches `synesis-help` (JSON contract), including nine
  complete case studies to start a design from.
- **Language detection** (`sk.py locale`, `sk.py code --language`): Synesis stays in English; the
  conversation, the project's prose and the coder's output follow the researcher's language.
- Confidentiality modalities A, B and C, run records for every coding run, byte-identical
  reconstruction of results, and triage of problems before any fix.
- `tools/check_plugin.py`: mirrors the Claude plugin directory checklist and checks that the README
  discloses everything the scripts download or run, and states the pinned versions.
- Documentation in English: README, PRIVACY, SECURITY, CONTRIBUTING and the guide for researchers
  (with a Portuguese translation).

### Licensing

- Apache License 2.0 for the whole plugin (`plugin/LICENSE`, `plugin/NOTICE`). The Synesis packages
  the plugin installs are separate works under their own license (AGPL-3.0-only with the Synesis
  Data-Output Exception).
