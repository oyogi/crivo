# Resultado do experimento

Fonte, versões e configurações do treino estão em [metrics.json](metrics.json).
O teste contém 16.988 textos de produtos fora do treino.

| avaliação no teste | resultado |
| --- | ---: |
| macro-F1 ao prever sempre a classe majoritária | 0,4144 |
| macro-F1 do modelo, classificando tudo | 0,9432 |
| acurácia do modelo, classificando tudo | 95,31% |
| recall de negativas, classificando tudo | 91,56% |
| limiar escolhido na validação | 0,81 |
| cobertura automática | 89,85% |
| erro entre decisões automáticas | 1,71% |
| textos enviados para revisão | 10,15% |

O modelo classificou 15.264 textos automaticamente. O erro seletivo
considera apenas essas decisões e deve ser lido junto com a cobertura.
Na validação, o limiar precisa aceitar pelo menos 100 textos e manter o
limite superior de Wilson de 95% para o erro em até 2%. A escolha do modelo
e do limiar na mesma validação pode favorecer estimativas otimistas.

Entre 6 configurações, trigram100-c8 obteve o maior macro-F1
na validação, com cobertura como desempate. O vocabulário tem 100.000 termos.
O treino e a avaliação levaram 36,3 s, sem incluir o download.

No diagnóstico de três estrelas, 29,77% dos textos foram para revisão. O classificador binário não foi treinado para identificar avaliações de três estrelas.

[Curva de cobertura e erro](risk_coverage.csv) · [Erros de score alto](errors.json)

Os erros apontam o registro do CSV original, contando o cabeçalho, sem copiar avaliações para o Git.
O relatório também traz métricas separadas por textos de até cinco palavras
e textos mais longos. Esses recortes são diagnósticos, sem retreino por recorte.
