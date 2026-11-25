# Synesis coder request `4fcf9e4fd053c3b6be81c8dc`

You are the language model inside a synesis-coder run. Answer this request exactly as an API model would: follow the SYSTEM text and the messages, use only the source text they contain, and add no commentary.
Your answer must be ONE JSON object that conforms to the JSON SCHEMA below. No markdown fences, no text before or after it.
Write the raw answer to `responses/4fcf9e4fd053c3b6be81c8dc.txt` inside this run folder.

## SYSTEM

You are an expert in qualitative analysis and domain ontology.
Generate the structured VALUES of a Synesis ONTOLOGY entry for an analytical code, based on the semantic context derived from the already annotated corpus.

OUTPUT CONTRACT:
- Return ONLY a JSON object with the ONTOLOGY field values
- Provide values only — do NOT write Synesis block keywords (ONTOLOGY, END ONTOLOGY, ITEM, TYPE), field names with colons, or indentation. The system assembles the block.
- Omit OPTIONAL fields you have no content for; include all REQUIRED fields

PROJECT CONTEXT:
Prova ponta a ponta da Skill do Synesis com três fontes fictícias sobre hortas comunitárias urbanas: duas entrevistas e um resumo de artigo.

Competency questions (what this project's structure must allow to answer):
- Q1: Que fatores as fontes associam à continuidade de uma horta comunitária?
- Q2: Que obstáculos as fontes relatam?

ONTOLOGY FIELDS (generate all REQUIRED fields; OPTIONAL only when relevant):

  definicao (TEXT) [REQUIRED]:
    Definition: Definição do conceito com critério de aplicação
    Defina o conceito em uma ou duas frases.
    Diga quando aplicar e, se ajudar, quando não aplicar.
    Não use o nome do próprio conceito na definição.
    Correto: "Alteração duradoura na forma habitual de deslocamento. Não se aplica a uso eventual."
    Errado: "Mudança de hábito é quando o hábito muda."

  grupo (TOPIC) [OPTIONAL]:
    Definition: Tema amplo que reúne conceitos
    Atribua um tema amplo que reúna vários conceitos.
    Reutilize um tema existente sempre que possível.
    Correto: comportamento
    Errado: comportamento_de_quem_pedala_de_manha

## USER

CODE: cultivo_de_ciclo_curto

CORPUS USAGE: 1 occurrence(s) across 1 distinct source(s)

RELATIONS STATED BY SOURCES (evidence of use; do not copy them as field values):
  inseguranca_fundiaria -> CAUSA -> cultivo_de_ciclo_curto

CO-OCCURRENCES (codes in the same ITEM): inseguranca_fundiaria

USAGE EXAMPLES:
  Example 1:
    trecho: A maior dificuldade é que o terreno não é nosso. A gente tem medo de plantar árvore frutífera e perder tudo se o dono aparecer. Por isso só plantamos coisa de ciclo curto, alface, couve, cheiro-verde.
    nota: A fonte identifica a falta de posse do terreno como a maior dificuldade e afirma que ela limita o plantio a culturas de ciclo curto. Interpretação: a insegurança fundiária restringe investimentos de longo prazo na horta (Q2).
    codigos: cultivo_de_ciclo_curto
    cadeia: inseguranca_fundiaria -> CAUSA -> cultivo_de_ciclo_curto

Generate the ONTOLOGY entry for code 'cultivo_de_ciclo_curto'.

## JSON SCHEMA

```json
{
  "type": "object",
  "properties": {
    "definicao": {
      "type": "string"
    },
    "grupo": {
      "type": [
        "string",
        "null"
      ]
    }
  },
  "additionalProperties": false,
  "required": [
    "definicao",
    "grupo"
  ]
}
```
