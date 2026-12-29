# Decisões do experimento

## Modelo

O [treino](../src/crivo/train.py) compara seis configurações no mesmo conjunto
de validação. O critério é o macro-F1, com a cobertura como desempate. Prever
sempre a classe majoritária acerta 70,77% do teste B2W, mas deixa passar todas
as avaliações negativas. O macro-F1 dá o mesmo peso a cada classe.

TF-IDF e regressão logística permitem treinar em CPU e calcular quanto cada
expressão contribuiu para a decisão. Manter palavras frequentes preserva
expressões como “não recomendo”. A configuração escolhida, `trigram100-c8`,
usa sequências de uma a três palavras, até 100 mil termos, `min_df=2` e `C=8`.

[Resultados dos seis candidatos](../reports/comparison.json) · [Matriz de confusão](images/confusao.png) · [Fluxo do experimento](architecture.svg)

## Revisão

O [classificador](../src/crivo/model.py) calcula o score da classe mais
provável. Se o score fica abaixo do limiar ou se nenhum termo é conhecido,
o texto vai para revisão. Os scores não foram calibrados.

O objetivo é classificar o maior número de textos mantendo o limite superior
do intervalo de Wilson de 95% para o erro em até 2%. Cada limiar precisa aceitar
pelo menos 100 textos da validação. Se nenhum atender aos dois critérios,
todas as avaliações vão para revisão.

Na validação B2W, com 16.417 avaliações, o limiar de 0,80 excedeu a meta.
Subir de 0,81 para 0,82 enviaria mais 105 avaliações para revisão e retiraria
12 erros das decisões automáticas.

| Limiar | Para revisão | Cobertura | Erro entre as aceitas | Limite superior de Wilson |
|---|---:|---:|---:|---:|
| 0,80 | 1.568 | 90,45% | 1,80% | 2,02% |
| **0,81** | **1.651** | **89,94%** | **1,74%** | **1,96%** |
| 0,82 | 1.756 | 89,30% | 1,67% | 1,89% |

A [curva de validação](../reports/validation_curve.csv) reúne os 50 limiares
de 0,50 a 0,99. No teste, o limiar escolhido cobriu 89,85% dos textos, com
erro de 1,71% e limite superior de Wilson de 1,93%. A [curva de teste](images/cobertura.png)
serve apenas para diagnóstico.

## Limites da avaliação

O piloto usava uma meta de 10%, que aceitava quase tudo na validação.
A meta passou para 2% depois que o primeiro resultado de teste já era conhecido.
Por isso, os resultados publicados são exploratórios.

Modelo e limiar compartilham a validação. O intervalo não corrige a busca entre
candidatos nem a dependência entre avaliações do mesmo produto. Incluir a
validação em um novo treino mudaria os scores usados para escolher o limiar.

A [limpeza](dados.md) remove conflitos de rótulo no corpus inteiro. As métricas
valem para essa base filtrada. A divisão isola produtos, mas pode haver autores
e datas em comum.

## Comparação com a versão anterior

O teste B2W manteve as mesmas partições da versão 0.2. A versão 0.3 corrigiu
84 erros e introduziu 52, um saldo de 32 erros a menos. O macro-F1 passou de
0,9409 para 0,9432. O [bootstrap pareado por produto](../reports/paired_comparison.json),
com 2.000 réplicas e semente 42, dá intervalo percentil de 95% para o ganho de
acurácia entre 0,051 e 0,330 ponto percentual. O intervalo descreve este teste.

Para reproduzir, [baixe e confira as duas versões](desempenho.md#reproduzir) e execute

```bash
uv run --locked python scripts/compare.py --baseline artifacts/baseline.pkl --model artifacts/release-0.3.0.pkl
```

## Avaliação externa

A Olist foi reservada para avaliação depois da seleção na B2W. O
[script](../scripts/evaluate_olist.py) exclui comentários vazios, duplicatas,
conflitos, três estrelas e textos presentes em qualquer partição da B2W bruta.
Restaram 30.211 comentários. Com o modelo e o limiar mantidos, o erro subiu
para 3,88% entre os 84,50% classificados automaticamente.

Para avaliar a versão publicada, baixe a base B2W e o modelo usado no site.
O último comando obtém o arquivo da Olist e calcula as métricas externas.

```bash
uv run --locked crivo download
uv run --locked crivo download --model
uv run --locked python scripts/evaluate_olist.py --download --model artifacts/release-0.3.0.pkl
```

A saída fica em `artifacts/reports/external_olist.json`. Para incluir a versão
0.2, acrescente `--baseline artifacts/baseline.pkl` ao último comando.
O [relatório publicado](../reports/external_olist.json) inclui as duas versões.
