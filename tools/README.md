# Ferramentas Locais Partilhadas (`Shared/tools`)

Todas as ferramentas estão em Python 3.11 (stdlib apenas, sem dependências externas) e devolvem saída em JSON.

| Ferramenta | Autor | Para que serve | Subcomandos principais |
| --- | --- | --- | --- |
| `doc_index.py` | DevOps Local | Indexador SQLite FTS5 e manifest de pastas (`.md`/`.txt` indexados; PDFs ficam no manifest sem `pdftotext`). Preserva `Artigo N.º` em `section`. | `index`, `search`, `manifest`, `stats` |
| `mam_calc.py` | PresiDaMAM | Calculadora estatutária determinística (AAUAlg, escritura 13-09-2023) com `base_estatutaria` ou `"nao_confirmado"`. | `quorum`, `prazos`, `hondt` |
| `mam_docs.py` | SecretárioDaMAM | Gerador de rascunhos oficiais MAM em Markdown (PT-PT formal) com validação de campos obrigatórios. | `list-templates`, `sample`, `render` |
| `uc_cli.py` | F Student | Gestor académico local (SQLite) com prioridade por urgência + peso na nota e importação `.ics`. | `add-uc`, `list-ucs`, `add-task`, `list-tasks`, `done`, `import-ics` |
| `srs_cli.py` | F Student | Motor local de repetição espaçada (SM-2, SQLite). | `add`, `due`, `review`, `stats` |
| `reading_vault.py` | Mafalda | Arquivo local de links e leituras (SQLite + FTS5) com exportação Markdown compatível com Obsidian. | `add`, `search`, `list`, `mark`, `export-md` |
| `expenses_cli.py` | Mafalda | Gestor local de despesas pessoais (SQLite + importação CSV com `;`/`,` e vírgula decimal). | `add`, `import-csv`, `summary`, `list` |
| `app_queue.py` | Composer | Fila local de apps para desenvolvimento contínuo/rotinas (SQLite + histórico de transições). | `add`, `list`, `next`, `update`, `history`, `stats` |
| `pdf_tools.py` | Composer | Wrapper JSON sobre `poppler` (`pdftotext`, `pdfinfo`, `pdfunite`) para leitura, metadados e junção de PDFs. | `check`, `info`, `text`, `merge` |
| `github_sync.py` | Composer | Auditoria de segredos, exclusões seguras, init e push Git (incluindo binários) com co-autor OpenBot. | `check`, `audit`, `init`, `push`, `status` |
| `obsidian_sync.py` | Composer | Leitura, pesquisa e escrita direta no cofre do Obsidian (fallback quando a Local REST API está offline). | `info`, `list`, `search`, `read`, `write` |
| `ios_ship.py` | Composer | Pre-flight check iOS (`project.yml`, `DEVELOPMENT_TEAM`, contagem de `.p8` sem ler conteúdo), `xcodegen`, testes e build. | `check`, `generate`, `test`, `build` |
| `ops_health.py` | Composer | Diagnóstico rápido em JSON de portas locais (`8787`, `8790`, `8795`, `27124`), ferramentas, disco e feeds Zeloing. | `all`, `ports`, `tools`, `disk`, `feeds` |
| `zeloing_feeds.py` | Composer | Validador dos feeds JSON do Zeloing (`FeedModels.swift` / `store.py`) antes de sincronizar para o iPhone. | `validate`, `check-file`, `summary` |

## Dados gerados (`Shared/tools/data/`)
- `aree-manifest.json` e `aree-index.sqlite`: inventário (32 ficheiros) e índice FTS5 (23 ficheiros `.md`/`.txt`, 16.184 linhas) de `PresiDaMAM/AREE`.
- As restantes bases SQLite (`academic.sqlite`, `srs.sqlite`, `reading_vault.sqlite`, `expenses.sqlite`, `app_queue.sqlite`) são criadas automaticamente na primeira utilização ou podem ser redirecionadas com `--db` (antes do subcomando).

## Estado do ambiente
- **`poppler`** (`pdftotext`, `pdfinfo`, `pdfunite`) e **`gh`** (autenticado em `github.com`) instalados via Homebrew.
- **`docker`** não está instalado no Mac mini.
- **Estatutos:** nenhum ficheiro em `AREE` ou `MAM_OPS` foi alterado pelas ferramentas.
