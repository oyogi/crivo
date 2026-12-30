# Verificação

Os [resultados publicados](../reports/resultado.md) correspondem à
[versão 0.3.0](https://github.com/oyogi/crivo/releases/tag/v0.3.0), treinada
em Linux com Python 3.14.8. O [registro do treino](../reports/metrics.json)
inclui versões, parâmetros, contagens e hashes das partições. A
[comparação por produto](decisoes.md#comparação-com-a-versão-anterior) e a
[avaliação externa](decisoes.md#avaliação-externa) usam os modelos publicados.

A [CI](../.github/workflows/checks.yml) confere estilo, testes, construção
e instalação do pacote em Python 3.12 e 3.14. Os testes usam dados sintéticos
e os relatórios do repositório. A verificação com os dados originais é
separada. [Comandos locais](../CONTRIBUTING.md) · [Histórico da CI](https://github.com/oyogi/crivo/actions).

## Conferir os resultados do site

Um comando na raiz do repositório reproduz a tabela do README com o modelo publicado.

```bash
uv run --locked python scripts/check_release.py --download --olist
```

O [script](../scripts/check_release.py) baixa o modelo publicado e as bases
originais se estiverem ausentes. Confere os arquivos, a limpeza e as partições
antes de recalcular as métricas de teste com o limiar publicado. Se as métricas
divergirem dos relatórios, o comando identifica o campo e termina com erro.
O treino local e os arquivos de `reports/` ficam intactos.

Sem `--olist`, a verificação cobre apenas a B2W. Se os arquivos já estiverem
disponíveis, retire `--download` para executar sem rede.

## Treino local com desempate lexical

A versão publicada 0.3.0 usa o vocabulário original. O treino atual conta
frequências brutas apenas no treino, aplica o mínimo de documentos e resolve
empates no corte por ordem lexicográfica dos termos normalizados. A regra
vale para palavras e caracteres. A ponderação sublinear e a
normalização L2 vêm depois do corte.

Para comparar as execuções em uma CPU compatível com X86_V4, use o mesmo
ambiente após `uv run crivo download`.

```bash
OPENBLAS_NUM_THREADS=1 uv run crivo train --artifacts artifacts/padrao
NPY_DISABLE_CPU_FEATURES=X86_V4 OPENBLAS_NUM_THREADS=1 uv run crivo train --artifacts artifacts/v3
```

Em Linux, Python 3.14.10, scikit-learn 1.9.1, NumPy 2.5.4 e SciPy 1.18.1,
os dois treinos produziram o mesmo SHA-256 do vocabulário ordenado
(`f6f6840c653529f1ac202f47a7e7266cace0a97eb1d5c5c5ec8dee041c2995f7`),
do modelo e as mesmas métricas. A duração variou. Essa comparação cobre
as duas configurações testadas.

| Teste B2W | Release 0.3.0 | Treino atual |
|---|---:|---:|
| Macro-F1 classificando tudo | 0,9432 | 0,9431 |
| Limiar escolhido na validação | 0,81 | 0,81 |
| Aceitos | 15.264 | 15.262 |
| Erros entre os aceitos | 261 | 261 |

Na avaliação externa da Olist, o treino atual aceitou 25.521 dos 30.211
textos e errou 990 entre os aceitos. O limiar ficou fixo. Os relatórios
históricos da release continuam em `reports/`.

## Curva de validação

Com o corpus B2W baixado, `uv run --locked python scripts/validation_curve.py`
recalcula a [curva da validação](../reports/validation_curve.csv). O script
confere o corpus, o modelo da release e a política publicada. O arquivo
mostra as contagens e taxas para cada limiar de 0,50 a 0,99. As taxas estão
em frações de 0 a 1. Só a validação entra na escolha do limiar.
A [curva do teste](../reports/risk_coverage.csv) é um diagnóstico posterior.

## Interface

O [teste da interface](../scripts/check_ui.py) usa um modelo sintético sem
baixar dados. No Chromium, confere a troca de produtos, rascunhos, foco,
teclado, retirada da nota, recuperação de texto, emojis, cancelamento,
realce de termos e o conteúdo da requisição HTTP. Também verifica o limite
em bytes, o aviso de divergência, o arredondamento na fronteira, a ausência
de vocabulário e o texto ampliado a 200% em telas de 320 e 1.366 pixels.
Os testes do servidor local e do HTML portátil cobrem a comparação entre
duas versões de um comentário, o início de uma nova avaliação e a restauração
da tela ao navegar pelo histórico. No teste do tênis, conferem se a troca da
nota preserva o texto, a decisão, o score e o rascunho anterior ao teste.

O axe-core confere regras automatizáveis de acessibilidade. A avaliação
com pessoas que usam leitores de tela continua sendo uma etapa separada.

O exportador `scripts/export_demo.py` incorpora o vocabulário, os valores de
IDF e os coeficientes da versão 0.3.0. O arquivo gerado contém o modelo e
fica em `artifacts/`, fora do Git. Ao distribuir o HTML, mantenha os créditos
e a [licença dos dados](dados.md).

Com a rede desativada no Chromium, o HTML e a implementação Python deram a
mesma decisão para os 16.417 textos da validação, os 16.988 do teste B2W e
os 30.211 da Olist. Também coincidiram os motivos, os termos normalizados em
ordem, as direções e os pesos. O teste compara scores e pesos com quatro
casas decimais. Termos com contribuições de mesma magnitude seguem a ordem
do vocabulário. A implementação de referência continua sendo a de Python.
Versões diferentes de Unicode no navegador podem afetar a tokenização.

Para repetir a comparação, use Chrome ou Chromium e execute na raiz do projeto

```bash
uv run --locked crivo download
uv run --locked python scripts/export_demo.py
uv run --locked --with playwright==1.66.1 python scripts/check_export.py
```

O [script de comparação](../scripts/check_export.py) confere os arquivos
por SHA-256 e identifica a posição de uma eventual divergência sem imprimir
o comentário. Para incluir a Olist, obtenha o [CSV documentado](dados.md)
em `data/olist_order_reviews_dataset.csv` e acrescente `--olist` ao último comando.

## GitHub Pages

O [site](https://oyogi.github.io/crivo/) usa o mesmo HTML portátil. O navegador
baixa a página com os pesos do modelo, as fontes e as ilustrações. O cálculo
acontece na aba. Os comentários e as estrelas não são enviados ao GitHub.
A navegação oferece [Avaliar compra](https://oyogi.github.io/crivo/) e
[Exemplos](https://oyogi.github.io/crivo/#/exemplos). Os dois endereços
funcionam ao recarregar. Favoritos antigos da tela de resultados abrem o
formulário. As [métricas do modelo](../README.md#resultados) ficam no repositório.

O [fluxo Publicar Crivo](https://github.com/oyogi/crivo/blob/gh-pages/.github/workflows/pages.yml)
na branch `gh-pages` usa uma revisão específica do código. Para atualizar o
site, altere o `ref` do passo `actions/checkout` para o SHA completo de um
commit já testado e envie a alteração nessa branch. Um push na `main` não
troca a versão do site.

O fluxo executa `scripts/export_demo.py`, confere o modelo por SHA-256 e
publica somente `index.html`. O corpus, os arquivos de treino e o HTML
gerado ficam fora do Git. Confirme a conclusão de **Publicar Crivo** na
[aba Actions](https://github.com/oyogi/crivo/actions) e teste a página com
o exemplo do fone. O recibo deve recomendar revisão, com score 0,5078.
Em **Como funciona**, teste o tênis com cinco estrelas e depois com uma.
Confira se a comparação mostra duas classificações positivas com score 0,9999.
