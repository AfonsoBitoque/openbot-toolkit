# OpenBot Toolkit

Ferramentas CLI determinísticas (Python 3 stdlib, saída JSON) e skills partilhadas usadas pelos meus agentes no OpenBot.

## Ferramentas (`tools/`)

### Construção, Git & DevOps
| Ferramenta | Para que serve |
| --- | --- |
| `app_queue.py` | Fila local de apps para desenvolvimento contínuo (SQLite + histórico de estados). |
| `github_sync.py` | Auditoria de segredos, exclusões seguras, init e push Git (incl. binários). |
| `ios_ship.py` | Pre-flight check iOS (`project.yml`, `DEVELOPMENT_TEAM`, contagem de `.p8`), `xcodegen`, testes e build. |
| `ops_health.py` | Diagnóstico rápido em JSON de portas locais, ferramentas, disco e feeds. |
| `obsidian_sync.py` | Leitura, pesquisa e escrita direta no cofre do Obsidian (fallback sem REST API). |
| `zeloing_feeds.py` | Validação dos feeds JSON da app Zeloing antes de sincronizar. |
| `lockin_bridge.py` | Ponte HTTP local para sincronização com o Lock-In / Zeloing. |

### Documentos, Estudo & Dia a Dia
| Ferramenta | Para que serve |
| --- | --- |
| `doc_index.py` | Indexador SQLite FTS5 e manifest de pastas (`.md`, `.txt` e PDFs via `poppler`). |
| `pdf_tools.py` | Wrapper JSON sobre `poppler` (`pdftotext`, `pdfinfo`, `pdfunite`). |
| `uc_cli.py` | Gestor académico local (UCs, avaliações, prioridades e importação `.ics`). |
| `srs_cli.py` | Motor local de repetição espaçada SM-2 (SQLite). |
| `reading_vault.py` | Arquivo local de links e leituras com pesquisa FTS5 e export Markdown. |
| `expenses_cli.py` | Gestor local de despesas pessoais com importação CSV. |

### Associativismo (AAUAlg / MAM)
| Ferramenta | Para que serve |
| --- | --- |
| `mam_calc.py` | Calculadora estatutária determinística (quóruns, prazos e método de Hondt). |
| `mam_docs.py` | Gerador de minutas e rascunhos oficiais da MAM em Markdown (PT-PT formal). |

## Skills (`skills/`)

### Design & UI/UX
- `art-direction-lookbook` — direção artística, caderno de imagem e estudo de cor (60-30-10, WCAG).
- `brand-identity-system` — identidade visual de marca/produto e regras de diferenciação.
- `editorial-typography-craft` — curadoria tipográfica com licenças abertas e bundling iOS.
- `frontend-design-anti-slop` — direção de arte e UI de nível estúdio sem aspeto genérico.
- `swiftui-pro-native-craft` — execução nativa em SwiftUI (iOS 17+, materiais, háptica, dark mode).
- `ui-ux-pro-max-systems` — arquitetura de sistemas de design (tokens, contraste, densidade, movimento).

### Engenharia & Fluxos
- `desenvolvimento-de-apps-com-composer` — fluxo obrigatório de desenvolvimento sequencial de apps.
- `cli-doc-index-indice-documental` — receita de uso do `doc_index.py`.
- `cli-mam-calculos-e-minutas` — receita de uso do `mam_calc.py` e `mam_docs.py`.
- `cli-ualg-ucs-e-revisao-espacada` — receita de uso do `uc_cli.py` e `srs_cli.py`.
- `trilhos-de-estudo-lock-in` — criação de trilhos de estudo do zero para o Lock-In OS.

## Configuração e uso
Todas as ferramentas funcionam sem caminhos fixos de máquina: por omissão, as bases SQLite são criadas em `tools/data/` e os diretórios de feeds/exportação são relativos à raiz do repositório (`../lockin-feed`, etc.).

Para apontar para outros caminhos na tua máquina, usa `--db` (antes do subcomando) ou estas variáveis de ambiente:

| Variável | Omissão | Ferramenta |
| --- | --- | --- |
| `APP_QUEUE_DB` | `tools/data/app_queue.sqlite` | `app_queue.py` |
| `UC_DB_PATH` | `tools/data/academic.sqlite` | `uc_cli.py` |
| `SRS_DB_PATH` | `tools/data/srs.sqlite` | `srs_cli.py` |
| `READING_VAULT_DB` | `tools/data/reading_vault.sqlite` | `reading_vault.py` |
| `EXPENSES_DB` | `tools/data/expenses.sqlite` | `expenses_cli.py` |
| `OPENBOT_FEED_DIR` | `./lockin-feed` | `zeloing_feeds.py`, `lockin_bridge.py`, `ops_health.py` |
| `OPENBOT_EXPORT_DIR` | `./lockin-export` | `lockin_bridge.py` |
| `OPENBOT_REQUESTS_DIR` | `./lockin-requests` | `lockin_bridge.py` |
| `OPENBOT_EXPORT_STATE` | `./lockin-export/state_export.json` | `ops_health.py` |

Exemplo rápido:
```bash
python3 tools/ops_health.py all
python3 tools/app_queue.py --help
```

## Notas de segurança
- Não inclui bases SQLite (`data/`), logs, `.env`, tokens nem chaves `.p8`.
- Os caminhos pessoais locais foram substituídos por caminhos relativos e variáveis de ambiente.
