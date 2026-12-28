---
name: frontend-design-anti-slop
description: Direção de arte e UI de nível estúdio (baseada na skill oficial frontend-design da Anthropic) para eliminar layouts genéricos de IA e criar interfaces memoráveis com identidade própria.
---

# Frontend Design (Anti-"AI Slop")

Usa esta skill **antes** de desenhar ou programar qualquer ecrã, componente ou sistema visual.

## 1. Diagnóstico e Direção Estética (antes do código)
Define explicitamente, em 4 linhas, antes de tocar no código:
- **Propósito e público:** quem usa este ecrã e em que momento do dia (ex.: manhã ao acordar, consulta rápida em 5 segundos, leitura calma à noite).
- **Tom estético assumido:** escolhe **uma** direção clara e corajosa (ex.: *editorial de luxo*, *instrumento aeronáutico*, *obsidiana escultural*, *suíço minimalista*, *orgânico bio-luminoso*). Nunca "moderno e limpo genérico".
- **Elemento assinatura:** qual é a peça memorável que faz alguém reconhecer a app num segundo (uma composição tipográfica, uma visualização viva, uma grelha assimétrica, um controlo tátil)?
- **O que evitar:** banir os clichés de IA (gradientes roxo-azul aleatórios, cartões todos iguais em grelha 2×2, excesso de badges/pills coloridos, caixas dentro de caixas, emojis a substituir iconografia).

## 2. Sistema de Tokens antes dos Ecrãs
Define primeiro:
- **Cores:** 1 fundo dominante profundo + 1 superfície elevada + 1 linha/borda subtil + **no máximo 1 acento principal** por ecrã (acentos secundários apenas com significado semântico claro).
- **Tipografia:** par com contraste real (ex.: *display serif* ou *grotesk* expressiva para títulos + sans neutra para corpo + monoespaçada tabular para números/métricas). Usa escala clara (título ≥ 2× corpo; evitar tudo em 15–17pt parecido).
- **Ritmo espacial:** alterna zonas de alta densidade com **espaço negativo generoso** (respiração real). Nem todo o bloco precisa de cartão/borda — usa tipografia, alinhamento e divisores subtis.

## 3. Composição e Ritmo Visual
- Evita empilhar 5 cartões retangulares idênticos com o mesmo raio e padding.
- Cria hierarquia imediata: **1 herói dominante** por ecrã, 2–3 blocos de suporte diferenciados e ações secundárias discretas.
- Quebra a monotonia com variação de largura, sobreposição controlada, faixas tipográficas e divisores finos (`0.5pt–1pt`).

## 4. Autocrítica Obrigatória (antes de entregar)
Antes de dar o design por terminado, responde com honestidade:
1. Se remover o logótipo, este ecrã parece uma app única de prémio ou um template qualquer?
2. Há demasiadas bordas, sombras ou cores a competir pela atenção? (Se sim, corta 30%.)
3. O olhar encontra a informação mais importante em **menos de 2 segundos**?
4. Todos os estados têm o mesmo cuidado (vazio, carregamento, selecionado, erro, concluído)?
