# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.8.0] - 2026-12-29

The skill no longer carries a copy of the language: the guide installed with the compiler
(**synesis-help 0.6.0**, now pinned) is the only reference, so the syntax it teaches is always the
one that compiles.

### Changed

- `references/help.md` and SKILL.md §2: look up `AGENT_START`, `AGENT_PITFALLS` and
  `AGENT_FIELD_TYPES` before the first template of a session; any keyword, command, option or
  environment variable is found with `sk.py help --lookup`.
- `requirements-dev.txt` follows the installers again (it still had synesis 0.18.0 and
  synesis-help 0.4.1).

### Removed

- `references/language.md`, a static copy of the documentation that taught outdated syntax, and
  `tools/build_references.py`, which generated it.

## [0.7.0] - 2026-12-21

The installers pin **synesis 0.19.0** (SEP-0005: a field declared `ON BIBLIOGRAPHY` or `ON DATASET`
written in a SOURCE block is E300; a template with a syntax error is E076, no longer "template not
found") and **synesis-help 0.5.0**; synesis-coder stays at 0.17.0. **Incompatible:** the guards for
synesis and synesis-coder older than 0.16.0 are gone (see Removed).

The compiler becomes the gate, and every project is asked which text and which edition it coded.
Case behind it: a project approved with a `.bib` entry with no year and a "to be checked" note, and
an empty SOURCE block, because `sk.py check` reported only the skill's own lints.

### Changed

- `sk.py check` prints `NOT OK` on any compiler error (`COMPILER ERROR file:line code`), as well as
  on a field without GUIDELINES. Compiler warnings are counted and do not block.
- SKILL.md: a compiler error blocks. `sk.py validate` runs right after each `accept` and before the
  hand-over; it is no longer described as "never blocks".
- SKILL.md §1b and §2, and `references/template_design.md` ("Declare the source"): ask the
  researcher what the project states about each source (edition, year, preparation of the text), and
  declare it in `SOURCE FIELDS ... ON BIBLIOGRAPHY` (or `ON DATASET`), with the names they choose.
  Values come from the `.bib`, never from the model.

### Removed (clean break: synesis >= 0.16.0 and synesis-coder >= 0.16.0 are required)

The installers pin synesis 0.18.0 and synesis-coder 0.17.0. The guards for older versions are gone
(study `Estudo_Fronteira_Skill_Modulos.md`, phase 1):

- `sk.py check` no longer lists "multi-line values" (`find_continuation_lines`): the compiler keeps
  continuation lines since 0.16.0. The `continuation_lines` key left the dashboard data.
- `sk.py check` no longer lists "GUIDELINES lines altered by the parser": since synesis 0.13.3 they
  arrive as written (reproduced with 0.18.0). The `altered` key left `check_template`. A GUIDELINES
  line that starts with `End` is a syntax error: `check` prints `NOT OK`, and the template guide says
  so.
- The empty-`.syno` workaround of the ontology run (`_EmptySynoShim`) and `compiler_has_fixes`.
- The fallback to the internal modules of synesis-coder 0.15: the skill imports only
  `synesis_coder.api`, and builds corrections with the public `build_fix_messages`.
- Notes about versions older than 0.16.0 in `coder.md`, `template_design.md` and `language.md`.

### Fixed (in the compiler, synesis 0.19.0)

- A value typed in a SOURCE block for a field declared `ON BIBLIOGRAPHY` was accepted without a
  warning and replaced the `.bib` value in the compiled output. It is now E300; the template guide
  says so.

## [0.6.3] - 2026-12-16

The installers pin **synesis 0.18.0** (values that start with a digit are no longer altered;
`--until-phase`) and **synesis-coder 0.17.0** (annotation phases; excerpts checked during coding,
and only the invalid ITEM is left out).

### Changed

- With the new versions, a text field written only with digits is compiled as text, not as a number.
- The coder now asks for `null` in optional fields with no content: the same model can extract a
  different number of ITEMs than before.
- `references/coder.md` describes the excerpt check, the `.rejected` file and the annotation phases.

### Fixed

- Handoff: a correction waiting for an answer was written twice (as JSON and as free text). Now
  there is one request.

## [0.6.2] - 2026-12-11

The installers pin **synesis 0.17.1** (Alpaca export with a space between field name and content)
and **synesis-coder 0.16.1** (the ontology mode offers the project's existing topics).

### Added

- `sk.py topics PROJECT`: the ontology topics (TOPIC fields) and their concepts; `--merge OLD NEW
  --note` unites two topics the researcher decided to merge, rewriting only those TOPIC lines in the
  project's `.syno` files (line endings kept) and recording a `manual_edit` decision.
- `sk.py where PROJECT`: where the texts go before a pilot: the assistant's model (OpenCode settings,
  or Claude in Claude Code) and the coder's effective settings, each with where it came from
  (project `.env`, inherited from the computer, not set), whether keys are set (never their values),
  and whether the address is this computer, the local network or the internet. The coder's
  destination follows the coder's rules: the backend first (`openai` uses `SYNESIS_CODER_API_URL`;
  any other value, or none, the Anthropic API, and then a leftover `API_URL` is flagged as unused).
  Addresses are shown as scheme, host and port only (no user, password, query or fragment). The
  agent's model is reported as found in the settings (global and project files, both settings
  shapes), with "not confirmed" when no address is found; the model picked in the session can differ.
  `--env-file F` matches `sk.py code`. Critique or per-phase models are named, not detailed. SKILL.md
  asks for it before the pilot.
