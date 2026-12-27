# Como contribuir

Relatos de erro, ideias e pull requests são bem-vindos. Para uma mudança grande, abra uma
issue antes.

## Preparar

Python 3.12+ e [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/oyogi/crivo.git
cd crivo
uv sync --locked
```

## Antes do pull request

| Verificação | Comando |
|---|---|
| Estilo | `uv run ruff check src tests scripts` |
| Formatação | `uv run ruff format --check src tests scripts` |
| Testes | `uv run pytest -q` |
| Pacote | `uv build` |

A CI repete essas checagens em Python 3.12 e 3.14. No 3.12 também confere
a interface com Chrome, Playwright e axe-core. Para conferir localmente com
Chrome ou Chromium instalado, execute `uv run --locked --with playwright==1.66.1 python scripts/check_ui.py`.
Para incluir as verificações automáticas de acessibilidade, acrescente
`--axe caminho/axe.min.js` (axe-core 4.10.3).

## Mudanças no modelo

- Escolha modelo e limiar na validação. O teste e a Olist servem só para avaliar.
- Confira o novo treino em `artifacts/reports/`. Use `--reports reports`
  apenas ao atualizar os resultados publicados. Atualize o README e execute
  `uv run --locked python scripts/validation_curve.py` depois de publicar o modelo e conferir
  os relatórios da nova versão.
- Explique a decisão em [docs/decisoes.md](docs/decisoes.md).

Não envie o corpus, modelos treinados ou textos com dados pessoais. A
[licença dos dados](docs/dados.md) é diferente da licença do código.

Use [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/), como
`fix(train): …`.
