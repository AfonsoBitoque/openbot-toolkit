---
name: CLI doc_index (Índice Documental)
description: Como indexar, gerar manifest e pesquisar documentos locais (Markdown, texto e PDFs após instalar poppler) usando `/Users/afonsobitoque/OpenBot/Shared/tools/doc_index.py` sem alterar ficheiros originais.
example-prompt: Pesquisa no índice de documentos AREE todas as ocorrências sobre quórum da Assembleia Magna.
---

# CLI `doc_index.py`

Ferramenta local em Python (stdlib, saída JSON) em `/Users/afonsobitoque/OpenBot/Shared/tools/doc_index.py`.

## Subcomandos principais
- `index`: indexa uma pasta numa base SQLite FTS5 (preserva `Artigo N.º` em `section`).
- `search`: pesquisa no índice FTS5.
- `manifest`: gera inventário JSON da pasta.
- `stats`: mostra estatísticas da base indexada.

## Procedimento
1. Consulta primeiro `python3 /Users/afonsobitoque/OpenBot/Shared/tools/doc_index.py <subcomando> --help` para confirmar opções exatas.
2. Nunca alteres nem escrevas dentro das pastas de originais (como `AREE/`); lê apenas e guarda índices em `Shared/tools/data/` ou numa pasta de trabalho.
3. Para PDFs, confirma se `pdftotext` (`poppler`) está instalado antes de assumir que o texto dos PDFs foi indexado.

## Como verificar
- O comando devolve JSON válido e indica quantos ficheiros foram indexados/pesquisados.
- Nenhum ficheiro original foi modificado.
