<div align="center">

# Crivo

**Análise de sentimentos em português com indicação de revisão humana.**

<a href="https://github.com/oyogi/crivo/actions/workflows/checks.yml"><img src="https://github.com/oyogi/crivo/actions/workflows/checks.yml/badge.svg?branch=main" alt="Checagens" align="middle"></a>
`Python 3.12+`
[`Última versão`](https://github.com/oyogi/crivo/releases/latest)
[`Código MIT`](LICENSE)

[**Testar no navegador**](https://oyogi.github.io/crivo/) · [Exemplos](https://oyogi.github.io/crivo/#/exemplos) · [Resultados](#resultados) · [Rodar localmente](#executar-localmente)

</div>

O Crivo usa TF-IDF e regressão logística para classificar avaliações de compra
como positivas ou negativas. Recomenda revisão humana se o score ficar abaixo
do limiar ou se não reconhecer nenhum termo do comentário.

Na [demonstração](https://oyogi.github.io/crivo/), a análise roda no navegador.
Os comentários ficam na aba.

- Envie o comentário do **fone** para ver um caso de revisão. No recibo,
  selecione “mas dá” para localizar a expressão no texto original.
- Em **Como funciona**, escolha **Testar com o tênis**. Troque cinco
  estrelas por uma. O score permanece em 0,9999 porque só o texto entra no modelo.

[![Testar o Crivo. O recibo do fone mostra o score de 0,5078, recomenda revisão e destaca a expressão “mas dá”.](docs/images/crivo-recibo.jpg)](https://oyogi.github.io/crivo/)

## Resultados

No teste da B2W, **1.724 das 16.988 avaliações** foram para revisão (10,15%).
Nesse grupo estavam **536 dos 797 erros** que o modelo cometeria se classificasse
tudo. A [curva de cobertura e erro](reports/risk_coverage.csv) mostra como o volume
de revisão muda com o limiar escolhido.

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
O estudo não mediu o acerto dos revisores. [Reproduzir a tabela com um comando](docs/verificacao.md#conferir-os-resultados-do-site).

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

Para testar as três [avaliações de exemplo](examples/lote.jsonl) pelo terminal,
baixe o modelo e execute o monitor. Se já usou a demonstração local, o primeiro
comando só confere o arquivo existente.

```bash
uv run --locked crivo download --model
uv run --locked crivo monitor examples/lote.jsonl --model artifacts/release-0.3.0.pkl
```

Com o modelo 0.3.0, uma das três avaliações segue para revisão.
O [monitor](docs/modelo.md#linha-de-comando) compara a frequência de revisão,
de textos curtos e de textos sem termos conhecidos com as taxas de referência.

[Comandos e treino](docs/modelo.md) · [Protocolo de avaliação](docs/decisoes.md) · [Desempenho em CPU](docs/desempenho.md)

## Licenças e contribuições

O [código](LICENSE) usa a licença MIT. Os [dados da B2W e da Olist, os modelos
e os relatórios derivados](docs/dados.md) estão sob CC BY-NC-SA 4.0.
As [fontes da interface](docs/fontes.md) usam a SIL Open Font License 1.1.

[Relatório do teste](reports/resultado.md) · [Como contribuir](CONTRIBUTING.md) · [Relatar um problema](https://github.com/oyogi/crivo/issues/new?template=bug.yml) · [Segurança](SECURITY.md)
