# Plano de testes de aceitação

## Estratégia

1. **Critérios de aceitação escritos antes do código.** Cada requisito das
   especificações tem cenários QUANDO/ENTÃO. São 98 requisitos e 210 cenários
   ao todo.
2. **Um teste automático por cenário**, sempre que o cenário pode ser
   verificado sem uma pessoa jogando. Os testes de tela usam o driver `dummy`
   do SDL, sem abrir janela.
3. **Verificação manual** do que depende de olhar a tela ou de outro sistema.
4. **Portão de qualidade em toda tarefa:** `make lint`, `make lint-strict` e
   `make test` limpos antes de marcar a tarefa como concluída.

## Testes automáticos

322 testes, rodados com `make test`. Também passam no Python 3.10, a versão
mínima do subject.

| Funcionalidade (especificação) | Arquivos de teste | Testes |
|---|---|---|
| Lançamento e erros (`game-launch`) | `test_cli.py`, `test_app.py` | 19 |
| Configuração (`game-config`) | `test_config.py` | 38 |
| Labirinto (`maze-generation`) | `test_maze.py` | 33 |
| Jogador e pellets (`player-gameplay`) | `test_player.py`, `test_level.py` | 48 |
| Fantasmas (`ghosts`) | `test_ghost.py` | 19 |
| Progressão (`game-progression`) | `test_game.py` | 20 |
| Desenho e HUD (`game-display`) | `test_gfx.py`, `test_render.py` | 29 |
| Highscore (`highscores`) | `test_highscore.py` | 35 |
| Menus e fluxo (`game-menus`) | `test_screens.py` | 70 |
| Cheat mode (`cheat-mode`) | `test_cheats.py` | 4 |
| Empacotamento (`packaging`) | `test_launcher.py` | 7 |

Os testes de nível, partida e telas também cobrem as regras de fantasmas,
progressão e cheats, porque é ali que essas regras se juntam.

## Testes manuais

| Teste | Como | Resultado |
|---|---|---|
| Aparência de cada tela | Imagens capturadas com o driver `dummy` e conferidas | Aprovado |
| Partida completa pelo programa real | `app.run` com relógio simulado e teclas enviadas: menu, partida, pausa, game over, nome salvo | Aprovado |
| Vitória com cheats | Cheat mode ligado, os 10 níveis pulados com a tecla 5, vitória, nome salvo | Aprovado |
| Configuração alterada | Valores fora dos limites, chaves ausentes, chaves desconhecidas, JSON inválido | Avisos claros ou uma linha de erro, nunca traceback |
| Executável no Windows | Dois cliques, partida até salvar um nome, reabrir e conferir o top 10 | Aprovado |
| Executável sem config ou com argumentos a mais | Chamado por um terminal | Mensagem de erro e código de saída 1 |
| Download pelo itch.io | Baixar os zips pelo link secreto e jogar no Windows e no Linux (WSL) | Aprovado |

## Bugs encontrados e corrigidos

| Onde | Problema | Correção |
|---|---|---|
| Testes, change 5 | Os testes de erro de sintaxe na config usavam uma vírgula sobrando, que versões diferentes do Python apontam em linhas diferentes | Os testes passaram a usar um valor inválido, apontado na mesma linha em todas as versões |
| Testes, change 9 | Com o menu principal, o labirinto só é gerado em Start Game; um teste esperava o erro do gerador logo na abertura e ficava preso no menu | O teste passou a escolher Start Game antes de esperar o erro |
| Tipos, change 9 | O `mypy --strict` apontou o tipo de uma fixture com `yield` e uma comparação impossível depois de um *narrowing* | Tipos e asserções corrigidos |
| Pacote, change 11 | Um `highscores.json` de um teste manual ficava em `dist/pac-man/` e seria publicado | O spec esvazia a pasta antes de cada build |
| Build do Linux, change 11 | O `make install` falhava no Ubuntu: o Python do sistema (3.14) não tinha pacote pronto do pygame | Python fixado em 3.13 em `.python-version` |
| Build do Linux, change 11 | O executável exige glibc 2.43 | Limite aceito e documentado (ver [04-risks.md](04-risks.md)) |

## Limitação conhecida

O executável mostra a mesma mensagem de uso de `pac-man.py`
(`python3 pac-man.py <config.json>`), porque reaproveita a mesma linha de
comando.
