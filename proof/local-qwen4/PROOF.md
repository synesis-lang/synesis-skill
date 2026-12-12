# Local proof: the assistant with Qwen4 on llama.cpp (OpenCode)

A second proof, next to `proof/prova` (Claude, handoff). Here the coder used a local model through
the `api` backend, and the assistant ran in OpenCode with the same model. All sources are fictitious.
Recorded on 2026-12-11.

## Environment

| Part | Version or value |
|---|---|
| Machine (assistant and tools) | Windows 11 Home 26200 |
| OpenCode | Desktop 2.5.1 (its own engine 2.5.1); terminal CLI 1.19.6 for the scripted steps |
| Synesis tools | synesis 0.17.0, synesis-coder 0.16.0, synesis-help 0.4.1; synesis-skill 0.6.1 |
| Model server | llama.cpp `llama-server`, build `b13151-f7c9e791e`, on a separate machine in the local network (RTX 5060 Ti 16 GB) |
| Model file | `Qwen4-35B-A3B-Ora-2.6bpw` GGUF (two parts), type `IQ3_XXS - 3.0625 bpw`, 23.4 GB; model id `Qwen4-35B-A3B-Ora` |
| Context | 65 536 tokens per slot (4 slots; `/slots` reports 65 536 for each) |
| Chat template | tool calls and `reasoning_effort` supported (`/props` → `chat_template_caps`) |
| Server sampling defaults | temperature 1.0, top_p 0.95, top_k 20, min_p 0 (the coder sends its own temperature: 0 in ontology) |

Coder settings (the project `.env`, not versioned here because it held the lab address):

```
SYNESIS_CODER_BACKEND=openai
SYNESIS_CODER_API_URL=http://<lab-server>:18080
SYNESIS_CODER_MODEL=Qwen4-35B-A3B-Ora
SYNESIS_CODER_REASONING_EFFORT=none
SYNESIS_CODER_LANGUAGE=Brazilian Portuguese
```

`none` is llama.cpp's value for no reasoning; the assistant itself used `reasoning_effort: low`
(OpenCode setting). Runs used `--concurrent 1` (one GPU).

Model check (`sk.py check-model http://<lab-server>:18080`, fictitious content):

```
PASS  models  Qwen4-35B-A3B-Ora (0.0 s)
PASS  chat    'ready' (0.4 s)
PASS  tools   read_file({'path': 'notas_ficticias.txt'}) (0.4 s)
PASS  json    {"trecho": "Sem água encanada, a horta quase acabou.", ...} (2.5 s)
```

## 1. `document-prova/`: coding one interview

The skill's example project (`plugin/skills/synesis/examples/prova`): two fictitious interviews.
Driven by the assistant in OpenCode (Qwen4), each step approved, one interview coded.

| Step | Result |
|---|---|
| Confidentiality asked before any source was opened | yes (modality A recorded) |
| `sk.py code --backend api --mode document --target ent01` | 1 pass, 5 ITEMs in Portuguese; agent step 46 s |
| `sk.py accept` | `anotacoes/ent01.syn` |
| `sk.py anchor` | 5/5 found, `verified=True` |
| `sk.py validate` | 0 errors, 20 warnings: `UndefinedCode` (no ontology built in this proof) |

Record: `runs/001-document-ent01/` (inputs, requests, responses, calls, manifest), `runs/decisions.jsonl`.

## 2. `ontology-telemedicina/`: the ontology phase

The documentation's example (3 fictitious interviews, 12 ITEMs, 11 concepts), with its ontology
removed. Run directly with `sk.py` (same commands the assistant issues).

| Step | Result |
|---|---|
| Before | 37 `UndefinedCode` warnings |
| `sk.py code --mode ontology` (new ontology) | 16 s, 1 pass, 11 calls, 11/11 blocks, Portuguese |
| `sk.py accept`, `validate`, `anchor` | 0 errors, 0 warnings; 12/12 quotations found, `verified=True` |
| Update: 3 blocks deleted (recorded as `manual_edit`), `sk.py code --mode ontology` again | 5 s; only the 3 missing concepts generated; accepted in `002-…syno`; still 0/0 |

Compared with the ontology Claude wrote for the same project
(`reference-ontology-claude-telemedicina.syno`): every definition follows the template's
GUIDELINES (an application criterion; none repeats the concept's name); 10/11 say when not to apply
(Claude 11/11); median 62 words (Claude 52). Topics fragment in both: 9 topics for 11 concepts
(Claude 10). With synesis-coder 0.16.0 an update does not see the existing topics; fixed in the coder
(to be released as 0.16.1), see the CHANGELOG.

Record: `runs/001-ontology-ontology/`, `runs/002-ontology-ontology/`, `runs/decisions.jsonl`.

## What this proof does not establish

- **No human review** of the annotations or of the definitions. `anchor` checks that every quotation
  exists in its source; whether codes, chains and definitions fit the material is the researcher's
  judgment (`sk.py review`).
- One machine and one model file; no repetition to measure stability between runs.
- Small, fictitious projects: nothing about long sessions near the context limit.
- The installer's macOS/Linux path; the OpenCode Desktop window was driven by hand for screenshots,
  not scripted.

## Reproduce

```
cd ontology-telemedicina
# write the .env above with your server's address, then remove ontologia/*.syno
PY sk.py code telemedicina.synp --backend api --mode ontology --target ontology --concurrent 1
PY sk.py accept telemedicina.synp --run <run id>
PY sk.py validate telemedicina.synp && PY sk.py anchor telemedicina.synp
```

`PY sk.py rebuild <project> --out <dir>` regenerates the derived files of each project from these
records.