- `sk.py check-model URL [--model M]`: four small requests with fictitious content check that an
  OpenAI-compatible server lists the model, answers, makes a tool call (the assistant) and returns an
  object that follows a JSON schema (the coder), checked against the schema item by item, with the
  exact tool argument. `/v1/models` alone only shows the server is up. The
  Windows installer runs it after a lab server or Ollama is chosen and reports the result.
- `proof/local-qwen4/`: a second, reproducible proof with a local model (OpenCode, llama.cpp
  `b13151`, Qwen4-35B-A3B `IQ3_XXS` GGUF, 64k context): coding one interview and the ontology phase
  (new and update), with every run record, versions, settings and times, and what it does not
  establish (no human review).
- PRIVACY.md: a section on OpenCode (the Kit): the two settings that decide where texts go, the
  installer's downloads and test messages, graph access.
- SKILL.md §3: right after the ontology run, the assistant shows the topics and proposes merging
  near-synonyms; the first run sees no topics, so each concept invents its own theme (seen with
  Qwen4 and with Claude). Later runs offer the existing topics to the model (synesis-coder 0.16.1+).

### Fixed

- **The project `.env` now wins over variables inherited from the computer** (and so does
  `--env-file`), for the names it declares. Before, an inherited `SYNESIS_CODER_BACKEND` (for example a
  cloud backend set for another project) silently won over a local `.env`, sending the sources
  somewhere the researcher did not choose for this project. `sk.py code` prints which inherited names
  it replaced, never the values.
- **The Windows installer recovers when the model server did not answer the first time.** It wrote
  its settings without a model and, run again, skipped the model question because a settings file
  existed. Settings the Kit wrote whose model line is still empty are now completed on the next run;
  settings written by the researcher are still never changed: if a model was set by hand while the
  marker line stayed (or in an `opencode.json` next to it), the file is kept as it is.
- The Windows Credential Manager test is skipped where the store is unavailable (error 1312 in a
  restricted logon session) instead of failing.

## [0.6.1] - 2026-12-11

### Fixed

- The **Synesis** shortcut (`sk.py desktop`) did not hand graph secrets to OpenCode when its
  background server (`opencode serve --service`, OpenCode 2.x) was already running: that server
  keeps the environment it started with. The shortcut now stops the server before opening OpenCode
  Desktop, which starts a new one with the secrets; if OpenCode is already open, it says in a window
  to close it and open the shortcut again, instead of silently reusing it. Without graph access or
  custom settings it just opens OpenCode, as before.

## [0.6.0] - 2026-12-11

The assistant outside Claude Code: the same skill in OpenCode with any OpenAI-compatible model, a
Windows installer, graph access from a project's `.mcpb`, and reading and navigating a project
without VS Code.

### Changed — works outside Claude Code

- `compatibility` and the description no longer require Claude Code: any local coding agent with a
  terminal and file tools (OpenCode tested) and any OpenAI-compatible model, cloud or local.
