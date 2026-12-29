# synesis-help for agents

`synesis-help` is the reference guide of the language, installed in the same
environment as the compiler. Its generated entries are derived from that
compiler. **It is the only language reference of this skill**: never write a
Synesis construct from memory, look it up. If the command is missing, run the
installer again (SKILL.md §1) instead of guessing. It is English-only;
translate when you relay it.

**Before the first `.synt` or `.synp` of a session**, read three entries:
`AGENT_START` (the loop and the rules), `AGENT_PITFALLS` (what models get wrong)
and `AGENT_FIELD_TYPES` (which type for which need). Two of this skill's rules
prevail over the guide: you never write ITEM blocks, and the researcher approves
every template.

## Commands (JSON contract)

    PY sk.py help <words>                 # = synesis-help search <words> --format=json
    PY sk.py help --lookup <ID or term>   # = synesis-help lookup <term> --format=json
    PY sk.py help --category <name>       # = synesis-help list --category <name> --format=json
    PY sk.py help --lookup=--concurrent   # an option of any command: with "=", because it starts with "--"

Or call `synesis-help` directly through the `bin` path the installer printed.

- Every answer has `help_version`, `synesis_version` (the compiler the guide
  describes), `installed_synesis_version` and `locale`. If `synesis_version` is
  older than the installed one, say the guide may lag.
- `lookup` accepts IDs, keywords (`ARITY`), short forms (`E047`, `chain`),
  commands and options, and returns
  `match` (`id`, `title`, `prefix`, `search`). With `found: false` it returns
  `suggestions`: try one of them before giving up.
- Exit codes: 0 found, 1 not found, 2 usage error.

## What to look up, when

| Situation | Query |
|---|---|
| any keyword, command, option or environment variable | `--lookup <it>`; the whole list: `--lookup INDEX_AZ` |
| a file that does not compile | `--lookup AGENT_FIX_ERRORS`, then the code of the diagnostic |
| writing GUIDELINES | `--lookup AGENT_GUIDELINES` |
| indentation, quotes, values over several lines | `--lookup REF_WRITING` |
| what an exit code means | `--lookup REF_EXIT_CODES` |
| choosing a design for a new project | `--category case_study`, then `--lookup CASE_...` |
| writing a field of a given type | `--lookup TYPE_<TYPE>` |
| a compiler diagnostic | `--lookup SYNESIS_E0NN` |
| qualifying claims (status, sign, condition) | `help bundle status`, `--lookup MOD_BUNDLE` |
| records in TOML instead of typed metadata | `--lookup MOD_ON_BIBLIOGRAPHY` |
| linking projects | `--lookup GUIDE_MULTIPROJECT` |
| taxonomy, synonyms, SKOS | `--lookup MOD_ROLE`, `--lookup BLOCK_EXPORT` |
| fine-tuning data that keeps the status | `--lookup BLOCK_EXPORT` (ALPACA) |

## Case studies

Nine complete projects (template, annotations, ontology, `.synp`, exports)
adapted from real research, with fictitious names and excerpts. Each one is
compiled by the guide's own checks, so its code is valid for the installed
compiler. To start a project from a case:

1. Read the case (`--lookup CASE_...`) and show the researcher its research
   question and "Design decisions" in their language.
2. Copy the code blocks: the first line of each block is its file name.
3. Rename fields and values to the researcher's vocabulary, rewrite the
   GUIDELINES with pairs from their material, then `PY sk.py check`.
