# O que os erros mostram

## O que vai para revisão

Na B2W, as avaliações com uma ou duas estrelas representam 29,23% do teste
e 53,02% da fila de revisão. Na Olist, uma em cada quatro avaliações com
nota baixa vai para essa fila.

| Avaliações para revisão | Uma ou duas estrelas | Quatro ou cinco estrelas |
|---|---:|---:|
| [B2W](../reports/metrics.json) | 914 de 4.965 (18,41%) | 810 de 12.023 (6,74%) |
| [Olist](../reports/external_olist.json) | 2.533 de 10.084 (25,12%) | 2.150 de 20.127 (10,68%) |

As taxas são os complementos de `negative_coverage` e `positive_coverage`
nos relatórios. Os totais por classe vêm das linhas da matriz de confusão.
Uma loja que use a fila para atender reclamações deve acompanhar o tempo de
resposta por nota, além da cobertura geral.

## Quando o modelo interpreta mal o texto

Em [Exemplos](https://oyogi.github.io/crivo/#/exemplos), escolha **Casos de
teste** e analise a negação. O modelo classifica “Não é ruim.” como negativa
com score de 0,9998. Edite a frase e retire “Não é”. O score muda
para 0,9999 e a decisão continua negativa.

No primeiro recibo, as três contribuições apontam na mesma direção.
O termo “ruim” pesa −5,0326, “nao” pesa −4,3124 e a sequência “nao ruim”
pesa −0,3501. O modelo aprendeu a associar as duas palavras a críticas,
inclusive quando aparecem juntas. O limiar de 0,81 deixa o erro passar.

## Quando a nota contradiz o texto

Estes três comentários receberam decisão automática com score alto e classe
diferente da indicada pelas estrelas.

| Registro | Nota | Predição | Trecho |
|---|---:|---|---|
| 9045 | 1 | positiva | “Produto excelente, recomendo,e chegou antes do prazo!” |
| 8539 | 1 | positiva | “Ótimo produto ...recomendo ..chegou antes do prazo” |
| 127456 | 4 | negativa | “na segunda vez recebi um produto falsificado e veio pela metade.” |

Os dois primeiros textos elogiam a compra, apesar da nota baixa. O terceiro
reclama do produto, apesar da nota alta. Nesses casos, a divergência pode
estar na nota usada como rótulo. O score alto não resolve esse problema.

Os rótulos foram mantidos. Esses casos continuam contando como erros nas
métricas publicadas. Três exemplos não permitem atribuir todos os erros
à qualidade dos rótulos.

O registro conta as entradas do CSV incluindo o cabeçalho, não as linhas
físicas, pois uma avaliação pode conter quebras de linha.
[Todos os erros destacados](../reports/errors.json).

Fonte: [B2W-Reviews01](https://github.com/americanas-tech/b2w-reviews01/blob/4639429ec698d7821fc99a0bc665fa213d9fcd5a/B2W-Reviews01.csv),
Real, Oshiro e Mafra / B2W Digital, CC BY-NC-SA 4.0.
