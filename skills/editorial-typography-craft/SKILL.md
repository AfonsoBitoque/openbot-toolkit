---
name: editorial-typography-craft
description: Curadoria de fontes e pares tipográficos com personalidade real (sem Inter, Roboto, Space Grotesk ou pares banais de IA), incluindo verificação de licença aberta (OFL/Apache/Fontshare), escala editorial, ligaduras/dígitos tabulares e bundling nativo em iOS via UIAppFonts.
---

# Editorial Typography Craft

Use esta skill sempre que for preciso escolher fontes, pares tipográficos ou redesenhar a hierarquia de leitura de uma app com identidade própria.

## 1. Lista de proibição (anti-slop tipográfico)
Salvo pedido explícito do utilizador, **não** propor como voz principal:
- `Inter`, `Roboto`, `Open Sans`, `Lato`, `Montserrat`, `Space Grotesk`, `Poppins` ou `Arial`.
- Não se limitar apenas ao par por defeito do sistema (`SF Pro` + `New York`) quando o objetivo é uma app com identidade inconfundível.

## 2. Como construir um par tipográfico com alma
Combinar papéis distintos com contraste claro:
1. **Display / Voz da marca:** serifa editorial de carácter, grotesca de personalidade ou *soft-serif* expressiva (ex.: `Instrument Serif`, `Fraunces`, `Bodoni Moda`, `Cormorant Garamond`, `Syne`, `Bricolage Grotesque`, `Newsreader`, `Playfair Display` só se justificado, `Cabinet Grotesk`, `Clash Display`, `Satoshi`, `Zodiak`, `Editorial New` [licença comercial — sempre verificar]).
2. **Texto / Interface (leitura longa e controlos):** limpa, quente ou técnica, com ótimo *x-height* e suporte completo a acentos do **português** (`ã`, `õ`, `ç`, `á`, `é`, `í`, `ó`, `ú`, `à`, `â`, `ê`, `ô`). Exemplos OFL/abertos: `Plus Jakarta Sans`, `DM Sans`, `Epilogue`, `Work Sans`, `Source Sans 3`, `IBM Plex Sans`, `Manrope`, `Geist`, `Instrument Sans`, `Switzer`, `General Sans`.
3. **Dados / Números / Horários (precisão):** fonte com *tabular figures* reais ou monoespaçada editorial (ex.: `JetBrains Mono`, `IBM Plex Mono`, `Geist Mono`, `Commit Mono`, `Space Mono`, `Martian Mono`, `Azeret Mono`).

## 3. Verificação técnica obrigatória (especialmente iOS / SwiftUI)
- **Licença:** confirmar sempre se é gratuita para empacotar na app (`SIL OFL 1.1`, `Apache 2.0`, ou licença Fontshare gratuita). Nunca sugerir fontes comerciais pagas sem avisar o custo/alternativa OFL.
- **Acentos PT-PT:** confirmar suporte completo a diacríticos portugueses e aspas tipográficas (`«»`).
- **Tamanhos óticos e pesos:** escolher pelo menos `Regular`, `Medium`, `SemiBold/Bold` e `Italic` quando fizer sentido editorial.
- **Bundling iOS:** documentar os ficheiros `.ttf`/`.otf` exatos, o nome PostScript (para `Font.custom("NomePostScript", size:)`), o registo em `Info.plist` (`UIAppFonts`) e o fallback de *Dynamic Type* (`relativeTo:`).

## 4. Espécime obrigatório no estudo
Para cada par proposto (recomendar 3 opções distintas e escolher 1 favorita):
- Amostra real em PT-PT: título grande de ecrã, subtítulo, parágrafo curto, lista com números/horas (`08:30 · 2 450 kcal · 1,75 L`), botão e etiqueta.
- Explicar **porque** este par foge do visual típico de app feita por IA.
- Mostrar escala tipográfica (tamanho, peso, *tracking*, *line-height* e uso exato).
