# Análise de riscos

Riscos levantados no planejamento, com a mitigação prevista e o que
aconteceu. Os três últimos apareceram durante o projeto.

| Risco | Prob. | Impacto | Mitigação | Situação |
|---|---|---|---|---|
| O pacote de labirintos é reinstalado na avaliação e se comporta diferente | Média | Alto | Todo uso do pacote fica em `pacman/maze.py`, só pela API pública; a saída é validada e qualquer falha vira `MazeError` | Controlado: o resto do jogo não conhece o pacote |
| Uso do pygame além do que a MLX tem | Média | Alto | Camada `gfx` com operações fixas, cada uma com o equivalente MLX na docstring; tabela no README | Controlado: só `gfx.py` importa pygame |
| A configuração é alterada na avaliação | Alta | Médio | Valores inválidos viram padrão ou são limitados, com aviso; testes de configuração ruim | Controlado: 38 testes de configuração |
| Pedido de modificação do código na avaliação | Alta | Alto | Módulos pequenos com uma responsabilidade, docstrings completas, arquitetura descrita no README | Depende da revisão do código antes da defesa |
| O gerador global de números aleatórios é alterado pelo pacote | Certa | Médio | O jogo usa os seus próprios `random.Random`, e o adaptador restaura o estado global | Controlado e testado |
| O avaliador não reconhece a orientação a objetos | Baixa | Médio | Entidades do jogo como classes, conferidas contra a lista do plano | Controlado (ver [01-planning.md](01-planning.md)) |
| O empacotamento dá problema por ser feito só no fim | Média | Alto | Build mínimo com PyInstaller logo depois da entrega 5 | A mitigação não foi aplicada, e os problemas apareceram na entrega 11; foram resolvidos lá |
| O pygame não tem pacote pronto para o Python do sistema | Aconteceu | Médio | Python fixado em 3.13 em `.python-version`; o `uv` baixa essa versão | Resolvido |
| A build do Linux não abre em sistemas mais antigos | Média | Alto | Gerar a build num Linux antigo (Ubuntu 22.04) | Risco aceito: a build foi feita no Ubuntu 26.04 (glibc 2.43). O limite está documentado no README e no `README.txt` do pacote, e na própria máquina o `make package` gera uma build compatível |
| Arquivos de teste locais vão junto no pacote | Aconteceu | Baixo | O spec esvazia `dist/pac-man/` antes de cada build | Resolvido |
