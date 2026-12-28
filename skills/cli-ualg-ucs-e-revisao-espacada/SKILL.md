---
name: CLI UAlg (UCs e Revisão Espaçada)
description: Como gerir cadeiras, avaliações e prioridades académicas com `uc_cli.py` e revisões SM-2 com `srs_cli.py` no Mestrado em Engenharia Informática (UAlg).
example-prompt: Lista as minhas tarefas académicas por prioridade e verifica quantos flashcards estão prontos para revisão hoje.
---

# CLIs Académicas (`uc_cli.py` e `srs_cli.py`)

Ambas as ferramentas estão em `/Users/afonsobitoque/OpenBot/Shared/tools/` (Python 3.11 stdlib, SQLite local, saída JSON).

## `uc_cli.py` (UCs e entregas)
- Subcomandos: `add-uc`, `list-ucs`, `add-task`, `list-tasks`, `done`, `import-ics`.
- Base por omissão: `/Users/afonsobitoque/OpenBot/Shared/tools/data/academic.sqlite` (ou `--db` / `$UC_DB_PATH`).
- Ordena tarefas automaticamente por urgência e peso na nota.

## `srs_cli.py` (Repetição espaçada SM-2)
- Subcomandos: `add`, `due`, `review`, `stats`.
- Base por omissão: `/Users/afonsobitoque/OpenBot/Shared/tools/data/srs.sqlite` (ou `--db` / `$SRS_DB_PATH`).

## Procedimento
1. Confirma flags exatas com `--help` antes de escrever comandos novos.
2. Usa **F Student 2** para pesquisa científica/dissertação e **F Student** para organização de estudo/prazos.
3. Atualiza resumos de matéria e planos relevantes em `OpenBot/UAlg/` no Obsidian.
4. Não inventes prazos nem pesos de avaliação; marca `[POR CONFIRMAR: ...]` quando faltar confirmação.

## Como verificar
- Respostas baseadas em saída JSON real das CLIs.
- Prazos ou revisões registados confirmados com `list-tasks` ou `stats`.
