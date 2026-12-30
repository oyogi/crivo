# Usar o Crivo

Os comandos usam Python 3.12+ e [uv](https://docs.astral.sh/uv/) na raiz
do repositório. Para testar sem instalar nada, abra a
[demonstração](https://oyogi.github.io/crivo/) ou os [exemplos](https://oyogi.github.io/crivo/#/exemplos).

## Modelo do site

```bash
uv run --locked crivo demo
```

Abra [127.0.0.1:8000](http://127.0.0.1:8000). O comando baixa a
[versão 0.3.0](https://github.com/oyogi/crivo/releases/tag/v0.3.0) na primeira
execução e confere o SHA-256 a cada uso. Encerre com Ctrl + C. Se a porta
estiver ocupada, use `uv run --locked crivo demo --port 0` e abra o endereço
que aparecer no terminal.

Para gerar um arquivo que funciona sem rede e sem Python no computador
de destino, execute `uv run --locked python scripts/export_demo.py` e abra
`artifacts/crivo.html`. O arquivo leva o modelo, as fontes e as ilustrações.
[Como a demonstração foi verificada](verificacao.md#interface).

## Linha de comando

Use `download --model` para obter apenas o modelo publicado. O comando confere
o SHA-256 antes de salvar e reutiliza cópias verificadas. Não é preciso
iniciar o servidor nem baixar os dados de treino.

```bash
uv run --locked crivo download --model
uv run --locked crivo predict "O produto chegou quebrado." --model artifacts/release-0.3.0.pkl
uv run --locked crivo monitor examples/lote.jsonl --model artifacts/release-0.3.0.pkl
```

O [lote de exemplo](../examples/lote.jsonl) contém um objeto JSON com o campo
`text` por linha. O monitor lê até 512 avaliações por vez e compara três taxas
com a referência do teste do modelo.

- Textos encaminhados para revisão.
- Textos sem termos conhecidos.
- Textos com até cinco palavras.

O monitor precisa das três taxas de referência no modelo. Se uma linha estiver
inválida, indica o número sem reproduzir o comentário. Mudanças nessas taxas
não comprovam perda de acurácia. Para medi-la, são necessários novos rótulos.

## Treinar na B2W

```bash
uv run --locked crivo download
uv run --locked crivo train
uv run --locked crivo serve
```

O [treino](../src/crivo/train.py) grava `artifacts/model.pkl` e relatórios em
`artifacts/reports/`. Preserva a versão publicada e os relatórios de `reports/`.
O desempate no corte do vocabulário [mudou desde a publicação](verificacao.md#treino-local-com-desempate-lexical).

Sem `--model`, os comandos `serve`, `predict` e `monitor` preferem o treino local.
Se ele estiver ausente, usam a versão publicada já baixada. O nome
`release-0.3.0.pkl` fica reservado ao arquivo com o SHA-256 da publicação.
O comando `demo` exige esse conteúdo mesmo ao receber outro caminho.
Use apenas o [modelo publicado ou um treino local confiável](../SECURITY.md).

## Ler o recibo

Envie o comentário do fone. O score de 0,5078 fica abaixo do limiar de 0,81.
Selecione “mas dá” para localizar a expressão na frase original. Abaixo do título
do gráfico aparece “mas da”, a forma sem acento usada no cálculo. A tabela mostra
os cinco termos de maior contribuição em valor absoluto, ou menos se o texto
tiver poucos termos conhecidos. Cada contribuição é o valor de TF-IDF do termo
multiplicado pelo coeficiente da regressão logística.

Escolha **Editar avaliação** e experimente este comentário.

> O som é excelente e a bateria dura o dia inteiro. Recomendo!

Envie de novo e abra **Comparar com a versão anterior**. O novo texto recebe
[classificação positiva e score de 0,9994](images/crivo-comparacao.jpg).

Para mudar só a nota, abra **Como funciona** e escolha **Testar com o tênis**.
O comentário de cinco estrelas vem do [conjunto de treino da B2W](fontes.md).
Ao selecionar **Trocar para 1 estrela**, a comparação abre automaticamente.
O resultado continua positivo, com score de 0,9999. A interface sinaliza a
divergência entre nota e texto depois da classificação. O exemplo demonstra
quais dados entram no modelo. A avaliação de desempenho usa produtos separados
do treino.

Só a última versão enviada fica disponível para comparação. **Escrever outra
avaliação** inicia um novo comentário sem comparação. O formulário local envia
apenas o texto atual a `/predict`. No GitHub Pages, o navegador faz todo o cálculo.

Sem termos conhecidos, a resposta traz `motivo="sem_vocabulario"`,
`score=null` e `termos=[]`. Perto do limiar, a API mantém a precisão necessária
para justificar a decisão. A tela usa “<” se quatro casas esconderiam a diferença.

Cada produto mantém seu rascunho e a opção **Desfazer** na memória da aba.
Os botões Voltar e Avançar restauram rascunhos e recibos sem reenviar textos.
O histórico guarda só um identificador do produto ou do exemplo. Recarregar
a página descarta os comentários.
Use as setas para mudar a nota e Ctrl + Enter ou ⌘ + Enter para enviar.
O servidor local atende apenas em `127.0.0.1` e não grava nem registra textos.
Há dois limites, de 10 mil pontos de código por comentário e 32 KiB por
requisição JSON em UTF-8. Um texto com muitos emojis pode atingir os 32 KiB antes de chegar a 10 mil caracteres.

[Dados e licenças](dados.md) · [Decisões do experimento](decisoes.md) · [Análise de erros](erros.md)
