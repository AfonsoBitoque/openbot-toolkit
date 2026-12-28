---
name: Trilhos de estudo Lock-In
description: Cria ou reconstrói trilhos de estudo para a app Lock-In OS partindo
  do zero absoluto, com decomposição recursiva de pré-requisitos, ligação por
  nível e `taughtConcepts`, e sem repetir matéria já dominada em `knownConcepts`
  (`state_export.json`). Usar sempre que o utilizador pedir novos trilhos, aulas
  ou planos de estudo no Lock-In OS.
---

## Procedimento

1. **Consultar o conhecimento já dominado**
   - Lê `knownConcepts` em `state_export.json` antes de desenhar o trilho.
   - Se o ficheiro não existir ou não contiver `knownConcepts`, assume zero conceitos dominados e constrói o trilho desde a base.
   - **Regra:** não repitas aulas nem subtrilhos para conceitos presentes em `knownConcepts`, porque o utilizador já os dominou (quiz ≥ 80%).

2. **Decompor o trilho alvo em pré-requisitos recursivos**
   - Começa por listar as aulas finais (nível avançado) do tema pedido.
   - Para cada aula, identifica todos os conceitos técnicos ou da área que o leitor precisaria de conhecer antes da primeira frase.
   - Cria subtrilhos de nível inferior para cada conceito em falta (por exemplo: fundamentos físicos, biológicos, matemáticos ou intuitivos) e repete a verificação sobre cada subtrilho até não restarem termos por explicar — partindo de analogias do quotidiano.
   - **Regra:** nunca assumas conhecimentos prévios da área, porque o utilizador quer aprender tudo do início ao fim sem bloqueios conceptuais.

3. **Estruturar os módulos por camadas**
   - Organiza os módulos em `studies_weekly.json` por níveis progressivos:
     - **Base · Nível 0:** conceitos elementares e analogias intuitivas.
     - **Intermédio · Nível 1:** pontes entre os fundamentos e o tema principal.
     - **Avançado · Nível 2:** módulos principais do trilho.
   - Preenche em cada módulo os campos de nível, pré-requisitos (referenciando os módulos anteriores necessários) e `taughtConcepts` (os conceitos ensinados nesse módulo, que alimentam automaticamente «O que já sabes» ao passar o quiz ≥ 80%).
   - Garante que cada módulo tem quiz com aprovação ≥ 80% e que `isExampleData` se mantém `false`.
   - **Regra:** preserva intactos os dados existentes não relacionados (como a secção Universidade), para não apagar conteúdo do utilizador ao atualizar `studies_weekly.json`.

4. **Delegar quando envolver código da app**
   - Se for necessário alterar modelos, UI ou exportação na app Lock-In OS, delega a programação ao **Composer** em tarefas pequenas e sequenciais.
   - Delega a criação/atualização do conteúdo do trilho ao **Curador Lock-In**.
   - Regista a regra recursiva de pré-requisitos no `AGENTS.md` do projeto se ainda não estiver presente.

## Formato de resposta esperado

- Responde em português de Portugal, de forma direta e concisa.
- Apresenta um resumo estruturado com:
  - Número de módulos por camada (Base, Intermédio, Avançado).
  - Carga total (minutos e semanas estimadas) e total de perguntas de quiz (aprovação ≥ 80%).
  - Confirmação de que `studies_weekly.json` inclui níveis, pré-requisitos e `taughtConcepts`, mantendo `isExampleData: false` e os restantes dados intactos.
  - O próximo passo exato na app: **Lock-In OS → Definições → Sincronizar com OpenBot → «Sincronizar agora»**.

## Verificação

- Valida que `studies_weekly.json` descodifica sem erros face ao `FeedModels.swift` atual, incluindo os campos de nível, pré-requisitos e `taughtConcepts`.
- Confirma que o servidor local devolve o ficheiro idêntico, com `isExampleData: false` e os dados existentes preservados.
- Verifica se a primeira aula de Nível 0 não introduz nenhum conceito técnico sem explicação prévia.
- Indica explicitamente se a importação final no iPhone ainda está por confirmar.
