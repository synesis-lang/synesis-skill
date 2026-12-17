# Running synesis-coder through the skill

`sk.py code` runs the coder's own modes (document, abstract, ontology) as a
library. The coder builds every prompt from the template and validates every
answer; the skill only decides *who answers* and *records everything* in
`runs/<id>/`.

## Run record

| Path | Content |
|---|---|
| `manifest.json` | versions, backend, model, mode, target, project state before the run, input hashes, outputs, status |
| `inputs/` | the source exactly as sent (raw copy + cleaned text, or the single .bib entry) |
| `requests/`, `responses/` | every request and answer, including correction rounds |
| `calls.jsonl` | API calls (api backend) |
| `output/` | what the run produced; `accept` copies it into the project |
| `runs/decisions.jsonl` | human decisions: template approval, acceptance, triage, corrections |

`runs/` is research data: version it. Request ids hash everything that
determines the answer; an answer can never be applied to a different request.
If the project changes while a run is pending or before it is accepted, the run
becomes `stale` and must be started again; `accept` also refuses outputs whose
hash differs from the manifest. Anchoring compares each accepted file with the
source text of the run that produced it.

## Backends

**api**: the coder calls the model from the `.env` settings
(`SYNESIS_CODER_BACKEND`, `SYNESIS_CODER_API_URL`, `SYNESIS_CODER_API_KEY`,
`SYNESIS_CODER_MODEL`; OpenRouter + Sonnet 5.5 needs `SYNESIS_CODER_REASONING_EFFORT=low`).
Create the `.env` with empty values and let the researcher paste the key into the
file. Never ask for a key in the chat. Use `--env-file` only for a file the researcher points to.

A **local** model works the same way through its OpenAI-compatible server; no key is needed:

    SYNESIS_CODER_BACKEND=openai
    SYNESIS_CODER_API_URL=http://<host>:<port>      # llama.cpp server or Ollama; the client adds /v1
    SYNESIS_CODER_MODEL=<model name the server reports>
    SYNESIS_CODER_REASONING_EFFORT=none             # reasoning models: faster, steadier JSON