- SKILL.md says what differs between agents: `handoff` needs Claude Code's subagents; elsewhere the
  `api` backend is the only one. `references/coder.md` shows a local `.env` (llama.cpp, Ollama) and
  `--concurrent 1` for one GPU.
- `references/confidentiality.md`: what you read goes to *your* model's provider (Anthropic only in
  Claude Code); new section on modality C with a local agent, allowed only when the researcher
  confirms where both models run.
- The pages (project view, sources inbox, review, results) say **"AI assistant"** instead of
  "Claude" in all seven languages ("Ask the AI assistant", "Pedir ao assistente de IA",
  "KI-Assistenten fragen"...), and the review export's guide for the AI no longer names Claude.
- SKILL.md says what the skill is: the researcher's assistant for **Synesis, a language**; the
  research method is the researcher's. New "How you talk" rules for every agent: no jargon, say
  what a command will do before it and what it meant after it, no raw output, one question at a
  time, never ask for keys in the chat.
- §0 lists what counts as a source (`fontes/`, the `.bib` abstracts, dataset records, annotations,
  `runs/`, the pages): before the modality is agreed, only `sk.py size`, `check` and `locale`.
  Seen with a local model that, with commands refused, read the `.bib` to get its bearings.
- The project language is recorded only after the researcher confirms it; `anchor` results are not
  announced before running it (both seen with a local model).

### Added

- Project view, two tabs that replace the VS Code explorer for reading and navigating, in the seven
  page languages: **Reading** (each source's text, from the run, `fontes/` or the `.bib` abstract,
  with every annotated excerpt highlighted beside its annotations; highlights linked both ways and to
  the cards) and **Navigate** (reference → annotations, relation → chains, ontology topic → concepts).
  Highlights use `anchor`'s normalization: exact or absent, never approximate; overlapping excerpts
  become one highlight naming every annotation. In a large project only the selected sources are read;
  Navigate counts the whole project (`sklib/view_reading.py`).
- `opencode/`: the files that fit the skill into OpenCode (agent `synesis` asking before commands,
  edits and web access; the `/synesis` command; a configuration template with no server, address
  or secret). Tested with the OpenCode Desktop 2.5.1 engine.
