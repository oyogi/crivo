"""gera o resumo da release e a simulação exclusiva da validação."""

import json
from pathlib import Path

import numpy as np

from crivo.artifacts import MODEL_SHA256, RELEASE_MODEL, VERSION, ensure_model
from crivo.data import SOURCE_SHA256, partition, prepare, sha256
from crivo.model import score_texts, select_threshold
from crivo.train import load_bundle, write_json

ROOT = Path(__file__).resolve().parents[1]


def summary(size, report):
    matrix = report["forced"]["confusion_matrix_negative_positive"]
    policy = report["policy"]
    return {
        "rows": size,
        "forced_errors": matrix[0][1] + matrix[1][0],
        "accepted": policy["accepted"],
        "errors": policy["errors"],
        "negative_coverage": policy["negative_coverage"],
        "positive_coverage": policy["positive_coverage"],
    }


def generate():
    csv = ROOT / "data/B2W-Reviews01.csv"
    metrics = json.loads((ROOT / "reports/metrics.json").read_text(encoding="utf-8"))
    external = json.loads(
        (ROOT / "reports/external_olist.json").read_text(encoding="utf-8")
    )
    olist = external["models"]["current"]
    if not (
        sha256(csv) == SOURCE_SHA256 == metrics["source_sha256"]
        and metrics["model_sha256"] == olist["model_sha256"] == MODEL_SHA256
    ):
        raise ValueError("confira as versões do corpus e dos relatórios da release")
    bundle = load_bundle(ensure_model(ROOT / RELEASE_MODEL))
    validation = partition(prepare(csv)[0])["validation"]
    p, known = score_texts(bundle["model"], [r.text for r in validation])
    selected, curve = select_threshold(
        np.array([r.label for r in validation]), p, known, metrics["target_error"]
    )
    if not (
        selected == metrics["validation_policy"]
        and selected["threshold"] == bundle["threshold"] == olist["threshold"]
    ):
        raise ValueError("a validação diverge da política publicada")
    return {
        "version": VERSION,
        "threshold": bundle["threshold"],
        "target": metrics["target_error"],
        "validation_rows": len(validation),
        "validation": [
            {
                key: row[key]
                for key in ("threshold", "accepted", "errors", "wilson_upper_95")
            }
            for row in curve
        ],
        "b2w": summary(metrics["splits"]["test"]["rows"], metrics["test"]),
        "olist": summary(external["cleaning"]["evaluated_rows"], olist),
    }


if __name__ == "__main__":
    write_json(ROOT / "src/crivo/results.json", generate())
