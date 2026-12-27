# Modelo

Crivo 0.3.0. TF-IDF com até 100 mil features e regressão logística.

| Entrada | Saída |
|---|---|
| Texto de uma avaliação | positiva, negativa ou revisar |

Treinado no B2W-Reviews01. Notas 1 e 2 definem a classe negativa; 4 e 5,
a positiva. Três estrelas fica fora do treino e aparece num diagnóstico
separado. Só o corpo da avaliação vira feature.

## Uso

`predict` analisa um texto e `serve` abre a interface local. O formulário envia
apenas o comentário a `/predict`. Depois da classificação, a interface compara
a nota opcional com a decisão. Uma ou duas estrelas com texto positivo, ou
quatro ou cinco com texto negativo, geram um aviso. O aviso não muda a classe
ou o score. Três estrelas e casos de revisão ficam fora dessa comparação.

O gráfico mostra até cinco contribuições calculadas por TF-IDF × coeficiente.
Quando identifica o trecho correspondente, a interface permite destacá-lo no
comentário original. O destaque é uma ajuda de leitura. O cálculo continua
usando os termos normalizados. Sem termos conhecidos, o resultado tem
`motivo="sem_vocabulario"`, `score=null` e `termos=[]`. Isso evita interpretar
o intercepto como evidência. Perto do limiar a API mantém a precisão necessária
para justificar a decisão. A tela usa “<” se quatro casas esconderiam a diferença.

A demo atende somente em 127.0.0.1. Ela não grava nem registra avaliações.
A navegação preserva o texto em memória enquanto a aba está aberta.
O formulário conta até 10 mil pontos de código e confere o tamanho do JSON
em UTF-8 antes de enviar. Uma avaliação com muitos emojis pode atingir os
32 KiB da requisição antes dos 10 mil caracteres. A versão portátil aplica
os mesmos limites.

`demo` confere o SHA-256 do arquivo de release em cada execução, inclusive
com `--model`. Para modelos próprios, use `serve --model caminho.pkl`.
Sem caminho explícito, `serve`, `monitor` e `predict` preferem o treino em
`artifacts/model.pkl` e usam a release já baixada se o treino estiver ausente.

`monitor` compara taxa de revisão, ausência de vocabulário e textos curtos
com a referência do teste. O comando exige as três taxas de referência no
modelo. Quando o JSONL é inválido, indica a linha sem reproduzir a avaliação.
Esses sinais não medem acurácia sem novos rótulos.

## Limites

As notas podem discordar do texto. Ironia e opiniões mistas podem receber
score alto. O corpus é de 2018 e o modelo não foi avaliado em delivery.
O split não isola autores ou datas. O protocolo é exploratório;
[detalhes da avaliação](decisoes.md).

O pickle da [release](https://github.com/oyogi/crivo/releases/tag/v0.3.0)
corresponde ao modelo avaliado. Carregue apenas pickles de origem confiável.
As versões e o hash estão nos metadados da release.

Código MIT. Corpus, modelo e relatórios derivados: CC BY-NC-SA 4.0.
[Atribuição](dados.md).
