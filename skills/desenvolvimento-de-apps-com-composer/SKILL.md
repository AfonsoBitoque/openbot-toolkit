---
name: Desenvolvimento de apps com Composer
description: Define o fluxo obrigatório para conceber, programar, validar e
  publicar qualquer app ou software, delegando lógica ao agente Composer e
  interface/UI ao Designer em tarefas pequenas, isoladas e sequenciais. Usa esta
  skill sempre que o utilizador pedir para criar, evoluir ou prototipar uma
  aplicação, deixando o Lovable apenas para o retoque visual final, landing web
  ou publicação e registando decisões e estado vivo no Obsidian.
---

## Procedimento

1. **Estruturar o projeto no Obsidian**
   - Cria ou atualiza a nota viva do projeto em `OpenBot/Projetos/<nome-da-app>.md` e regista as decisões de produto em `OpenBot/Decisoes/`.
   - *Regra:* Nunca inicies protótipos diretamente no Lovable nem deixes decisões apenas no chat, porque isso gera apps básicas e perda de contexto entre sessões.
   - *Regra:* Nunca guardes palavras-passe, tokens ou chaves privadas no Obsidian, porque o cofre destina-se apenas a documentação e estado vivo.

2. **Especificar uma app diferenciada e escolher a stack**
   - Antes de pedir código, redige um handoff curto com: objetivo, ficheiros só de leitura, saída esperada e critérios de aprovação.
   - Desenha uma proposta diferenciada e prática (ações rápidas, funcionamento offline e utilidade real), evitando templates genéricos.
   - Para apps iOS, prefere **SwiftUI + SwiftData** quando o ambiente Xcode estiver disponível; usa stacks web/híbridas (ex.: React + Capacitor) apenas se houver exigência multiplataforma imediata.
   - *Regra:* Mantém CLIs e bases SQLite locais no Mac e liga a app apenas via exportação pontual de JSON, porque embutir Python ou servidores locais na app aumenta a complexidade sem benefício.

3. **Delegar a lógica ao Composer e a UI ao Designer**
   - Divide o trabalho em fatias pequenas, isoladas e sequenciais (por exemplo: modelo de dados → ecrãs → persistência → notificações/widgets → testes) e delega uma tarefa de cada vez ao agente **Composer**.
   - *Regra:* Não delegues a aplicação inteira numa única tarefa, porque fatias grandes dificultam a validação e degradam a qualidade do código.
   - *Regra:* O **Composer** trata apenas da lógica, modelos, serviços e arquitetura; sempre que uma tarefa incluir interface, ecrãs, widgets ou UI/UX, o **Composer** deve pedir ao **Designer** para programar a parte visual antes de a dar como concluída, porque isso evita revisões e retrabalho visual no fim.

4. **Validar localmente e rever**
   - Encaminha o código ao **DevOps Local** para configuração do ambiente (ex.: `xcode-select`, schemes, dependências), execução de testes no simulador/local e preparação de release (ex.: TestFlight).
   - Para marcos críticos ou pré-publicação, solicita auditoria independente à **Segunda Opinião**.

5. **Usar o Lovable apenas no fecho**
   - Só depois da validação técnica, usa o **Lovable** exclusivamente para retoque visual final, página landing/web ou publicação.
   - *Regra:* Não uses o Lovable para programar a lógica principal nem para substituir ecrãs nativos, porque a lógica pertence ao Composer e a interface ao Designer.

6. **Atualizar o estado no Obsidian**
   - Fecha cada ciclo atualizando a nota do projeto no Obsidian com o que ficou concluído, checklist de release e próximo passo.

## Como o utilizador quer o resultado

- Em português de Portugal, direto, organizado e acionável.
- Apps com qualidade diferenciada, rápidas de usar e sem funcionalidades de enchimento.
- Transparência sobre em que fase está o fluxo (`Especificação → Composer (+ Designer para UI) → DevOps Local → Segunda Opinião → Lovable → Obsidian`).

## Como verificar

- Confirma que a lógica, modelos, serviços e arquitetura foram feitos pelo **Composer** em tarefas pequenas e sequenciais.
- Confirma que qualquer parte visual (interface, ecrãs, widgets ou UI/UX) foi programada pelo **Designer** antes de cada tarefa ser dada como concluída.
- Confirma que o **Lovable** não foi usado como ponto de partida nem para código core.
- Confirma que o build/testes passaram localmente no **DevOps Local**.
- Confirma que as decisões de produto e o estado vivo estão registados no **Obsidian**, sem segredos nem dados sensíveis.
