# Análise e decisões

## Análise do subject

As exigências foram agrupadas em quatro frentes:

- **Regras do jogo:** labirinto do pacote atribuído, 4 fantasmas nos cantos,
  super-pacgums nos cantos, jogador no centro, 10 ou mais níveis com tempo,
  pausa, vitória e derrota.
- **Robustez:** um único argumento, nenhum traceback, configuração com
  comentários e valores inválidos corrigidos com aviso, falha do gerador
  tratada, highscore tolerante a arquivo corrompido.
- **Interface:** menu principal, HUD, pausa, telas de fim com entrada de nome,
  cheat mode, biblioteca gráfica restrita às funções que existem na MLX.
- **Entrega:** Makefile, lint com `flake8` e `mypy`, README com seções fixas,
  pasta de gestão, publicação numa plataforma de jogos.

## Análise do pacote de labirintos

O pacote `mazegenerator` 2.1.0 foi inspecionado antes de qualquer código. O
que se descobriu definiu o adaptador (`pacman/maze.py`):

| Fato | Consequência |
|---|---|
| A API real é `MazeGenerator(size=(w, h), perfect=False, seed=N)`; o README do pacote cita `width=` e `height=`, que não existem | O adaptador usa só a assinatura verificada |
| Cada célula é um bitmask de paredes (N=1, E=2, S=4, W=8); 15 é célula fechada | Conversão para uma grade de tiles `(2w+1) x (2h+1)` |
| `seed = 0` quer dizer aleatório | O jogo nunca sorteia a seed 0 |
| O pacote chama `random.seed()` no gerador global e escreve avisos com `print()` | O estado global do `random` é salvo e restaurado, e a saída vira aviso no log |
| Tamanhos pequenos levantam `IndexError` | A config faz *clamp* para no mínimo 14x10, e o adaptador transforma qualquer falha em `MazeError` com uma mensagem limpa |

## Decisões técnicas

| Tema | Escolha | Alternativa descartada e por quê |
|---|---|---|
| Biblioteca gráfica | pygame, atrás de uma camada `gfx` que só expõe operações com equivalente na MLX | Usar o pygame direto: seria fácil usar sem querer algo sem equivalente (sprites, `draw`, som) |
| Tempo | Passo fixo de 1/120 s, com um frame longo limitado a 0,25 s | Passo variável: o resultado dependeria da taxa de quadros |
| Movimento | Por tile, com posição fracionária e direção enfileirada até a próxima abertura | Movimento livre em pixels: colisão com paredes mais complexa |
| Fantasmas | Uma classe `Ghost` e quatro personalidades por `Protocol`, com busca em largura sobre o labirinto | Herança de uma classe base: só a escolha do alvo varia, o resto é igual |
| Telas | Cada tela é um objeto que recebe teclas e tempo e devolve a próxima tela | Uma máquina de estados central: concentraria todos os menus num só lugar |
| Configuração | JSON com `#`, `//` e `/* */`; valor inválido vira padrão ou é limitado, com aviso | Rejeitar a config inteira: o subject pede continuar com valores seguros |
| Highscore | JSON ao lado da config, gravado num arquivo temporário e trocado de uma vez | Gravar direto no arquivo: uma queda no meio deixaria o arquivo corrompido |
| Fim do tempo do nível | Perde uma vida e o relógio reinicia | Reiniciar o nível inteiro ou encerrar o jogo: punições mais duras e menos parecidas com um toque de fantasma |
| Cheats | Tecla C liga o modo; teclas 1 a 5 acionam os efeitos | Ativar pela config: misturaria o teste com o arquivo que a avaliação edita |
| Empacotamento | PyInstaller `--onefile` com console, spec na raiz | Sem console: no Windows as mensagens de erro sumiriam |
| Estrutura | Pacote `pacman/` plano, 14 módulos em camadas | Subpastas: sem ganho para esse tamanho, e mais difícil achar onde mexer na avaliação |
| Ferramentas | `uv` para ambiente e dependências; Python fixado em 3.13 | Python do sistema: no Linux era o 3.14, sem pacote pronto do pygame |
