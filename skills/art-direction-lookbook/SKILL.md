---
name: art-direction-lookbook
description: Criação de caderno de imagem (lookbook/moodboard) e estudo aprofundado de cor (proporção 60-30-10, temperatura, pigmentos reais, contraste WCAG, superfícies e texturas) para definir a direção artística de uma app antes de programar.
---

# Art Direction & Lookbook

Use esta skill para produzir um **estudo visual completo e um caderno de imagem** antes de mexer no código de interface.

## 1. Estrutura do Caderno de Imagem (*Lookbook*)
Sempre que o utilizador pedir um «estudo», «moodboard» ou «caderno de imagem», produzir:
1. **Visual navegável real:** preferir um ficheiro **HTML/CSS autónomo** (`lookbook.html`, sem dependências externas frágeis além de Google Fonts quando permitido) e/ou imagens geradas/renderizadas de referência para que o utilizador **veja** cores, letras, proporções e ecrãs lado a lado, acompanhado de um resumo em Markdown (`STUDY.md`).
2. **Estudo de Cor (não apenas 3 hexes soltos):**
   - Origem cromática (ex.: papel de algodão e tinta de aparo, obsidiana vulcânica e cinábrio, bronze oxidado e linho, ardósia marinha e âmbar).
   - Proporção **60-30-10** (fundo/superfície dominante, camada secundária/tinta, acento cirúrgico).
   - Escala de neutros com temperatura consistente (nunca cinzento puro `#808080` sem vida).
   - Estados semânticos harmonizados (sucesso, aviso, alerta, descanso/sono, foco, finanças) sem parecer semáforo néon.
   - Tabela de **contraste WCAG** real (AA ≥ 4.5:1 para texto normal, ≥ 3:1 para texto grande e ícones).
   - Estudo comparativo de pelo menos **2 a 3 paletas** completas antes de recomendar uma.
3. **Textura, luz e superfície:**
   - Definir se a app vive de contraste plano editorial, papel subtil (*grain*/ruído mínimo), divisores de `0.5pt`/`1px` ou sombras quase inexistentes.
   - Proibir *glassmorphism* gratuito, brilhos néon roxo/azul e cartões todos com a mesma borda arredondada.
4. **Espécimes tipográficos lado a lado:**
   - Mostrar as fontes candidatas em contexto real (ecrã Hoje, cabeçalho de Briefing, cartões de estudo, dados biométricos).
5. **Pranchas de direção (3 direções no máximo):**
   - Cada direção deve ter: nome evocativo, 1 frase de tese, paleta visual, par tipográfico, ritmo de layout e **um risco criativo** que a distingue de apps vulgares.

## 2. Qualidade e honestidade
- Nunca prometer fontes ou imagens sem verificar licença ou disponibilidade real.
- Explicitar sempre o que já existe na app e o que muda com a nova direção.
- Só avançar para código de produção depois de o utilizador escolher ou aprovar o caderno de imagem.
