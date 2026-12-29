# Exemplos e capturas

As capturas mostram o Crivo em execução no [computador](images/crivo-desktop.jpg)
e no [celular](images/crivo-mobile.jpg), com a [análise do fone](images/crivo-recibo.jpg),
a [comparação após a edição](images/crivo-comparacao.jpg) e a
[lista de exemplos](images/crivo-exemplos.jpg). Os gráficos são gerados por
`scripts/figures.py` a partir dos relatórios. O diagrama é renderizado de
`diagrams.uml` com PlantUML.

Seis avaliações da página `/exemplos` vêm do
[CSV do B2W-Reviews01](https://github.com/americanas-tech/b2w-reviews01/blob/4639429ec698d7821fc99a0bc665fa213d9fcd5a/B2W-Reviews01.csv):

| Registro | Produto na B2W | Nota | Exemplo na interface |
|---:|---:|---:|---|
| 14 | 29302228 | 5 | Elogio |
| 79 | 27818579 | 1 | Crítica |
| 345 | 14738991 | 3 | Opinião mista |
| 3502 | 27564039 | 5 | Tênis Ritmo |
| 4875 | 28609570 | 1 | Mochila Serra |
| 54628 | 24630914 | 3 | Fone sem fio Onda |

A contagem inclui o cabeçalho e trata cada registro CSV como uma unidade,
mesmo quando há quebras de linha no comentário. Os textos e as notas iniciais
são os do corpus. Os produtos da loja foram criados para a demonstração.
Os nomes, números dos pedidos, características e status de entrega são fictícios.
Os [desenhos dos produtos](../src/crivo/products/), o [logotipo](../src/crivo/wordmark.svg)
e o [carimbo de entrega](../src/crivo/stamp.svg) foram desenhados em SVG
para o Crivo. A interface carrega esses arquivos localmente.

Real, Oshiro e Mafra / B2W Digital. CC BY-NC-SA 4.0.

Os dois exemplos adicionais, “Não é ruim.” e “😍😍😍”, são casos de teste
escritos para a interface. O primeiro expõe um limite da classificação por
sequências de palavras. O segundo não contém termos do vocabulário.

## Tipografia

A interface inclui os arquivos WOFF2 latinos de [Newsreader](../src/crivo/fonts/newsreader-LICENSE.txt)
e [Public Sans](../src/crivo/fonts/public-sans-LICENSE.txt), distribuídos pelo
Fontsource 6.0.0 sob SIL Open Font License 1.1. O navegador carrega as
fontes diretamente da demo local.
