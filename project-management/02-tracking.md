# Acompanhamento

## Linha do tempo real

Datas e horas dos commits de cada change (do histórico do git).

| # | Change | Concluída em | Tarefas | Commits | Especificação criada ou alterada |
|---|---|---|---|---|---|
| 1 | `project-scaffold` | 03/12, 22:21 | 13/13 | 5 | `game-launch` |
| 2 | `config-loading` | 03/12, 22:54 | 9/9 | 3 | `game-config` |
| 3 | `maze-adapter` | 03/12, 23:14 | 10/10 | 4 | `maze-generation` |
| 4 | `player-and-pellets` | 03/12, 23:36 | 9/9 | 4 | `player-gameplay` |
| 5 | `rendering-and-hud` | 04/12, 00:06 | 12/12 | 5 (+1 correção às 00:32) | `game-display` |
| 6 | `ghost-ai` | 04/12, 01:04 | 13/13 | 6 | `ghosts` |
| 7 | `level-progression` | 04/12, 01:29 | 8/8 | 4 | `game-progression` |
| 8 | `highscore-system` | 04/12, 01:43 | 7/7 | 2 | `highscores` |
| 9 | `menus-and-app-flow` | 04/12, 02:11 | 9/9 | 3 | `game-menus` |
| 10 | `cheat-mode` | 04/12, 02:23 | 10/10 | 3 | `cheat-mode` |
| 11 | `packaging-itch` | 04/12, 17:45 | 12/12 | 3 | `packaging` |

Depois das 11 changes veio a passada de fechamento (04/12, a partir das
18:00): docstrings no estilo Google, seção de arquitetura do README e esta
pasta.

```
03/12   19h  20h  21h  22h  23h | 04/12  00h  01h  02h  ...  17h  18h
        |                       |
 1      ===========             |
 2                 ==           |
 3                   ==         |
 4                     ==       |
 5                        ======|===
 6                              |    ====
 7                              |       ==
 8                              |         =
 9                              |          ==
10                              |            =
11                              |                       ======
fecho                           |                              ===
```

A change 11 se estendeu ao longo do dia 04 porque dependia de passos fora do
código: criar a página no itch.io, testar o executável à mão no Windows e
gerar a build do Linux.

## Plano e realidade

O plano não tinha estimativa de horas por change; ele fixava escopo, ordem e
dependências. A comparação é feita nesses três pontos.

**Ordem:** seguida exatamente, de 1 a 11.

**Escopo:** cinco desvios, todos registrados no design da change em que
aconteceram:

| Change | Planejado | Entregue | Motivo |
|---|---|---|---|
| 9 | `App` com estados (`MenuState`, `PlayState`...) | Telas como objetos que devolvem a próxima tela | Cada tela fica com as suas teclas e o seu desenho; o loop do `App` não conhece os menus |
| 10 | Seis cheats, incluindo tempo extra, ativáveis por tecla ou config | Cinco cheats (os sugeridos pelo subject), só por tecla e só durante a partida | O tempo extra é coberto pela invencibilidade, que reinicia o relógio sem tirar vida; ativar pela config mudaria o arquivo que a avaliação edita |
| 11 | Envio com `butler push` e alvo `make publish` | Envio dos zips pela página do itch.io | O `butler` exigia instalação, PATH e login só para dois envios, e o subject não pede um alvo de publicação |
| 11 | Build do Linux em sistema antigo | Build feita no Ubuntu 26.04 (WSL) | Decisão consciente, com o limite documentado no README e no pacote (ver [04-risks.md](04-risks.md)) |
| Fecho | Docstrings de uma linha (regra inicial do projeto) | Docstrings no estilo Google com `Args`, `Returns` e `Raises` | A revisão final contra o subject mostrou que ele pede parâmetros e retornos documentados |

**Pendências do plano inicial e como terminaram:**

| Pendência | Resolução |
|---|---|
| O que `pacgum` significa | Número máximo de pacgums por nível; os tiles são sorteados com a seed do nível quando há mais corredores que o limite |
| O que acontece quando o tempo acaba | O jogador perde uma vida, volta ao início com os fantasmas, e o relógio reinicia |
| Estrutura de módulos | Um pacote plano com 14 módulos em camadas (ver a seção de arquitetura do README) |
| Quando a função `app.run` vira classe | Na change 9, quando passou a haver tela atual para guardar |
| Organização de equipe | Dupla, jbrits-m e gmarinho (ver [06-organization.md](06-organization.md)) |

**Mitigação que não foi feita:** o plano previa um build mínimo com
PyInstaller logo depois da change 5, para descobrir cedo problemas de
empacotamento. Isso não foi feito. Os problemas apareceram na change 11
(versão do Python no Linux, glibc) e foram resolvidos lá, mas mais tarde do
que o plano queria.
