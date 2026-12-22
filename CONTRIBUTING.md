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

A CI repete tudo em Python 3.12 e 3.14.

## Mudanças no modelo

- Escolha modelo e limiar na validação. O teste e a Olist servem só para avaliar.
- Refaça os relatórios com `uv run crivo train` e atualize os números no README.
- Explique a decisão em [docs/decisoes.md](docs/decisoes.md).

Não envie o corpus, modelos treinados ou textos com dados pessoais. A
[licença dos dados](docs/dados.md) é diferente da licença do código.

Use [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/), como
`fix(train): …`.