`none` is the value the llama.cpp server documents for turning reasoning off; a model's own
template may name it differently (Qwen4's native template says `off`), so note the engine when you
record a setting. The project `.env` (and `--env-file`) wins over variables inherited from the
computer, for the names it declares; `sk.py code` prints which inherited names it replaced (never
the values), and `sk.py where` shows the effective destination before a run.

Pass `--concurrent 1` to `sk.py code` when one GPU serves the model (the default 3 makes
the calls wait for each other). Report the time of the pilot instead of a cost.
This is the only backend in agents other than Claude Code.

**handoff** (Claude Code only: it needs subagents): no API key; the researcher's own Claude Code session answers. This is
ordinary use of Claude Code by its subscriber: the coder never touches
credentials. Loop:

1. `sk.py code ... --backend handoff --model "<your model id> (Claude Code session)"`
2. For each pending `runs/<id>/requests/<rid>.md`, launch a **fresh subagent**
   (general-purpose) with exactly this prompt:

   > You are acting as the language model for one request of a qualitative-coding
   > tool. Read the file `<run>/requests/<rid>.md` and answer it exactly as it
   > instructs, as an API model would: follow its SYSTEM and USER sections, use only
   > the source text inside it, and add no commentary. Then write ONLY your raw
   > answer (no markdown fences, nothing else) with the Write tool to
   > `<run>/responses/<rid>.txt`. Do not read or modify any other file. Reply "done".

   Never answer requests yourself in the main conversation: you know the
   project, the researcher's hopes and earlier answers; an API call does not.
   Independent requests can go to subagents in parallel. For many small requests
   (ontology: one per concept) a subagent may take a group, told to treat each
   request on its own; prefer one per request when quality matters most.
3. `sk.py code project.synp --run <id>`: repeat 2-3 until `complete`.

Typical passes: document 2-3, abstract 2, ontology 2. Responses that end up
unused (a free-text fallback answered before the JSON answer existed) are listed
in the manifest as `unused_responses`; they are harmless and stay in the record.

Not yet measured: whether a handoff answer matches an API answer from the same
model (the request reaches the subagent inside Claude Code's own system prompt).
The skill's proof compared different models only.

## Internal codebook (synesis-coder 0.16.0+)

The coder builds, on every run, the equivalent of a researcher's codebook from the project's
annotations on disk and puts it in every extraction prompt, in both backends (a handoff request
carries it in its SYSTEM section; the subagent uses it like any other instruction):

- **concept cards**: for the most used concepts, uses, sources and one excerpt where the concept
  was applied (no chains: with them the model copied `X -> INFLUENCES -> central_concept`);
- **examples per value**: for each CHAIN relation and each ENUMERATED/ORDERED value, the same
  number of examples, with no frequency.

What follows for the way you work:

- **Accept before the next source** matters more now: each accepted source enriches the cards
  the next one receives. The first sources of a new project have no cards; only the template
  guides them. A short pilot reviewed by the researcher gives the next runs better examples.
- **The researcher's corrections feed the coder.** A correction made in a `.syn` changes the cards
  on the next run; nothing else needs to be done. Say this in plain words when you hand over a
  review (§4b).
- **The reference being coded never appears in the cards** (the coder excludes the batch's own
  sources), so re-coding an annotated source does not copy its previous annotation. Its concepts
  are still in the concept list, as before.
- **Setting**: `SYNESIS_CODER_CODEBOOK` in the project `.env` (`0` turns it off; a number caps the
  cards, default 200). The manifest records the effective setting (`codebook`). Do not turn it off
  on your own: it is a decision of the researcher (`sk.py decide`).
- Measured on one project (20 references, Qwen 4 35B-A3B): half the new concepts, better choice
  of relation, same fidelity to the text and the GUIDELINES. Do not promise more.

## Verification during extraction (`--verify`, experimental)

`sk.py code project.synp --backend api --mode abstract --target <bibref> --verify` adds a triage
without a model (quotation not found in the source, concept new to the project, short label outside the
excerpt, for TEXT fields the project's annotations use as excerpt labels), sends only the suspect ITEMs to the critic (`SYNESIS_CODER_CRITIQUE_MODEL`)
and repairs them when the critic prefers a candidate that compiles. API backend only: the critic
cannot be answered by handoff. A suspect the critic keeps above its threshold goes to the
reading queue (`pending` in the coder report) instead of counting as accepted. The critic's tokens
are reported apart (`coder_report.usage.critic` in the manifest): tell the researcher the cost.

## Reproducibility (tell the researcher)

- **Re-running the protocol** (same template, same pipeline, same validator)
  gives *similar*, not identical, annotations: model inference is not deterministic.
- **Reconstructing a recorded run** gives *these* annotations, analytic JSON,
  reports and dashboard byte for byte: `sk.py rebuild project.synp --out <dir>`
  (tested from a copy in another folder).

## When the coder refuses the project (C020)

From synesis-coder 0.16.0 the coder reads the project with the compiler. If `synesis compile`
would refuse it (an INCLUDE that does not exist or cannot be read, a missing dataset file, an
invalid template), `sk.py code` records the run as failed with `error_code: C020` and the
compiler's diagnostics in `error`. Fix the project first (`synesis compile` shows the same
problems); nothing was coded.

## Excerpts checked during coding (synesis-coder 0.17.0+)

In `document` mode an excerpt that is not in the source text becomes a correction request (by
handoff: one more pending request; copy the passage exactly). If it still fails, only that ITEM is
left out: the valid ones go to the `.syn` and the others to `<name>.syn.rejected` in the run
folder. The run can end as `complete` with rejected ITEMs: always tell the researcher how many and
show them. A correction answer must return every ITEM it received, not fewer.

## Annotation phases (SEP-0003)

A project may declare `PHASE ANNOTATIONS` blocks. `sk.py` does not run them. Use synesis-coder with
an API model (`synesis-coder phase <project> <name>`, or `document|abstract --phase <name>`), and
`synesis compile --until-phase <name>` to check the project between phases.

## Issues of older versions the skill still guards against

The installers pin synesis 0.18.0 and synesis-coder 0.17.0, which fix these. The skill detects
the installed version and only applies the guards below with older ones:

- Before synesis 0.16.0, an empty `.syno` does not compile, so `synesis-coder ontology` cannot
  create a first ontology. During `sk.py code --mode ontology` only, empty content is treated as
  "no blocks".
- Before synesis 0.16.0, continuation lines of field values are dropped by the compiler
  (`sk.py check` lists them; see `template_design.md`).
- Before synesis-coder 0.15.1, `anchor` skips sources without an abstract and checks only the
  first QUOTATION field. `sk.py anchor` is still the one to use: it reads the sources from the
  inputs of the run that produced each accepted file.
