# synesis-skill

The **Synesis plugin for Claude**: a skill that lets a researcher run a qualitative research project
in the [Synesis](https://synesis-lang.org) language from Claude Code. Claude conducts, the
researcher decides, `synesis-coder` codes and `synesis` validates.

- **The plugin** lives in [`plugin/`](plugin/). Start with [`plugin/README.md`](plugin/README.md)
  (what it does, what it runs, sends and fetches) and
  [`plugin/docs/RESEARCHER_GUIDE.md`](plugin/docs/RESEARCHER_GUIDE.md).
- **Documentation of the language:** <https://synesis-lang.org>
- **Privacy:** [`plugin/PRIVACY.md`](plugin/PRIVACY.md) · **Security:** [`SECURITY.md`](SECURITY.md)

## Install

In Claude Code: `/plugin marketplace add synesis-lang/synesis-skill`, then
`/plugin install synesis@synesis-lang`. In Claude Desktop (Code tab): **+ → Add plugins** →
`synesis-lang/synesis-skill`, or **Customize → Plugins → Add** with the
`synesis-plugin-<version>.zip` attached to each [release](../../releases).

**Other agents (open source, any model).** The skill is a plain `SKILL.md` folder and also runs in
[OpenCode](https://opencode.ai) with any OpenAI-compatible model, cloud or local (llama.cpp,
Ollama). Copy or link `plugin/skills/synesis` to `~/.config/opencode/skills/synesis` (or a
project's `.claude/skills/synesis`). There the coder uses the `api` backend; `handoff` needs Claude
Code's subagents. Tested on 2026-12-11 with Qwen4-35B-A3B on llama.cpp: install, validate, code one
interview, accept, anchor, project view, results page and an ArcadeDB MCP query.

## Repository layout

```
plugin/                the plugin folder (the only one submitted to the Claude plugin directory)
  .claude-plugin/        plugin.json
  skills/synesis/        SKILL.md, references, scripts (install.*, sk.py, sklib/), dashboard, example
  docs/                  guide for researchers (English; Portuguese translation in docs/pt/)
  README.md  LICENSE  NOTICE  PRIVACY.md
.claude-plugin/        marketplace.json (lists the plugin so the repository works as a marketplace)
tests/                 pytest
tools/                 build_dist.py (the zip), check_plugin.py (the directory checklist),
                       build_references.py (regenerates references/language.md)
proof/prova/           the end-to-end proof, with the full run record
```

## Development

```bash
pip install -r requirements-dev.txt     # the exact Synesis versions the installers pin
pytest -q
python tools/check_plugin.py --strict   # layout, manifest, README, license, disclosure, version sync
python tools/build_dist.py              # dist/synesis-plugin-<version>.zip
```

**Smoke test before each release**, in Claude Desktop (Code tab) and in the VS Code extension, on a
copy of `proof/prova`: install the plugin; `sk.py locale` (check `suggested_profile`); `sk.py code
... --backend handoff`, answer the request, run it again until `complete`; `sk.py review --open`;
`sk.py campaign split --tune 2 --test 1` and `campaign compare` of two folders, open the page,
export and `campaign import` the file. About an hour; the automated tests do not open a host.

See [CONTRIBUTING.md](CONTRIBUTING.md). Releases are made by tagging `vX.Y.Z`; the CI runs the tests
and the plugin checks, then attaches the zip to a GitHub Release with the notes of
[CHANGELOG.md](CHANGELOG.md).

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

## License

Apache License 2.0: see [LICENSE](LICENSE) and [plugin/NOTICE](plugin/NOTICE). The Synesis packages
that the plugin installs are separate works under their own license (AGPL-3.0-only with the Synesis
Data-Output Exception). If you use Synesis in academic work, please cite it.
