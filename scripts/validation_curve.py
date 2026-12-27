"""confere o limiar publicado e gera a curva da validação B2W."""

import csv
import json
from pathlib import Path

import numpy as np

from crivo.artifacts import MODEL_SHA256, RELEASE_MODEL, ensure_model
from crivo.data import SOURCE_SHA256, partition, prepare, sha256
from crivo.model import score_texts, select_threshold
from crivo.train import load_bundle

ROOT = Path(__file__).resolve().parents[1]


def generate():
    source = ROOT / "data/B2W-Reviews01.csv"
    metrics = json.loads((ROOT / "reports/metrics.json").read_text(encoding="utf-8"))
    external = json.loads(
        (ROOT / "reports/external_olist.json").read_text(encoding="utf-8")
    )
    olist = external["models"]["current"]
    if not (
        sha256(source) == SOURCE_SHA256 == metrics["source_sha256"]
        and metrics["model_sha256"] == olist["model_sha256"] == MODEL_SHA256
    ):
        raise ValueError("confira as versões do corpus e dos relatórios da release")
    bundle = load_bundle(ensure_model(ROOT / RELEASE_MODEL))
    validation = partition(prepare(source)[0])["validation"]
    p, known = score_texts(bundle["model"], [r.text for r in validation])
    selected, curve = select_threshold(
        np.array([r.label for r in validation]), p, known, metrics["target_error"]
    )
    if not (
        selected == metrics["validation_policy"]
        and selected["threshold"] == bundle["threshold"] == olist["threshold"]
    ):
        raise ValueError("a validação diverge da política publicada")
    return [
        {
            "limiar": row["threshold"],
            "classificadas": row["accepted"],
            "para_revisao": len(validation) - row["accepted"],
            "erros": row["errors"],
            "cobertura": row["coverage"],
            "erro_entre_aceitas": row["error_rate"],
            "limite_superior_wilson_95": row["wilson_upper_95"],
        }
        for row in curve
    ]


if __name__ == "__main__":
    rows = generate()
    path = ROOT / "reports/validation_curve.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
