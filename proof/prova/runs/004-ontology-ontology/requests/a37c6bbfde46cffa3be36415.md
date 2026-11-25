# Synesis coder request `a37c6bbfde46cffa3be36415`

You are the language model inside a synesis-coder run. Answer this request exactly as an API model would: follow the SYSTEM text and the messages, use only the source text they contain, and add no commentary.
Your answer must be ONE JSON object that conforms to the JSON SCHEMA below. No markdown fences, no text before or after it.
Write the raw answer to `responses/a37c6bbfde46cffa3be36415.txt` inside this run folder.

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

CODE: desistencia_de_participantes

CORPUS USAGE: 3 occurrence(s) across 3 distinct source(s)

RELATIONS STATED BY SOURCES (evidence of use; do not copy them as field values):
  falta_de_agua -> CAUSA -> desistencia_de_participantes
  desistencia_de_participantes -> CAUSA -> cansaco_dos_participantes

CO-OCCURRENCES (codes in the same ITEM): cansaco_dos_participantes, falta_de_agua

USAGE EXAMPLES:
  Example 1:
    trecho: A rotatividade de voluntários foi o principal obstáculo relatado pelos grupos.
    nota: A fonte aponta a saída e troca de voluntários como o obstáculo mais citado; responde diretamente à Q2.
    codigos: desistencia_de_participantes
  Example 2:
    trecho: No primeiro ano a gente não tinha água, carregava balde da casa dos vizinhos, e muita gente desistiu por causa disso.
    nota: A fonte atribui explicitamente a desistência de participantes à falta de água no terreno. Interpretação: a infraestrutura básica aparece como obstáculo à permanência no grupo (Q2).
    codigos: desistencia_de_participantes
    cadeia: falta_de_agua -> CAUSA -> desistencia_de_participantes
  Example 3:
    trecho: A cada seis meses metade dos voluntários é nova, e a gente tem que ensinar tudo de novo. Isso cansa quem fica.
    nota: A fonte relata a rotatividade de voluntários como obstáculo que exige reensinar e esgota quem permanece (Q2); sugere ameaça à continuidade pelo desgaste do núcleo estável.
    codigos: desistencia_de_participantes
    cadeia: desistencia_de_participantes -> CAUSA -> cansaco_dos_participantes

Generate the ONTOLOGY entry for code 'desistencia_de_participantes'.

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
