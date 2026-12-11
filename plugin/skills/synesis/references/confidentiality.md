# Confidentiality modalities

Everything you read goes to the place where your own model runs: a source file you
open, the output of a command that prints quotations, a dashboard you inspect. In
Claude Code that is Anthropic. Choosing Ollama for the coder does not change what
*you* read. Declare the modality before opening any source, and get the researcher's
agreement.

| Modality | You read | Coder | Guarantee you may state |
|---|---|---|---|
| A, cloud | sources, annotations, diagnostics | API or handoff | none about locality: data goes to your model's provider (Anthropic in Claude Code), and with the API also to the coder's provider |
| B, reduced exposure | methodology, template, fictitious examples, counts | Ollama (local) | the skill does not send the sources; the flow is **not** fully local |
| C, local | nothing; you do not take part | Ollama, run by the researcher (VS Code + `@synesis`) | fully local processing |

## Modality C with a local agent

In an agent other than Claude Code (for example OpenCode), your own model may run on a
machine the researcher controls: their computer or a lab server (llama.cpp, Ollama). Then
you may take part in C, reading sources as in A, **only if**:

- the researcher confirms where **your** model runs and where the **coder's** model runs
  (the project `.env`), and both are machines they control; you never infer it from a model
  name or a URL alone;
- no tool you use sends content elsewhere: no cloud MCP server or connector receives
  source text (a remote graph database with the project's own data is the researcher's
  choice; say that it receives what you query);
- you state the guarantee as: *processing happens on the machines you named*; the skill
  cannot check the network.

Record it: `sk.py decide project.synp --type modality --note "C local agent: <where each model runs>"`.
If the researcher is not sure, use B or A.

## Rules for modality B

- Never open `fontes/`, `anotacoes/`, `.syno`, `runs/*/requests|responses`, or the dashboard.
- Redirect command output you do not need into files you do not read; from the
  terminal take only counts and exit codes. Compiler diagnostics can quote field
  values: do not read them in full.
- The handoff backend is unavailable (it sends the sources to you by design).
- Write the template with fictitious examples only.
- The researcher audits alone, in the dashboard.

Say it plainly: B reduces exposure but a procedural slip (a printed quotation, a
file opened by mistake) exposes data. For data under strict legal or ethical
confidentiality, recommend C before starting.
