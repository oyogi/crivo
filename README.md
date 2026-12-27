# Crivo

**[Testar o modelo →](https://oyogi.github.io/crivo/)** · [Ver exemplos](https://oyogi.github.io/crivo/#/exemplos)

O Crivo classifica avaliações de compra em português como positivas ou negativas
e recomenda revisão humana quando há dúvida.

No teste da B2W, **10,15% das avaliações** foram para revisão. Nesse grupo
estavam **536 dos 797 erros** que o modelo cometeria se classificasse tudo.

Envie a avaliação do fone e selecione uma expressão no recibo para ver o trecho
que influenciou a decisão. A análise roda no navegador e o texto fica na aba.

[![Testar o Crivo. O recibo do fone mostra o score de 0,5078, recomenda revisão e destaca a expressão “mas dá”.](docs/images/crivo-recibo.jpg)](https://oyogi.github.io/crivo/)

## Resultados

| Modelo do site | [B2W](reports/metrics.json) | [Olist](reports/external_olist.json) |
|---|---:|---:|
| Total | 16.988 | 30.211 |
| Para revisão | 1.724 | 4.683 |
| Sem revisão | 15.264 (89,85%) | 25.528 (84,50%) |
| Erros nas decisões sem revisão | 261 (1,71%) | 991 (3,88%) |
| Macro-F1 ao classificar tudo | 0,9432 | 0,9097 |

O [limiar de 0,81](docs/decisoes.md#revisão) foi escolhido na validação da B2W.
Na avaliação externa com dados da Olist, o erro ultrapassou a meta de 2%,
mesmo com uma parcela menor de decisões automáticas. Antes de usar o Crivo em
outra loja, seria preciso validar o limiar com dados dela.

O erro mede a divergência entre a classificação e a nota do comprador.
O estudo não mediu o acerto dos revisores.

## Como o modelo funciona

Só o texto entra no classificador. No treino, as notas definem os rótulos.
Uma ou duas estrelas indicam avaliação negativa e quatro ou cinco, positiva.
Avaliações de três estrelas ficam de fora.

A [divisão por produto](src/crivo/data.py) mantém os itens do teste fora do treino.
Das [seis configurações](reports/comparison.json), a regressão logística com
TF-IDF de uma a três palavras obteve o maior macro-F1 na validação. Prever
sempre a classe majoritária daria 0,4144 no teste da B2W.

Um dos [exemplos](https://oyogi.github.io/crivo/#/exemplos) mostra como o
[classificador](src/crivo/model.py) pode [errar uma negação](docs/erros.md).
Ele interpreta “Não é ruim.” como uma crítica, com score de 0,9998.
O score não é uma probabilidade calibrada de acerto.

## Executar localmente

O projeto usa Python 3.12+ e [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/oyogi/crivo.git
cd crivo
uv run --locked crivo demo
```

Abra [127.0.0.1:8000](http://127.0.0.1:8000). Na primeira execução, o comando
baixa o modelo do site e confere o SHA-256. Para rodar os testes, use
`uv run --locked pytest -q`.

O treino atual desempata termos por ordem alfabética. Essa mudança explica a
[pequena diferença em relação ao modelo publicado](docs/verificacao.md#treino-local-com-desempate-lexical).

[Comandos e treino](docs/modelo.md) · [Protocolo de avaliação](docs/decisoes.md) · [Desempenho em CPU](docs/desempenho.md)

[Código MIT](LICENSE). [Dados, modelos e relatórios](docs/dados.md) sob CC BY-NC-SA 4.0,
com dados da B2W Digital e da Olist. [Créditos da interface](docs/fontes.md).
