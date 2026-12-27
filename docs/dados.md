# Dados e licenças

O [B2W-Reviews01](https://github.com/americanas-tech/b2w-reviews01), de
Livy Real, Marcio Oshiro e Alexandre Mafra / B2W Digital, reúne 132.373
avaliações da Americanas.com de janeiro a maio de 2018.

| Arquivo da B2W | Versão usada |
|---|---|
| Fonte | [B2W-Reviews01.csv](https://github.com/americanas-tech/b2w-reviews01/blob/4639429ec698d7821fc99a0bc665fa213d9fcd5a/B2W-Reviews01.csv) |
| Revisão | `4639429ec698d7821fc99a0bc665fa213d9fcd5a` |
| Tamanho | 49.453.175 bytes |
| SHA-256 | `821fb0bf9f7230b0fba4e4f9fadd75a66d1a9ff0b1657810791d33007eb2ab38` |

O comando `uv run --locked crivo download` baixa o original e confere o
SHA-256. Nesta revisão, o delimitador do CSV é a vírgula.

O corpus, os modelos e os relatórios derivados estão sob
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
A [licença MIT](../LICENSE) do código não libera os dados para uso comercial.

## Preparação

O classificador usa apenas `review_text`. A nota `overall_rating` define a
classe negativa (1 ou 2) ou positiva (4 ou 5). A nota pode discordar do
comentário. Os dados de perfil do comprador ficam fora do treino e dos
relatórios. O arquivo de erros identifica o registro do CSV pela posição,
contando o cabeçalho.

A [limpeza](../src/crivo/data.py) exclui textos vazios e normaliza Unicode,
caixa, pontuação e espaços para identificar duplicatas. Para cada texto
repetido, mantém a primeira ocorrência. Se houver classes diferentes para
o mesmo texto, descarta o grupo inteiro. Três estrelas formam uma classe
separada durante essa checagem. A limpeza não detecta paráfrases.

Após a limpeza, restaram 126.221 registros. Um hash estável de `product_id`
atribui cerca de 70% dos produtos ao treino, 15% à validação e 15% ao teste.
A divisão não isola autores nem datas. O número de avaliações por produto
varia, por isso as proporções por comentário podem ser diferentes.

| Conjunto binário | Produtos | Avaliações |
|---|---:|---:|
| Treino | 29.228 | 77.044 |
| Validação | 6.290 | 16.417 |
| Teste | 6.395 | 16.988 |

As avaliações de três estrelas ficam fora desses conjuntos. As 2.580 que
pertencem a produtos do teste entram em um [diagnóstico separado](../reports/resultado.md).
Uma nota intermediária pode acompanhar uma crítica ou um elogio forte.

Real, L., Oshiro, M. e Mafra, A. (2019).
*B2W-Reviews01: An Open Product Reviews Corpus*. STIL.

## Olist

A versão 2 do [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
contém 99.224 avaliações de pedidos sob CC BY-NC-SA 4.0. A avaliação externa
usa apenas `review_comment_message` e `review_score`. A Olist anonimizou os
comentários.

O arquivo `olist_order_reviews_dataset.csv` tem 14.451.670 bytes e SHA-256
`012b61c7593e34f51fa614efdf802b9c7056ce6aae5307ddb93236e7cfc797d7`.
O [procedimento de avaliação](decisoes.md#avaliação-externa) inclui o download
oficial. O [relatório](../reports/external_olist.json) registra a limpeza e as
4.259 linhas removidas por sobreposição com a B2W. Nenhum comentário da Olist
participou do treino ou da seleção do limiar.
