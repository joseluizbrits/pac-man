# Bloqueios e conflitos

Pontos que travaram o andamento, em ordem cronológica. Não houve conflitos
dentro da dupla: as decisões eram fechadas na etapa de proposta de cada
entrega. Os conflitos que apareceram foram entre exigências.

## Documentação do pacote de labirintos diferente do código

O README do `mazegenerator` cita os parâmetros `width=` e `height=`, que não
existem. A assinatura real (`size=(w, h)`) foi descoberta lendo o código do
pacote antes de começar. Também apareceram efeitos colaterais não
documentados (o pacote mexe no `random` global e escreve na saída). Tudo foi
isolado no adaptador, que o subject pede que se adapte ao pacote e não o
contrário.

## Exigências que puxam para lados opostos

- **"Exatamente um argumento" e o executável aberto com dois cliques.** Um
  executável aberto pelo itch.io não recebe argumento. A solução foi um
  ponto de entrada só do executável (`pacman/launcher.py`): sem argumento,
  ele usa o `config.json` da sua pasta. O `pac-man.py` continua exigindo
  exatamente um argumento.
- **Biblioteca gráfica "equivalente à MLX" e texto centralizado.** A MLX não
  mede texto, então a camada gráfica também não mede. Os menus são escritos a
  partir de uma coluna fixa, e as mensagens sobre o labirinto usam larguras
  medidas uma vez.
- **Docstrings de uma linha (regra inicial do projeto) e "documentar
  parâmetros e retornos" (subject).** A regra do projeto foi trocada pelo
  estilo Google, e todas as docstrings foram reescritas no fechamento.

## Testes presos depois dos menus (entrega 9)

Com o menu principal, o programa passou a esperar uma escolha antes de gerar
o labirinto. A suíte de testes travou num teste que esperava o erro do
gerador logo na abertura. O teste foi ajustado para escolher Start Game.

## Publicação no itch.io (entrega 11)

1. **O `butler` não rodava pelo Makefile**, porque não estava no PATH. Como
   o subject não pede um alvo de publicação, o alvo foi retirado e os zips
   passaram a ser enviados pela página do itch.io.
2. **A página em rascunho dá erro 404** para quem não está logado. O link a
   divulgar é o *secret URL*, que está no README.

## Build do Linux (entrega 11)

1. **`make install` falhou no Ubuntu do WSL:** o Python do sistema era o
   3.14, para o qual o pygame 2.6 não tem pacote pronto, e a compilação
   exigia bibliotecas de desenvolvimento do SDL. Resolvido fixando o Python
   3.13 no projeto.
2. **O executável exige glibc 2.43**, porque o PyInstaller leva junto as
   bibliotecas do sistema em que a build é feita. Gerar num Ubuntu mais antigo
   resolveria. Optou-se por manter a build do Ubuntu 26.04 e documentar o
   limite; numa máquina mais antiga, `make package` gera uma build
   compatível.
