---
name: swiftui-pro-native-craft
description: "Excelência de design e execução nativa em SwiftUI (iOS 17+),
  inspirada nas Apple Human Interface Guidelines e na skill swiftui-pro:
  tipografia nativa, materiais, Canvas/shaders, Dynamic Type, háptica, dark mode
  real, widgets iOS e Live Activities."
---

# SwiftUI Pro (Native iOS Craft)

Usa esta skill sempre que desenhares ou refatorares interfaces nativas **SwiftUI (iOS 17+)**.

## 1. Princípios de Design Nativo (sem parecer web portada)
- Desenha para o **polegar**: ações frequentes na metade inferior do ecrã; informação passiva e título editorial no topo.
- Respeita **safe areas**, *notch*/Dynamic Island e margens consistentes (`16–20pt` horizontais).
- Evita empilhar `RoundedRectangle` opacos com `stroke` cinzento à volta de cada linha (é o aspeto mais amador em SwiftUI). Prefere **agrupamento limpo por espaço, divisores `0.5pt`, fundos subtis ou materiais translúcidos**.
- Dá profundidade com **luz e elevação subtil** (ex.: borda superior 0.5pt branca a 10–14% de opacidade + gradiente radial discreto) em vez de sombras pretas pesadas.

## 2. Tipografia e Dynamic Type
- Usa `Font.system(..., design: .serif / .default / .rounded / .monospaced)` combinando no máximo 2 famílias + `.monospacedDigit()` para métricas.
- Respeita `Dynamic Type` sempre que possível; evita tamanhos fixos minúsculos (< 11pt).
- Cria contraste forte através de **peso** (`.light` vs `.semibold`/`.bold`), **tracking** (ligeiro negativo em títulos grandes, positivo em etiquetas `CAPS`) e **cor semântica** (`.primary`, `.secondary`, `.tertiary`).

## 3. Componentes e Visualização de Dados
- Para gráficos, usa **Swift Charts** com linhas/áreas suaves (`.interpolationMethod(.catmullRom)`), gradientes subtis por baixo, eixos limpos e **zero grelhas ruidosas**.
- Para gráficos herói e peças vivas, usa `Canvas` + `TimelineView` (ou `MeshGradient` quando alvo for iOS 18+) com atenção à performance a 60/120 Hz.
- Para transições entre estados e abas, usa `matchedGeometryEffect`, `.contentTransition(.numericText())` e `.symbolEffect(...)` onde acrescenta clareza.

## 4. Háptica, Dark Mode e Acessibilidade
- Associa **feedback háptico discreto** (`sensoryFeedback` ou `UIImpactFeedbackGenerator`) às ações principais (concluir, alternar, virar cartão, iniciar foco).
- Em **Dark Mode**, usa preto profundo/obsidiana (`#06070A` a `#0D1017`) e elevação por **luminosidade subtil**, não apenas cinzento lavado.
- Respeita `accessibilityReduceMotion` e garante contraste mínimo 4.5:1 e alvos de toque ≥ 44×44pt.
- Em todas as vistas principais, inclui `#Preview` com dados realistas para validação visual imediata no Xcode Canvas.

## 5. Widgets iOS e Live Activities
- Define cores estáticas por `colorScheme` com uma variante translúcida baseada em `widgetRenderingMode`, porque nos modos **Transparente** e **Matizado** do ecrã principal o iOS remove o fundo e pinta por opacidade — cores opacas fazem o widget aparecer como um quadrado branco.
- Aplica a mesma estratégia de cores e fundo translúcido às **Live Activities**.
- Inclui guardas de altura e progresso em barras/preenchimentos dinâmicos para evitar dimensões inválidas ou overflow.
- Valida os widgets no simulador nos modos **Predefinido**, **Escuro**, **Transparente** e **Matizado** (além de ecrã bloqueado, Live Activity e Dynamic Island sempre que aplicável).
