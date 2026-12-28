---
name: ui-ux-pro-max-systems
description: Arquitetura de sistemas de design (tokens primitivos, semânticos e de componente), pares tipográficos, contraste WCAG, densidade de informação e regras de movimento com prioridade UX.
---

# UI/UX Pro Max (Sistemas, Tipografia e Movimento)

Usa esta skill para estruturar **tokens reutilizáveis**, **hierarquia tipográfica**, **contraste acessível** e **micro-interações** consistentes entre vários ecrãs.

## 1. Arquitetura de Tokens em 3 Camadas
Nunca espalhes cores hex, tamanhos ou paddings "mágicos" pelas vistas:
1. **Primitivos:** escala de neutros, cores base, escala de raios (`8, 14, 22, 999`), escala de espaçamento (`4, 8, 12, 16, 24, 32, 48`).
2. **Semânticos:** `canvas`, `surface`, `surfaceElevated`, `hairline`, `textPrimary`, `textSecondary`, `textTertiary`, `accentPrimary`, `accentMuted`, `statusPositive`, `statusWarning`, `statusCritical`.
3. **Componente:** estilos nomeados para botão principal, cartão editorial, faixa de telemetria, separador flutuante e *pill* de filtro.

## 2. Contraste e Legibilidade
- Texto principal sobre fundo escuro: contraste elevado (evitar branco puro `#FFFFFF` em blocos grandes; preferir off-white `#F2F4F8` ou `#EAE6DF` para reduzir fadiga).
- Texto secundário/metadados: mínimo WCAG AA (~4.5:1), nunca cinzento ilegível.
- Números dinâmicos (tempo, passos, calorias, dinheiro): sempre **dígitos tabulares monoespaçados** para não tremerem ao atualizar.
- Largura confortável para leitura editorial: 45–68 caracteres por linha e entrelinha generosa (`lineSpacing` 4–6pt).

## 3. Densidade e Prioridades UX
Ordem de prioridade em conflitos de design:
1. **Clareza e acessibilidade** (alvos de toque ≥ 44pt, contraste, hierarquia óbvia).
2. **Estrutura e ritmo** (uma única grelha base, alinhamentos consistentes à esquerda/direita).
3. **Identidade e estética** (textura subtil, cor semântica, tipografia de caráter).
4. **Movimento e háptica** (nunca decorativo: deve confirmar causa-efeito, transição espacial ou estado).

## 4. Micro-interações e Movimento
- Prefere **curvas de mola (spring)** naturais com baixo ressalto (`response: 0.32–0.45, dampingFraction: 0.78–0.88`) a animações lineares rígidas.
- Mantém transições de UI entre `180ms` e `360ms`; animações ambientes podem ser lentas e subtis.
- Respeita sempre **Reduce Motion** (`accessibilityReduceMotion`): substitui movimentos amplos por crossfade suave.
