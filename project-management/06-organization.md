# Organização

## Equipe

Projeto feito em dupla, por **jbrits-m** e **gmarinho**. Não houve divisão
de tarefas: os dois trabalharam juntos em todas as frentes (planejamento,
código, testes, documentação, empacotamento e publicação), e cada parte do
projeto foi feita pelos dois.

As decisões foram tomadas em conjunto, na etapa de proposta de cada change:
a proposta, a especificação e o design só seguiam para a implementação
depois de aprovados.

## Tomada de decisão

Toda decisão de comportamento ou de arquitetura ficou registrada antes de
virar código:

1. **Proposta revisada antes da implementação.** Nenhuma change começou sem
   a proposta, a especificação, o design e as tarefas escritos e aprovados.
2. **Alternativas por escrito.** Cada decisão do design diz o que foi
   escolhido e o que foi descartado, e por quê (resumo em
   [03-decisions.md](03-decisions.md)).
3. **Mudanças de rumo registradas.** Quando a implementação mostrou que o
   plano estava errado, os documentos da change foram atualizados antes de
   continuar. Exemplos: a retirada do `make publish` e a build do Linux (ver
   [02-tracking.md](02-tracking.md)).
4. **Ambiguidades do subject decididas uma vez** e documentadas no README,
   como o significado de `pacgum` e o que acontece quando o tempo acaba.

## Tratamento de problemas

- **Erro de teste ou de lint:** a tarefa só é marcada como concluída com
  `make lint`, `make lint-strict` e `make test` limpos.
- **Problema que muda o plano:** a implementação para, o problema é
  registrado e a decisão entra nos documentos da change.
- **Problema fora do código** (conta no itch.io, build em outro sistema):
  vira uma tarefa explícita da change, verificada à mão.

## Regras de código

O projeto segue um guia de estilo próprio, além do que o subject pede:

- Orientação a objetos sem fábricas nem abstrações antecipadas; `Protocol` só
  onde o comportamento varia de fato (as personalidades dos fantasmas).
- Tipos em tudo, `mypy --strict` limpo, `flake8` sem exceções.
- Docstrings PEP 257 no estilo Google, com parâmetros, retorno e exceções.
- Comentários só para explicar o porquê, nunca o quê.
- `try/except` só nas bordas reais (arquivos, pacote externo, linha de
  comando).

## Ferramentas

| Ferramenta | Uso |
|---|---|
| OpenSpec | Propostas, especificações, design, tarefas e arquivo das changes |
| git e GitHub | Versionamento, commits no padrão *Conventional Commits* |
| uv | Ambiente virtual, dependências e versão do Python |
| pytest, flake8, mypy | Testes e qualidade, pelos alvos do Makefile |
| PyInstaller | Executável do Windows e do Linux |
| WSL (Ubuntu) | Build e teste da versão Linux numa máquina Windows |
| itch.io | Publicação dos builds |
| Claude Code (IA) | Apoio na escrita das propostas, do código, dos testes e da documentação, sempre revisados; os detalhes estão na seção "Resources" do README |
