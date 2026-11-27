# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-11-27

Release for testing with researchers: large projects, team review, and the role of the plugin made
explicit (it teaches the language and reviews the data; it does not replace the Synesis tools).

### Added

- **Project size** (`sk.py size`): counts, size class (small, medium, large) and the time and weight
  of a complete view, in about a second, without compiling and printing counts only. The limits come
  from the 49 projects of case-studies: medium from 1,500 items + concepts + records or 2 MB of data
  files, large from 5,000 or 8 MB. SKILL.md §0c: Claude measures an existing project first, does not
  open the files of a medium or large one itself, says how long anything exhaustive takes, and offers
  a numbered menu of what the researcher can do.
- **Breadth and depth in the project view** (after *Big Qual*, Weller et al., 2023). `sk.py view`
  takes `--depth overview|sample|full|auto`, `--focus GROUP|SOURCE|CONCEPT`, `--seed`, `--strata` and
  `--sources`; by default the depth follows the size of the project. Counts, the matrix and the
  problems always cover the whole project; only the cards are selected (one source from each of the
  largest groups; a stratified sample of 30 sources; everything, or one group, source or concept).
  Groups are the folders of the annotations, or the first SOURCE field with closed values. Blocks
  with a problem are always shown, marked. A banner says what the page shows, with requests for more.
  On the Phishing case study (958 sources, 3,943 items) the page goes from 47 MB to 2.3 MB.
- In large projects the concepts matrix is **concepts by group** instead of by the 16 sources with
  most items, which hid the most frequent concepts.
- **Review page** (`sk.py review`, `review/index.html`): a stratified sample of annotations drawn by
  the script (30 by default, seed recorded) and **frozen**: each annotation is stored as it was drawn
  (block, values, excerpt in its source), the page shows that copy and marks what changed in the
  project since. Judged blind to model and run: approved / rejected / doubt with keys 1-3, an
  optional 1-5 scale per field, a reason mapped to the triage classes, a note and an optional
  **proposed correction** (the block as the researcher thinks it should be); a stopping rule after
  20. Each rater name has its own, initially empty, session in the browser. In the seven page
  languages.
- **Export for the coordinator**: one Markdown file per rater with a line for people, instructions
  for the AI that reads it (what the verdicts and reasons mean, that corrections are proposals, how
  to keep the language valid, how to record an approved edit), every judged annotation and a data
  block. A team reviews on their own computers and sends the files to the coordinator.
  `--import A.md B.md ...` records them (refusing files of another sample, annotations outside the
  sample and annotations judged twice), `--report` gives counts, the rejection **observed in the
  sample** with the sample's Wilson interval, an estimate weighted by group size, reasons, proposals
  and agreement (percent, Cohen's kappa, Krippendorff's alpha), and `--corrections` writes
  `review/corrections-<sample>.md` with every rater's verdict and proposal side by side.
- `references/view.md` and `references/review.md`: the details of the project view and of the review
  left SKILL.md, which keeps the essentials (18 KB instead of 23.5 KB).
- `pytest.ini` with `testpaths = tests`: `pytest -q` no longer collects local backup folders.

### Changed

- The project view shows only the files the `.synp` includes (its template and `INCLUDE` lines);
  copies kept in the folder (backups, tests) are counted in a note. A `.synp` without `INCLUDE`
  still shows the whole folder.
- The dashboard is now the **Results** page: marking excerpts moved to the review page, and the
  page shows the summaries of the imported reviews. `sk.py marks` still imports old marks.
- `sk.py dashboard` does not build the results page of a **large** project (exit code 3): it prints
  the time and size it would take and the manual route with the Synesis tools
  (`synesis compile --xls/--csv/--json`, `synesis export`, the VS Code extension); `--anyway` builds
  it when the researcher asks. On the Phishing case study the spreadsheet takes 8 s and 1.1 MB, the
  page 13 s and 19 MB. SKILL.md states the role of the skill: it teaches the language and reviews the
  data; it does not replace the tools.
- The first tab of the project view is called *Resumo* (pt), *Resumen* (es), *Vue d’ensemble* (fr)
  and *Riepilogo* (it): *Painel* and *Panel* were confused with the results dashboard.
- `review/` joins the folders left out of the project state.
- The **project state** now includes the source texts in `fontes/` and `sources/` (`.txt`, `.md`): the
  coder and the anchoring read them, and replacing a source did not change the state. Runs started
  with an earlier version and not yet accepted become stale once; start them again.

### Fixed

- The results page flagged a file re-coded by a later accepted run as "edited after acceptance" of
  the earlier run, so the project could never be "ready". Each file is now compared with its current
  acceptance only.

- `sk.py anchor` (and the dashboard and project view, which use it) now matches reference keys
  ignoring case. Excerpts of a reference such as `Silva2024` were reported as `unverifiable` even
  with the abstract in the `.bib`, because the compiler exports bibliography keys in lower case. The
  same applies to `fontes/<bibref>.*` files and run records.
- `sk.py view` no longer hangs on long untyped values with many commas, such as the abstracts of a
  `.bib`: a regular expression backtracked exponentially before the length check was reached.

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
