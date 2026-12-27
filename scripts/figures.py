"""gera figuras a partir dos resultados medidos, sem valores desenhados à mão."""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
metrics = json.loads((root / "reports/metrics.json").read_text())
with (root / "reports/risk_coverage.csv").open() as source:
    curve = [row for row in csv.DictReader(source) if row["error_rate"]]
plt.rcParams.update(
    {"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}
)
fig, ax = plt.subplots(figsize=(7.5, 3.2), layout="constrained")
ax.plot(
    [float(r["coverage"]) * 100 for r in curve],
    [float(r["error_rate"]) * 100 for r in curve],
    color="#164d80",
)
p = metrics["test"]["policy"]
if p["error_rate"] is not None:
    threshold = f"{p['threshold']:.2f}".replace(".", ",")
    point = p["coverage"] * 100, p["error_rate"] * 100
    ax.scatter(*point, color="#222222", zorder=3)
    ax.annotate(
        f"limiar escolhido na validação: {threshold}",
        point,
        xytext=(-215, 20),
        textcoords="offset points",
        arrowprops={"arrowstyle": "->", "color": "#555"},
    )
ax.set(
    xlabel="Textos aceitos automaticamente (%)",
    ylabel="Erro entre os aceitos (%)",
    title="O custo de classificar mais textos · teste B2W",
)
ax.grid(alpha=0.2)
fig.savefig(root / "docs/images/cobertura.png", dpi=160)
plt.close(fig)
fig, ax = plt.subplots(figsize=(4.6, 3.6), layout="constrained")
m = metrics["test"]["forced"]["confusion_matrix_negative_positive"]
ax.imshow(m, cmap="Blues")
for y, row in enumerate(m):
    for x, value in enumerate(row):
        ax.text(
            x,
            y,
            f"{value:,}".replace(",", "."),
            ha="center",
            va="center",
            color="white" if value > 6000 else "black",
            fontsize=14,
        )
size = f"{sum(map(sum, m)):,}".replace(",", ".")
ax.set(
    xticks=[0, 1],
    yticks=[0, 1],
    xticklabels=["Negativa", "Positiva"],
    yticklabels=["Negativa", "Positiva"],
    xlabel="Predição",
    ylabel="Rótulo pelas estrelas",
    title=f"Classificando todo o teste · {size} textos",
)
fig.savefig(root / "docs/images/confusao.png", dpi=160)
