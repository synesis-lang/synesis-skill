# Writing a template the coder and the researcher can share

The template is the method. synesis-coder sends each field's DESCRIPTION and
GUIDELINES to the model; anyone who receives the project runs the same
instructions. A field without GUIDELINES is coded by improvisation (the coder
falls back to the DESCRIPTION alone, or to nothing).

## Rules

- **GUIDELINES in every field**, including fields filled by hand (they document the
  criterion for the human who decides). `sk.py check` blocks coding otherwise.
- **The template compiles.** `sk.py check` prints `NOT OK` on any compiler error, not only on
  the rules below.
- **Declare the source** (next section): every template has `SOURCE FIELDS`.
- **One atomic instruction per field**: what to extract, what not to, in what form.
- **Correct / Wrong pairs** instead of dense prose; rules that prose loses, a pair keeps.
- **Examples from another topic**, never from the sources to be coded (the model copies them).
- **No `#` inside GUIDELINES**: there a comment reaches the model. Use `#` only for section titles.
- **No GUIDELINES line that starts with `End`**: the compiler reads it as the end of a block,
  and the template does not compile (`sk.py check` prints `NOT OK`). Other keywords at the start
  of a line (Include, Item, Source, Field, Topic, Bundle) are kept as written.
- **DESCRIPTION defines, GUIDELINES instruct.** The coder sends both.
- A field value may continue on indented lines.

## Declare the source

A quotation is evidence only if a reader can tell which text it came from: which edition, which
transcription, which version of the file. The `SOURCE FIELDS` block is where the project says
this. Without it the SOURCE blocks come out empty and the project can be checked only by whoever
still has the folder.

Ask the researcher **what the project states about each source**, and separate two uses:

- **Declared metadata**: facts about the source that the researcher knows (edition, year,
  publisher, date of an interview, kind of document, how the text was prepared). Declare them
  `ON BIBLIOGRAPHY` (or `ON DATASET` for TOML records). The value comes from the `.bib` entry,
  typed by the researcher, **never from the model**; the compiler refuses the project
  (`SYNESIS_E079`) while the `.bib` entry lacks it. Never write these fields in a SOURCE block:
  the compiler refuses a value written there (`SYNESIS_E300`), even one equal to the `.bib`.
- **Descriptions of the source**: what the model writes about the source as a whole, when the
  research asks for it (a summary, the genre the model identifies). An ordinary SOURCE field,
  with GUIDELINES like any other.

Field names are the researcher's choice. A book chapter, for example:

    SOURCE FIELDS
        REQUIRED year ON BIBLIOGRAPHY
        REQUIRED publisher ON BIBLIOGRAPHY
    END SOURCE FIELDS

    FIELD year TYPE TEXT
        SCOPE SOURCE
        DESCRIPTION Year of the edition that was read and paginated
        GUIDELINES
            Taken from the title page of the copy that was coded, through the .bib entry.
            Correct: 2019 (the reprint whose pages the annotations cite)
            Wrong: 1867 (the year of the first edition, when the copy is a later reprint)
        END GUIDELINES
    END FIELD

`publisher` needs its own `FIELD` block in the same way, with GUIDELINES.

The compiler checks these values only once SOURCE blocks exist, that is, after the first run.
Before that, read each `.bib` entry with the researcher: no missing year, no note saying something
is still to be checked. Which file holds the text of each source is not yet something the template
can declare; the run records keep the exact text sent to the model and its hash.

## Project file

    PROJECT name
    TEMPLATE "template.synt"
    INCLUDE BIBLIOGRAPHY "referencias.bib"
    INCLUDE ANNOTATIONS "anotacoes"        # a folder: runs add one file per source
    INCLUDE ONTOLOGY "ontologia"           # a folder: an empty .syno file does not compile
    DESCRIPTION
    One paragraph on the project; the coder sends it to the model.
    END DESCRIPTION
    QUESTIONS
        Q1: ...
    END QUESTIONS
    EXPORT JSON
        OUTPUT "saida/name.json"
        GENERATED_AT "2026-01-01T00:00:00Z"   # fixed: exports become reproducible
    END EXPORT
    END PROJECT

## Choosing field types

Ask what the researcher wants to read at the end, then map:

| They want | Field type |
|---|---|
| the exact words of the source | QUOTATION |
| an analytic memo | MEMO |
| free or emerging codes | CODE (concepts defined later in the ontology) |
| relations stated by the source (cause, enables, restricts) | CHAIN with ARITY and RELATIONS |
| a closed list of categories | ENUMERATED with VALUES |
| an ordered scale with labels | ORDERED |
| a number in a range | SCALE with FORMAT |
| a theme that groups concepts | TOPIC (ontology scope) |

Check each type with `synesis help-field <TYPE>` and `PY sk.py help --lookup TYPE_<TYPE>`;
search anything else with `PY sk.py help <words>` (see `help.md`).

**Start from a case study.** `PY sk.py help --category case_study` lists nine complete
projects adapted from real research (literature review with epistemic status, factors
with sign and condition, a term across passages, news framing, linked assessments,
survey answers, topical index as SKOS, participatory diagnosis, causation coding).
Copy the closest one and adapt its vocabulary; its code compiles.

**Language of the template.** Keywords stay English. DESCRIPTION, GUIDELINES, value
descriptions, QUESTIONS and DESCRIPTION of the project are written in the researcher's
language (SKILL.md §0b); field names and values may be too (`snake_case`, no spaces,
preferably no accents).

A complete, small, working example: `SKILL_DIR/examples/prova/template.synt` (fictitious sources; copy it as a starting point).