- Windows installer for the assistant in OpenCode (`opencode/install/install-windows.ps1`, released
  as `instalar-synesis-windows.cmd`, a double-click file): installs OpenCode Desktop through winget
  if missing, the skill, agent and command, the Synesis tools, the AI model (lab server, Ollama on
  the computer, or a cloud provider set in OpenCode) and a desktop shortcut. Running it again
  updates; existing OpenCode settings are never overwritten, and a changed agent or command is kept
  in `backup\`. The agent opens in the computer's language until the researcher writes.
- `tools/build_kit.py` builds `dist/synesis-kit-opencode.zip`, `dist/instalar-synesis-windows.cmd`,
  `dist/version.json` and `dist/synesis-plugin.zip`, with fixed names. Each release attaches them
  next to `synesis-plugin-<version>.zip`, so `releases/latest/download/<name>` always serves the
  newest release (the address the site's buttons will use).
- `sk.py doctor` prints the skill's version and asks GitHub for the latest release's
  `version.json`: when a newer version exists it says `UPDATE AVAILABLE` and how to update in
  Claude Code and in OpenCode. One HTTPS request, nothing of the researcher's sent, 3-second limit,
  silent offline; off with `SYNESIS_SKILL_NO_UPDATE_CHECK=1` (README and PRIVACY.md updated).
  The skill's version now lives in `sklib.__version__`, kept equal to `plugin.json` by a test.
- Graph access in OpenCode from a project's `.mcpb` (the file Claude Desktop installs with a
  double-click): `sk.py graph add FILE.mcpb | list | remove NAME`. The fields are asked in a window
  of the operating system, never in the chat; secret fields go to the system's credential store
  (Windows Credential Manager; macOS Keychain and Linux Secret Service written, not yet tested) and
  the settings refer to them as `{env:SYNESIS_MCP_...}` in `opencode.json`, which OpenCode merges
  with the researcher's `opencode.jsonc` (never touched). `sk.py desktop` starts OpenCode Desktop
  with those secrets in its environment only; the installer's **Synesis** shortcut now goes
  through it. `/synesis graph <file.mcpb>`; SKILL.md §5b. Tested with the FACE85 bundle: OpenCode
  started its server with the stored password and answered from the graph.

### Fixed

- `install.sh` printed `bin/python` under Git Bash on Windows, where the tool environment has
  `Scripts/python.exe`.

## [0.5.0] - 2026-12-09

One skill, two usage profiles, and the refinement loop of the extraction.

### Changed — pinned versions

- The installers pin **synesis 0.17.0**, **synesis-coder 0.16.0** and **synesis-help 0.4.1**
  (synesis-graph stays 0.13.1). With them the coder reads the project exactly as the compiler does
  (`synesis.read_project`): a missing or unreadable INCLUDE, a missing dataset or an invalid template
  stops `sk.py code` instead of coding against a partial project. The run manifest records the
  coder's error code (`error_code`, e.g. C020) next to the message; `references/coder.md` explains it.

### Added — uses the coder's internal codebook and `--verify`

- synesis-coder 0.16.0+ puts an internal codebook (concept cards and per-value examples built from
  the project's annotations) in every extraction prompt. The Skill drives the coder's modes, so it
  reaches both backends; a test runs `code --mode abstract` by handoff and checks that the request
  carries the codebook without the previous annotation of the reference being coded.
- The run manifest records the effective codebook setting (`codebook`: available, on, max_cards,
  setting) and the coder's token usage (`coder_report.usage`, generator and critic).
- `sk.py code --verify` (abstract + api only; refused otherwise): the coder's triage, critic and
  repair of suspect ITEMs.
- Docs: `references/coder.md` (internal codebook, `--verify`), SKILL.md §3, `references/orchestrator.md`
  (run version B with the codebook off when a proposal changes the meaning of a field; compare
  versions on the same project state), researcher guides PT/EN ("Your corrections teach the coder").

### Added

- **Usage profile** (SKILL.md §0a): after the modality, the skill asks how the researcher wants to
  work and records it (`decide --type profile`). *didactic* (default in Claude Desktop) teaches the
  method step by step; *orchestrator* (default in VS Code) runs the refinement loop. `sk.py locale`
  gives `host_hint` and `suggested_profile` (from `VSCODE_*` variables: a hint, never the decision).
  The orchestrator is not recommended without GUIDELINES in every field and one imported review.
- **Refinement loop** (`sk.py campaign`, `references/orchestrator.md`, read only in the orchestrator
  profile): `split` draws a TUNE part and a reserved TEST part, stratified and seeded; `use-test`
  exposes the TEST part once (`runs/campaign/exposure.jsonl`; exposed sources are never drawn again);
  `bib` writes the input of `synesis-coder abstract`; `baseline` freezes the current annotations;
  `compare` writes a BLIND page, side by side and aligned by the quoted excerpt, with the version key
  in a separate file; `import` reveals the versions and counts the preferences, with an interval;
  `status` applies the stopping rule (no preference for the candidate in the last two rounds, or the
  round limit); `template` checks a proposed template (diff, compiles with the project) and replaces
  it only with `--approve`, keeping the old one and recording both hashes as a decision.
- **Smoke test** in the README, for Claude Desktop and the VS Code extension, before each release.

### Changed

- The skill reaches synesis-coder through `sklib/coder_api.py`: the public `synesis_coder.api` from
  synesis-coder 0.16.0, the internal names with 0.15.x. With 0.16.0 the coder's run report is written
  inside the run record (`runs/<id>/coder-report/`) and summarized in the manifest (`coder_report`).

## [0.4.1] - 2026-12-08

Compatibility release, needed before synesis-coder 0.16.0.

### Fixed

- **The correction request of a run no longer depends on the exact signature of synesis-coder.** The
  injected clients (handoff and recorded API runs) now accept the messages of the generation in the
  free-text correction (`generation_messages`, which synesis-coder 0.16.0 will pass so the correction
  sees the source text) and any further keyword argument. Before, a newer coder would have stopped
  every handoff run at the first correction with a `TypeError`. With synesis-coder 0.15.1 nothing
  changes: the new argument is passed on only when the coder sends it.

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
