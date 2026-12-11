---
description: Synesis - start or continue a research project in the Synesis language, or ask about the language
agent: synesis
---

The researcher typed /synesis $ARGUMENTS

Load the `synesis` skill and follow it. Then, in the researcher's language (if they have not
written anything yet, the language `sk.py locale` suggests):

- If they wrote nothing after /synesis: see whether the current folder has a `.synp` (list names
  only; open no project file). If it has one, measure it (`sk.py size`) and, after section 0,
  offer the numbered menu of section 0c. If it has none, say in two sentences
  what Synesis is (a language for qualitative research projects, and you are its assistant) and
  offer: 1. start a new project, 2. open the example project to learn (`SKILL_DIR/examples/prova`),
  3. ask a question about the language.
- If they wrote `graph <file.mcpb>` (or `grafo`): add that graph access with
  `sk.py graph add <file.mcpb>` (section "Graph access in OpenCode" of the skill).
- If they wrote `help` or a question: answer from `sk.py help` (the reference that matches the
  installed tools), without jargon, and end with one next step they can take.
- Otherwise treat what they wrote as their request.

Confidentiality (section 0) always comes before opening any source.
