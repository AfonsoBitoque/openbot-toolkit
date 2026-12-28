---
name: CLI MAM (Cálculos e Minutas)
description: Receita rápida para usar as ferramentas determinísticas da Mesa da Assembleia Magna da AAUAlg (`mam_calc.py` para quóruns, prazos e Hondt; `mam_docs.py` para minutas oficiais em Markdown) e seguir o fluxo de auditoria.
example-prompt: Calcula os prazos de convocatória para uma Assembleia Magna marcada para o próximo mês e prepara o rascunho em Markdown.
---

# CLIs da MAM (`mam_calc.py` e `mam_docs.py`)

Ambas as ferramentas estão em `/Users/afonsobitoque/OpenBot/Shared/tools/` (Python 3.11 stdlib, saída JSON).

## Quando usar cada uma
- `mam_calc.py`:
  - `quorum`: calcula quórum, assinaturas de iniciativa e maiorias aplicáveis.
  - `prazos`: calcula datas limite estatutárias a partir de uma data base.
  - `hondt`: calcula distribuição de mandatos pelo método de Hondt.
- `mam_docs.py`:
  - `list-templates`: lista templates e campos obrigatórios em JSON.
  - `sample`: imprime um JSON exemplo para um template.
  - `render`: valida o JSON e gera rascunho em Markdown (PT-PT formal).

## Procedimento obrigatório
1. Confirma os argumentos exatos com `--help` antes de executar.
2. Mantém sempre `base_estatutaria` ou marca `[POR CONFIRMAR: ...]` se devolver `"nao_confirmado"`.
3. Para documentos a votar, entregar ou publicar, envia sempre o rascunho para auditoria da **Segunda Opinião** antes de o **RedatorDaMAM** comunicar.
4. Nunca alteres ficheiros em `AREE/` e regista decisões finais em `OpenBot/MAM/` no Obsidian.

## Como verificar
- Cálculos validados com saída JSON de `mam_calc.py` (sem contas de cabeça).
- Rascunhos gerados por `mam_docs.py` com todos os campos obrigatórios preenchidos ou assinalados com `[POR CONFIRMAR: ...]`.
