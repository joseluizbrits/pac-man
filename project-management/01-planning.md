# Planejamento

## Ponto de partida

O planejamento começou pela leitura do subject (`en.subject.pdf`, v1.5) e pela
inspeção do pacote de labirintos atribuído (`mazegenerator` 2.1.0). Dessa
análise saiu um roadmap com as exigências resumidas, os fatos sobre o pacote
(ver [03-decisions.md](03-decisions.md)) e a divisão do trabalho em entregas
pequenas.

## Método

O projeto seguiu um fluxo guiado por especificação, com a ferramenta
OpenSpec. Cada entrega (uma *change*) passou por três etapas:

1. **Proposta**: quatro documentos escritos e revisados antes de qualquer
   código.
   - `proposal.md`: por que a change existe e o que muda.
   - `specs/`: requisitos com cenários QUANDO/ENTÃO, que viram testes.
   - `design.md`: como implementar, com as alternativas descartadas.
   - `tasks.md`: tarefas pequenas, cada uma com a forma de verificar.
2. **Implementação**: as tarefas são feitas em ordem e marcadas uma a uma,
   com testes, lint (`flake8`, `mypy` e `mypy --strict`) e a documentação da
   própria change.
3. **Arquivamento**: os requisitos são incorporados às especificações
   principais, que descrevem o comportamento atual do jogo, e a change vai
   para o arquivo.

Cada change termina com commits no padrão *Conventional Commits*, separados
por assunto (código, testes, documentação).

## Divisão em entregas

| # | Change | Entrega |
|---|---|---|
| 1 | `project-scaffold` | `pyproject.toml`, Makefile, `pac-man.py` com validação do argumento e captura de erros, `.flake8`, esqueleto do pacote |
| 2 | `config-loading` | Leitura do JSON com comentários, valores padrão, *clamp* e avisos, chaves desconhecidas ignoradas |
| 3 | `maze-adapter` | Conversão do labirinto do pacote em grade de tiles, spawn, cantos, conectividade, falha tratada |
| 4 | `player-and-pellets` | Núcleo sem interface: movimento por tile, pacgums, super-pacgums, pontos e vidas |
| 5 | `rendering-and-hud` | Camada gráfica equivalente à MLX, desenho do nível, HUD, loop de jogo |
| 6 | `ghost-ai` | Quatro fantasmas com personalidades, fuga, respawn, toque que tira vida |
| 7 | `level-progression` | 10 ou mais níveis, seed fixa no primeiro, tempo por nível, vitória e game over |
| 8 | `highscore-system` | Top 10, validação de nome e score, leitura tolerante, escrita atômica |
| 9 | `menus-and-app-flow` | Menu principal, instruções, pausa, telas de fim, entrada de nome |
| 10 | `cheat-mode` | Invencibilidade, congelar fantasmas, velocidade, vida extra, pular nível |
| 11 | `packaging-itch` | PyInstaller, `make package`, instruções no pacote, publicação no itch.io |

A documentação não ficou para o fim: cada change atualizou a sua parte do
README.

## Dependências e ordem

```
1 scaffold
 |
 +--> 2 config ------------------------------+
 |                                           |
 +--> 3 maze-adapter --> 4 player-pellets    |
                              |              |
                              +--> 5 rendering (jogável: andar e comer)
                                       |
                                       +--> 6 ghosts
                                       |       |
                                       |       +--> 7 progression <--- 2 config
                                       |                 |
                         8 highscore (independente) -----+--> 9 menus-flow
                                                               |
                                              10 cheats <------+
                                                               |
                                                          11 packaging
```

Ordem planejada: 1 a 11, nessa sequência. A ordem foi escolhida para que o
jogo ficasse jogável cedo (andar e comer já na change 5) e para que cada
design aproveitasse as decisões da anterior. As changes 8 (highscore) e 10
(cheats) eram as únicas que podiam mudar de lugar.

## Critério de orientação a objetos

O subject pede programação orientada a objetos. O plano definiu as classes
esperadas por change, conferidas no fim:

| Change | Classes previstas | Classes entregues |
|---|---|---|
| 3 | `Grid` | `Grid` |
| 4 | `Player`, `Pellet`, `Level` | `Player`, `Direction`, `Pellet`, `Pellets`, `Level` |
| 5 | `Renderer`, `Hud` | `Renderer`, `Hud`, `Layout`, `Window`, `Image` |
| 6 | `Ghost` e as personalidades | `Ghost`, `Personality` (Protocol), `Hunter`, `Ambusher`, `Wanderer`, `Shy` |
| 7 | `Game` | `Game`, `Phase` |
| 8 | `HighscoreTable` | `HighscoreTable`, `Entry` |
| 9 | `App` com estados | `App`, `Session`, `Menu` e uma classe por tela |
| 10 | (não previsto) | `Cheats` |
