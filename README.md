# Crivo

[**Avaliar uma compra no GitHub Pages**](https://oyogi.github.io/crivo/) · [Exemplos](https://oyogi.github.io/crivo/#/exemplos) · [Resultados do modelo](#resultados)

O que acontece depois que você envia uma avaliação de compra? O Crivo lê o
comentário em português e ajuda a loja a decidir quais opiniões precisam de
revisão humana. No site, o navegador faz a análise no seu dispositivo. O
comentário e as estrelas ficam na aba.

No teste da B2W, o Crivo separou **1.724 de 16.988 avaliações para
revisão** (10,15%). Nesse grupo estavam **536 dos 797 erros** que o modelo
cometeria se classificasse tudo. Nas outras 15.264 avaliações, o erro foi de
**1,71%**. O estudo não mediu o acerto dos revisores humanos.

[Testar no computador](#rodar-o-servidor-local) · [Gerar demo portátil](#demo-portátil) · [Como o modelo foi avaliado](docs/decisoes.md)

![Cartão-resposta com ilustração do fone, três estrelas e um comentário sobre o som e a duração da bateria.](docs/images/crivo-desktop.jpg)

[Visão da loja](docs/images/crivo-recibo.jpg) · [Celular](docs/images/crivo-mobile.jpg) · [Exemplos](docs/images/crivo-exemplos.jpg)

## Demo portátil

Com Python 3.12+ e [uv](https://docs.astral.sh/uv/), execute na raiz do projeto
`uv run --locked python scripts/export_demo.py`. O comando baixa e confere o
modelo publicado e gera um único arquivo, `artifacts/crivo.html`.

Abra o HTML em um navegador moderno. Quem recebe o arquivo pode testar textos
e comparar exemplos sem instalar Python e sem internet.
[Como conferimos a versão portátil](docs/verificacao.md#interface) · [Publicação no Pages](docs/verificacao.md#github-pages)

## Rodar o servidor local

Os comandos abaixo usam Python 3.12+ e uv.

```bash
git clone https://github.com/oyogi/crivo.git
cd crivo
uv sync --locked
uv run crivo demo
```

Abra [127.0.0.1:8000](http://127.0.0.1:8000). A primeira execução baixa e
confere o [modelo 0.3.0](https://github.com/oyogi/crivo/releases/tag/v0.3.0).
Depois, a interface funciona sem rede.

## Experimente

1. **Envie o cartão do fone.** O texto recebe score 0,5078, abaixo do limiar de 0,81. No recibo da loja, clique em “mas da” para encontrar “mas dá” na frase original. O modelo trabalha com termos sem acento.
2. **Escolha o tênis e mude a nota para uma estrela.** Mantenha o elogio e envie. O modelo continua classificando o texto como positivo. O aviso de divergência aparece depois da decisão.
3. **Teste os limites.** Em Exemplos, filtre por “Casos de teste”. Compare “Não é ruim.” com uma entrada só de emojis. O primeiro mostra uma negação difícil. O segundo vai para revisão sem receber um score.

A loja e os pedidos são fictícios. Os textos iniciais e as notas dos produtos
vêm da [B2W](docs/fontes.md). Para escrever do zero, use **Limpar exemplo**.
Você pode retirar a nota sem perder o texto e desfazer a limpeza de um
comentário próprio. Na aba **Avaliar compra**, cada produto mantém seu
rascunho em memória até a página ser recarregada. O envio é simulado.
Use as setas para mudar a nota e Ctrl + Enter ou ⌘ + Enter para enviar.

<details>
<summary>Treinar e testar o modelo local</summary>

```bash
uv run crivo download
uv run crivo train
uv run crivo serve
```

O treino usa `artifacts/model.pkl` e `artifacts/reports/`. A demo usa
`artifacts/release-0.3.0.pkl`. Os resultados abaixo descrevem a release.
A seleção do vocabulário agora desempata por ordem alfabética. Por isso, um
novo treino pode diferir da versão publicada. [Conferência do treino](docs/verificacao.md).

```bash
uv run crivo predict "O produto chegou quebrado."
uv run crivo monitor examples/lote.jsonl
uv run pytest -q
```

</details>

## Resultados

Mesmo teste com 16.988 avaliações, de produtos separados do treino.
O baseline de classe majoritária tem macro-F1 de 0,4144.

| Medida | 0.2 | 0.3 |
|---|---:|---:|
| Macro-F1 | 0,9409 | **0,9432** |
| Acurácia | 95,12% | **95,31%** |
| Erros classificando tudo | 829 | **797** |
| Textos aceitos sem revisão | 89,93% | 89,85% |
| Erro entre os aceitos | 1,90% | **1,71%** |

Na avaliação externa com **30.211 comentários da Olist**, a acurácia passou
de 91,72% para 91,89%. O modelo aceita 84,50% dos textos, com erro de 3,88%
entre os aceitos. Esses comentários não entraram no treino ou na escolha do limiar.

A conferência do benchmark mediu **11,62 ms na inferência anterior e 0,35 ms
na atual**, na mesma máquina, sem HTTP. [Ambiente e reprodução](docs/desempenho.md).

[Comparação dos modelos](reports/comparison.json) · [Avaliação externa](reports/external_olist.json)
· [Benchmark](reports/benchmark_recheck.json) · [Análise de erros](docs/erros.md)

### Por que o limiar é 0,81?

Na validação B2W, com 16.417 comentários, escolhemos a maior cobertura com
pelo menos 100 decisões automáticas e limite superior de Wilson de 95%
para o erro de até 2%. A [tabela completa](reports/validation_curve.csv)
permite comparar os 50 limiares avaliados.

| Limiar | Para revisão | Cobertura | Erro entre os aceitos | Limite superior de Wilson |
|---|---:|---:|---:|---:|
| 0,80 | 1.568 | 90,45% | 1,80% | 2,02% |
| **0,81** | **1.651** | **89,94%** | **1,74%** | **1,96%** |
| 0,82 | 1.756 | 89,30% | 1,67% | 1,89% |

O limiar de 0,80 excedeu a meta. Com 0,82, a loja precisaria revisar mais
105 comentários. Mantivemos 0,81 no teste e na avaliação externa.

## Decisões

- **TF-IDF e regressão logística** permitem treinar em CPU e inspecionar o peso de cada termo.
- **Trigramas** obtiveram o maior macro-F1 entre seis configurações na validação.
- **Dividir por produto** mantém os produtos do teste fora do treino.
- **Pedir revisão** reduz os erros automáticos e exige que uma pessoa leia parte das avaliações.

As notas 1 e 2 definem a classe negativa. As notas 4 e 5 definem a positiva.
Avaliações de três estrelas ficam fora do treino. A avaliação é exploratória.

[Protocolo](docs/decisoes.md) · [Métricas](reports/metrics.json)
· [UML](docs/architecture.svg) · [diagrams.uml](docs/diagrams.uml)

Usamos dados da [B2W-Reviews01](https://github.com/americanas-tech/b2w-reviews01), de
Real, Oshiro e Mafra / B2W Digital, e da [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
Dados, modelos e relatórios derivados sob CC BY-NC-SA 4.0. Código MIT.
[Fontes tipográficas e licenças](docs/fontes.md).
