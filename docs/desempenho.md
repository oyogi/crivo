# Desempenho

Conferência do benchmark em Linux, Python 3.14.8, Intel Core i5-1335U,
`OPENBLAS_NUM_THREADS=1`. Foram 500 predições completas, incluindo a análise
dos termos, sobre 200 textos do teste, após dez chamadas de aquecimento.
Não inclui carga do modelo ou HTTP.

| Caminho | Modelo | Mediana | P95 |
|---|---|---:|---:|
| Inferência da 0.2 | 40 mil features | 11,617 ms | 12,258 ms |
| Atual | 100 mil features | 0,347 ms | 0,437 ms |

O caminho `legacy` reproduz as duas transformações e a reconstrução dos nomes
em cada chamada. O atual transforma uma vez e mantém os nomes em cache.
A comparação troca também o modelo, como no uso das duas versões.
[Resultados e ambiente](../reports/benchmark_recheck.json).

## Reproduzir

Baixe o corpus e os dois modelos na raiz do repositório. O exemplo usa Linux
e o [GitHub CLI](https://cli.github.com/). Confira o SHA-256 da versão anterior
antes de carregar o arquivo.

```bash
uv run --locked crivo download
uv run --locked python scripts/export_demo.py
gh release download v0.2.0 --repo oyogi/crivo --pattern model.pkl --output artifacts/baseline.pkl
echo 'a2268c3a6846d6236ed3292a88aeaeca9ca60ecb24fe08f36a6de81aad87f56c  artifacts/baseline.pkl' | sha256sum -c -
```

Com a conferência concluída, meça os dois caminhos na mesma máquina.

```bash
OPENBLAS_NUM_THREADS=1 uv run --locked python scripts/benchmark.py --engine legacy --model artifacts/baseline.pkl --output artifacts/benchmark-legacy.json
OPENBLAS_NUM_THREADS=1 uv run --locked python scripts/benchmark.py --model artifacts/release-0.3.0.pkl --output artifacts/benchmark-current.json
```

Os tempos variam entre máquinas e execuções. A medição original da versão 0.3
continua em [performance.json](../reports/performance.json).
