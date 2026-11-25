# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-11-25

Release for testing with researchers.

### Added

- **Source intake** (`sk.py intake`). On the first session it creates an inbox folder and a page that
  explains which format suits which material, in the seven page languages. It then inspects the raw
  files on the researcher's computer, printing only counts (file names only with `--names`), and
  `--apply` prepares what was approved: text and Word files become `fontes/<key>.txt` with the
  reference the coder requires, `.bib` entries are merged, TOML records are copied. Originals are never
  changed, nothing is overwritten, `--keys neutral` keeps names out of keys and records. PDF is not
  converted by the plugin: the page tells the researcher how to turn it into text and what to check, or
  how a PDF connector can do it (modality A only); `--join` joins its parts locally, word for word.
- `sk.py code --mode dataset`: codes one TOML record with the coder's dataset mode, and
  `sk.py anchor` checks its excerpts against the record.
- **Your sources** tab in the project view; it opens first while nothing is coded.

### Changed

- **Project view redesigned** (`sk.py view`). The page is now built from the compiled project, so it
  follows any template: field names, types, scopes, relations and values come from the template;
  concepts from the ontology; problems from the compiler; anchoring from the same check as
  `sk.py anchor`; provenance from the run manifests. New in the page:
  - tabs: **Overview** (questions, corpus size, validation and review, concepts-by-source matrix
    with a focus panel and the occurrences of each concept), **Where to start** (next steps computed
    from the project, how to cite Synesis), one tab per kind of file, and **Possibilities**
    (research intentions mapped to Synesis features, with requests to adapt);
  - per card: line, problems with a short message (full compiler text under technical details),
    provenance (accepted in run N, changed since acceptance, written by hand) and an **Ask Claude**
    button that copies a request naming file and line;
  - plain-language hover help for the words of the language, fields, concepts and relations;
  - only the codes the compiler reports as undefined are marked as such;
  - very large projects: the matrix shows the 40 most frequent concepts and the 16 sources with
    most items, and says so;
  - links to the documentation and to GitHub (opened only on click; the page loads nothing).
- **The page speaks the language of the project**, not of the operating system: the
  `project_language` decision, then `SYNESIS_CODER_LANGUAGE` in the project `.env`, then the language
  of the latest coder run, then the project's own prose (excerpts excluded, since they are in the
  language of the source); the system locale only as a last resort. `sk.py view` says which one it
  used.
- **The page interface in seven languages**: English, Portuguese, Spanish, French, German, Italian and
  Simplified Chinese (dates, HTML language tag and the Possibilities tab included). All texts live in
  `view_text.py`, one complete set per language; a test checks that every language has every text
  with the same placeholders. Any other project language falls back to English.
- The view is split into `view.py` (parser, data, rendering), `view_text.py` (strings, English and
  Portuguese), `view_assets.py` (CSS, JavaScript) and `view_guide.py` (the Possibilities tab).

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
