# synesis-skill: the Synesis assistant

[Synesis](https://synesis-lang.org) is an open declarative language for knowledge produced by people or by AI: you declare your project's rules, and the compiler checks every representation against them and produces traceable structures for analysis, graphs and AI applications.

This repository is its **assistant**. You say what you want to study, in your own language; the
assistant installs the tools, designs with you a template where every field has guidelines, codes
interviews, documents and abstracts with `synesis-coder`, validates the project, checks that every
excerpt exists in its source, and builds offline pages to read, review and navigate the result.
You decide; the assistant conducts; `synesis-coder` codes; `synesis` validates. Nothing happens
without your approval.

**The same skill runs in two desktop apps.** Pick the one that suits you:

| | **Claude** (Claude Desktop, Code tab, or Claude Code) | **OpenCode Desktop** (open source) |
|---|---|---|
| What you install | the **plugin** | the **Kit**: the skill, the `synesis` agent and the `/synesis` command |
| AI model | Claude, with your Claude plan | any OpenAI-compatible model: a cloud provider, a server of your lab, or Ollama on your computer |
| Coding sources | your Claude session (handoff) or an API key | the model you choose (`api`), local models included |
| Fully local work | no: what the assistant reads goes to Anthropic | possible, when both models run on machines you control |
| How to start | ask Claude to use Synesis | type `/synesis` |

Both read the same project files, so a project can move from one app to the other.

## Install in Claude

In Claude Code: `/plugin marketplace add synesis-lang/synesis-skill`, then
`/plugin install synesis@synesis-lang`. In Claude Desktop (Code tab): **+ → Add plugins** →
`synesis-lang/synesis-skill`, or **Customize → Plugins → Add** with
[`synesis-plugin.zip`](https://github.com/synesis-lang/synesis-skill/releases/latest/download/synesis-plugin.zip)
(always the latest version).

## Install in OpenCode (the Kit)

**Windows:** download
[`instalar-synesis-windows.cmd`](https://github.com/synesis-lang/synesis-skill/releases/latest/download/instalar-synesis-windows.cmd)
and double-click it. Windows may warn about an unknown publisher (the file is not signed): choose
*More info → Run anyway*. The installer:

1. installs [OpenCode Desktop](https://opencode.ai) from its official channel (winget), if missing;
2. downloads the latest Kit and installs the skill, the `synesis` agent (it asks your approval
   before every command and file change) and the `/synesis` command;
3. installs the Synesis tools (`synesis`, `synesis-coder`, `synesis-help`) from PyPI;
4. asks which AI model to use: a server of your lab or university, Ollama on this computer, or a
   cloud provider (set inside OpenCode);
5. creates a **Synesis** shortcut on the desktop.

Run it again at any time to update; it never changes your projects or your OpenCode settings. The
assistant also tells you when a newer version exists.

**macOS and Linux:** no installer yet. Install [OpenCode](https://opencode.ai), unzip
[`synesis-kit-opencode.zip`](https://github.com/synesis-lang/synesis-skill/releases/latest/download/synesis-kit-opencode.zip)
and copy `skills/synesis` to `~/.config/opencode/skills/synesis`, `opencode/agents/synesis.md` to
`~/.config/opencode/agents/` and `opencode/commands/synesis.md` to `~/.config/opencode/commands/`.

**A project's graph database.** A project that offers its graph (ArcadeDB, Neo4j) distributes an
access file (`.mcpb`). In Claude Desktop, double-click it. In OpenCode, type
`/synesis graph <file.mcpb>`: a window asks the login, and the password goes to the system's
credential store, never to a file or the chat.

Tested on 2026-12-11 with OpenCode and Qwen4-35B-A3B on a local llama.cpp server: install,
validate, code an interview, accept, check excerpts, ontology, project view, results page, graph
queries. Versions, model file, settings, times and records: [`proof/local-qwen4/`](proof/local-qwen4/PROOF.md).
Before a pilot on your own server, `sk.py check-model URL` checks tool calls and JSON answers, and
`sk.py where PROJECT` shows where the assistant's and the coder's texts go.

## More

- [`plugin/README.md`](plugin/README.md): what the assistant does, and what it runs, sends and fetches.
- [`plugin/docs/RESEARCHER_GUIDE.md`](plugin/docs/RESEARCHER_GUIDE.md) (Portuguese:
  [`GUIA_DO_PESQUISADOR.md`](plugin/docs/pt/GUIA_DO_PESQUISADOR.md)).
- [`opencode/`](opencode/): the files that fit the skill into OpenCode.
- **Documentation of the language:** <https://synesis-lang.org>
- **Privacy:** [`plugin/PRIVACY.md`](plugin/PRIVACY.md) · **Security:** [`SECURITY.md`](SECURITY.md)

## Repository layout

```
plugin/                the plugin folder (the only one submitted to the Claude plugin directory)
  .claude-plugin/        plugin.json
  skills/synesis/        SKILL.md, references, scripts (install.*, sk.py, sklib/), dashboard, example
  docs/                  guide for researchers (English; Portuguese translation in docs/pt/)
  README.md  LICENSE  NOTICE  PRIVACY.md
.claude-plugin/        marketplace.json (lists the plugin so the repository works as a marketplace)
opencode/              the Kit's own files: agent, /synesis command, settings template, Windows installer
tests/                 pytest
tools/                 build_dist.py (the plugin zip), build_kit.py (the Kit, the installer .cmd and
                       version.json), check_plugin.py (the directory checklist),
                       build_references.py (regenerates references/language.md)
proof/prova/           the end-to-end proof, with the full run record
```

## Development

```bash
pip install -r requirements-dev.txt     # the exact Synesis versions the installers pin
pytest -q
python tools/check_plugin.py --strict   # layout, manifest, README, license, disclosure, version sync
python tools/build_dist.py              # dist/synesis-plugin-<version>.zip
python tools/build_kit.py               # dist/synesis-kit-opencode.zip, instalar-synesis-windows.cmd, version.json
```

**Smoke test before each release**, in Claude Desktop (Code tab) and in the VS Code extension, on a
copy of `proof/prova`: install the plugin; `sk.py locale` (check `suggested_profile`); `sk.py code
... --backend handoff`, answer the request, run it again until `complete`; `sk.py review --open`;
`sk.py campaign split --tune 2 --test 1` and `campaign compare` of two folders, open the page,
export and `campaign import` the file. About an hour; the automated tests do not open a host.

See [CONTRIBUTING.md](CONTRIBUTING.md). Releases are made by tagging `vX.Y.Z` (after raising the
version in `plugin/.claude-plugin/plugin.json` and `sklib.__version__`); the CI runs the tests and
the plugin checks, then attaches to a GitHub Release, with the notes of [CHANGELOG.md](CHANGELOG.md),
the versioned plugin zip and the fixed-name files the links above use
(`releases/latest/download/<name>` always serves the newest release).

## What the proof established

- **Installation:** one environment for the three CLIs; both installers pass their smoke test with
  pinned versions.
- **Handoff without changing synesis-coder:** the coder builds every prompt from the template and
  validates every answer. Request ids are stable across processes.
- **Result:** 0 errors, 0 warnings, every quotation found. Planted problems are detected: an
  invented quotation is `not_found`, a source without text is `unverifiable`, a file edited after
  acceptance is `stale`.
- **Reconstruction is byte-identical** from a copy in another folder.

Not established: handoff versus API with the same model, evaluation with researchers, real runs of
the installers on macOS and Linux.

## Synesis ecosystem

| Module | Role | Repository |
|---|---|---|
| Compiler | Validates a project against its template and exports the knowledge | [synesis](https://github.com/synesis-lang/synesis) |
| Coder | Method-guided AI extraction; agents drive it over MCP | [synesis-coder](https://github.com/synesis-lang/synesis-coder) |
| **Skill** ← you are here | The assistant: teaches the language and runs a project with you, in Claude or OpenCode | [synesis-skill](https://github.com/synesis-lang/synesis-skill) |
| Graph | Materializes the knowledge in graph databases for queries, metrics and AI agents | [synesis-graph](https://github.com/synesis-lang/synesis-graph) |
| Explorer | VS Code extension: editing, validation, conceptual navigation, relation views | [synesis-vscode](https://github.com/synesis-lang/synesis-vscode) |
| LSP | Language server: the compiler's diagnostics in any editor | [synesis-lsp](https://github.com/synesis-lang/synesis-lsp) |
| Help | Offline language reference for people and agents | [synesis-help](https://github.com/synesis-lang/synesis-help) |
| Zotero | Sources, highlights and notes enter the project | [zotero-synesis-export](https://github.com/synesis-lang/zotero-synesis-export) |

Website: [synesis-lang.org](https://synesis-lang.org) · Documentation: [English](https://synesis-lang.org/en/) · [Português](https://synesis-lang.org/pt/) · Examples: [case-studies](https://github.com/synesis-lang/case-studies)

---

## License

Apache License 2.0: see [LICENSE](LICENSE) and [plugin/NOTICE](plugin/NOTICE). The Synesis packages
that the plugin installs are separate works under their own license (AGPL-3.0-only with the Synesis
Data-Output Exception). If you use Synesis in academic work, please cite it.
