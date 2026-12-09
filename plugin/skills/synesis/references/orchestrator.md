# Orchestrator profile: refining the extraction before the whole corpus

Read this only in the **orchestrator** profile (SKILL.md §0a). The goal is a template that codes the
corpus well, measured by the researcher's own judgement, before spending on thousands of sources.
synesis-coder executes; you orchestrate; the researcher decides.

## Before the first round

1. The template has GUIDELINES in every field (`PY sk.py check`) and the researcher has imported at
   least one review (`PY sk.py review --import`). Otherwise recommend the didactic profile.
2. Agree and **record** the stopping rule and the limit of rounds before the first round:
   `PY sk.py decide project.synp --type campaign --note "stop: two rounds without preference for the
   candidate, or 5 rounds"`. `campaign status` applies exactly this rule.
3. Agree who judges and how much time a round may take (2–5 hours for 40–60 sources is typical).
4. Draw the parts once: `PY sk.py campaign project.synp split --tune 40 --test 20`. The TEST part is
   reserved: you never read it, run it or mention its sources until the stopping rule is met.

## One round

1. **Version A**: the current state. Round 1: `campaign baseline --part tune --out runs/campaign/r1/A`.
   Later rounds: the previous candidate.
2. **Version B**: run synesis-coder on the TUNE part with the template under test:
   `campaign bib --part tune --out runs/campaign/tune.bib`, then
   `synesis-coder abstract --project project.synp --input runs/campaign/tune.bib
   --output-dir runs/campaign/r1/B --per-reference --json runs/campaign/r1/B.json
   --report-dir runs/campaign/r1/report` (exit code 3: some task is incomplete; read
   `synesis-coder status`). With a model API key in `.env`, or by handoff (`sk.py code`).
   **Internal codebook in version B.** The coder builds cards and per-value examples from the
   project's current annotations; the TUNE sources being re-coded are excluded automatically, so
   B does not copy A. When the proposal only rewords GUIDELINES, keep the codebook on. When it
   **changes the meaning of a field or of a value**, the examples (written under the old template)
   pull B toward the old use: run B with `SYNESIS_CODER_CODEBOOK=0`, say so, and record it with
   `sk.py decide`. The manifest records the setting either way.
3. **Blind comparison**: `campaign compare runs/campaign/r1/A runs/campaign/r1/B --label r1`. Give the
   researcher the page; do not say which version is which (you do not know it either: the key is in
   a separate file).
4. **Import**: `campaign import <exported file>`. Report the counts and the interval of the share of
   sources where B was preferred; with few decisive judgements, say the interval is wide.
5. **Diagnose before proposing.** Read the judgements and their notes. Group the problems by class
   (`references/triage.md`): ambiguous instruction, model failure, source conversion, interpretive
   divergence. Only an *ambiguous instruction* justifies a template change; a model failure is a
   model or setting question; a source problem is a data question.
6. **Propose** a change to the GUIDELINES of the fields involved, as a copy of the template
   (`proposed.synt`): prefer Correct/Wrong pairs over more prose (small models lose dense prose).
   Separate a change of wording from a change of method, and say which one it is.
7. **Check and ask**: `campaign template proposed.synt` shows the diff and checks that the project
   compiles. Show the diff to the researcher. Only after an explicit yes:
   `campaign template proposed.synt --approve --note "<what and why>"` (both hashes are recorded).
8. `campaign status`: continue, or stop.

## After the stopping rule

1. `campaign use-test` (once; a second use is refused and the sources stay marked as exposed).
2. Run the final template on the TEST part and compare with the baseline of the TEST part, blind, as
   above. This is the only result that speaks for the corpus; the TUNE rounds were used to choose.
3. Only then code the whole corpus.

## Limits to say plainly

- Preference in a blind comparison is not accuracy: without a gold standard, it says which version
  the researcher prefers, not how many annotations are right.
- The TUNE part was used to choose: its improvement is optimistic. Only the TEST part counts.
- The coder's internal codebook changes as annotations are accepted: two runs a week apart do not
  see the same examples. Compare versions run on the same project state (`project_state_before`).
- You never change the template, the skill or the coder settings on your own. Every change is a
  proposal; the decision is recorded.
