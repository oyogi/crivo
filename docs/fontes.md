# Exemplos e capturas

As capturas mostram o Crivo em execução. Os gráficos são gerados por
`scripts/figures.py` a partir dos relatórios. O diagrama é renderizado de
`diagrams.uml` com PlantUML.

Os exemplos da página `/exemplos` vêm do
[CSV do B2W-Reviews01](https://github.com/americanas-tech/b2w-reviews01/blob/4639429ec698d7821fc99a0bc665fa213d9fcd5a/B2W-Reviews01.csv):

| Linha | Produto | Nota |
|---|---|---|
| 14 | 29302228 | 5 |
| 79 | 27818579 | 1 |
| 345 | 14738991 | 3 |

A contagem inclui o cabeçalho. Os textos são exibidos sem alteração.

Real, Oshiro e Mafra / B2W Digital. CC BY-NC-SA 4.0.

Os dois exemplos adicionais, “Não é ruim.” e “😍😍😍”, são casos de teste
escritos para a interface. O primeiro expõe um limite da classificação por
sequências de palavras. O segundo não contém termos do vocabulário.

## Tipografia

A interface inclui os arquivos WOFF2 latinos de [Newsreader](../src/crivo/fonts/newsreader-LICENSE.txt)
e [Public Sans](../src/crivo/fonts/public-sans-LICENSE.txt), distribuídos pelo
Fontsource 6.0.0 sob SIL Open Font License 1.1. O navegador carrega as
fontes diretamente da demo local.
