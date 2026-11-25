# Contributing

Thank you for your interest in the Synesis plugin for Claude. Be respectful, constructive and
professional in all interactions.

## Setup

```bash
git clone https://github.com/synesis-lang/synesis-skill
cd synesis-skill
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt               # the exact Synesis versions the installers pin
pytest -q                                         # tests
python tools/check_plugin.py --strict             # the directory checklist, mirrored
python tools/build_dist.py                        # builds dist/synesis-plugin-<version>.zip
```

## What goes where

- `plugin/` is **the plugin**, and the only folder submitted to the Claude plugin directory. Keep it
  small: text files only, nothing above 256 KiB, no compiled code, no secrets.
- `tests/`, `tools/` and `proof/` are development material and stay outside the plugin folder.
- Everything the scripts download or run must be described in `plugin/README.md`, and the versions
  written there must be the ones in `plugin/skills/synesis/scripts/install.*`.
  `tools/check_plugin.py` enforces both.

## Pull requests

1. Open an issue first for anything larger than a fix.
2. Add or update tests; `pytest -q` and `python tools/check_plugin.py --strict` must pass.
3. Update `CHANGELOG.md`, and raise `version` in `plugin/.claude-plugin/plugin.json` for a release.
4. Sign the Contributor License Agreement when the CLA bot asks (once per contributor, for all the
   Synesis repositories): <https://github.com/synesis-lang/synesis/blob/main/CLA.md>.

## License

By contributing you agree that your contribution is licensed under the
[Apache License 2.0](LICENSE), as the rest of the plugin.
