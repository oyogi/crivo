# AGENTS.md

Classificador de avaliações em português, positiva ou negativa, com opção de revisão.
TF-IDF e regressão logística em CPU, com CLI e demo local.

## Mapa

| Caminho | Conteúdo |
|---|---|
| `src/crivo/data.py` | Download conferido, limpeza e divisão por produto |
| `src/crivo/train.py` | Treino, escolha do limiar e avaliação |
| `src/crivo/model.py` | Predição, explicações e sinais de lote |
| `src/crivo/artifacts.py` | Modelo publicado, fixado por SHA-256 |
| `src/crivo/web.py` | Demo em `127.0.0.1` |
| `scripts/` | Benchmark, comparação, avaliação externa e figuras |
| `reports/`, `docs/` | Resultados gerados e decisões |

## Comandos

```bash
uv sync --locked
uv run ruff check src tests scripts
uv run ruff format --check src tests scripts
uv run pytest -q
uv run crivo demo
```

Os testes rodam offline. `crivo download` e `crivo demo` baixam arquivos.

## Regras

- Modelo e limiar são escolhidos na validação, nunca no teste ou na Olist.
- A divisão é por produto. Mudar `normalize` ou `split_for` muda as partições e invalida
  os resultados publicados.
- Não edite `reports/*.json` à mão: gere de novo pelo treino ou pelos scripts e atualize
  os números do README e de `docs/`.
- Fonte e modelo têm SHA-256 fixo no código. Não remova a conferência.
- O modelo é um pickle: carregue só o publicado ou o treinado localmente.
- A demo atende só em `127.0.0.1` e não grava nem registra os textos.
- `data/` e `artifacts/` ficam fora do Git. Dados e modelos derivados são CC BY-NC-SA 4.0,
  o código é MIT.
- Documentação e mensagens em português. Comentários curtos, em minúsculas, só para o
  que não é óbvio.
- Commits seguem [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/).
