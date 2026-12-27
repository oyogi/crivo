"""treino completo em uma fixture pequena, sem rede ou corpus externo."""

import csv
import json

import pytest

from crivo import train
from crivo.data import partition, prepare, sha256
from crivo.model import batch_signals, predict


@pytest.fixture
def source(tmp_path, monkeypatch):
    source = tmp_path / "reviews.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["product_id", "review_text", "overall_rating"])
        for product in range(800):
            writer.writerow(
                [
                    f"p{product}",
                    f"excelente gostei recomendo produto qualidade amostra {product}",
                    5,
                ]
            )
            writer.writerow(
                [
                    f"p{product}",
                    f"péssimo quebrado defeito devolução ruim amostra {product}",
                    1,
                ]
            )
    monkeypatch.setattr(train, "SOURCE_SHA256", sha256(source))
    monkeypatch.setattr(train, "MODEL_CANDIDATES", [{"name": "fixture", "c": 8.0}])
    return source


def test_train_save_load_predict_pipeline(tmp_path, source):
    artifacts, reports = tmp_path / "artifacts", tmp_path / "reports"
    result = train.run(source, artifacts, reports)
    bundle = train.load_bundle(artifacts / "model.pkl")
    assert result["model_sha256"] == sha256(artifacts / "model.pkl")
    assert result["test"]["forced"]["macro_f1"] > 0.95
    assert json.loads((reports / "metrics.json").read_text()) == result
    assert (reports / "risk_coverage.csv").exists()
    assert result["test"]["slices"]["up_to_5_words"]["forced"]["accuracy"] is None
    assert result["three_star_diagnostic"] is None
    rows = partition(prepare(source)[0])["test"]
    assert bundle["reference"] == batch_signals(
        bundle["model"], (row.text for row in rows), bundle["threshold"]
    )
    assert predict(bundle, "excelente gostei recomendo")["decisao"] == "positiva"
    assert predict(bundle, "péssimo quebrado defeito")["decisao"] == "negativa"
    assert predict(bundle, "xilofonecosmico")["decisao"] == "revisar"


def test_report_when_no_threshold_meets_target(tmp_path, source):
    artifacts, reports = tmp_path / "artifacts", tmp_path / "reports"
    result = train.run(source, artifacts, reports, target_error=0.0015)
    assert result["test"]["policy"]["accepted"] == 0
    assert result["monitor_reference"]["review_rate"] == 1.0
    report = (reports / "resultado.md").read_text(encoding="utf-8")
    assert "nenhum limiar elegível" in report
    assert "sem decisões automáticas" in report
    assert "0,15%" in report
