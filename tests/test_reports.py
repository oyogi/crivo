"""confere a curva de validação da release sem precisar do modelo ou do corpus."""

import csv
import json
from pathlib import Path

import pytest

from crivo.artifacts import MODEL_SHA256
from crivo.model import wilson_upper
from crivo.train import write_report

REPORTS = Path(__file__).parents[1] / "reports"


def test_published_summary_matches_training_metrics(tmp_path):
    metrics = json.loads((REPORTS / "metrics.json").read_text(encoding="utf-8"))
    summary = tmp_path / "resultado.md"
    write_report(summary, metrics)
    assert summary.read_text(encoding="utf-8") == (REPORTS / "resultado.md").read_text(
        encoding="utf-8"
    )


def test_validation_curve_reproduces_published_choice():
    metrics = json.loads((REPORTS / "metrics.json").read_text(encoding="utf-8"))
    olist = json.loads((REPORTS / "external_olist.json").read_text(encoding="utf-8"))
    external = olist["models"]["current"]
    assert metrics["model_sha256"] == external["model_sha256"] == MODEL_SHA256
    with (REPORTS / "validation_curve.csv").open(encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    assert [float(row["limiar"]) for row in rows] == [i / 100 for i in range(50, 100)]
    size = metrics["splits"]["validation"]["rows"]
    eligible = []
    for row in rows:
        accepted, errors = int(row["classificadas"]), int(row["erros"])
        assert accepted + int(row["para_revisao"]) == size
        assert float(row["cobertura"]) == pytest.approx(accepted / size)
        assert float(row["erro_entre_aceitas"]) == pytest.approx(errors / accepted)
        upper = wilson_upper(errors, accepted)
        assert float(row["limite_superior_wilson_95"]) == pytest.approx(upper)
        if accepted >= 100 and upper <= metrics["target_error"]:
            eligible.append(row)

    choice = max(eligible, key=lambda row: int(row["classificadas"]))
    policy = metrics["validation_policy"]
    assert float(choice["limiar"]) == policy["threshold"] == external["threshold"]
    assert int(choice["classificadas"]) == policy["accepted"]
    assert int(choice["erros"]) == policy["errors"]
