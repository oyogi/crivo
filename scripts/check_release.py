"""recalcula os resultados do modelo publicado sem retreinar ou escrever relatórios."""

import argparse
import json
from http.client import HTTPException
from pathlib import Path

import evaluate_olist as olist
import numpy as np

from crivo.artifacts import MODEL_SHA256, RELEASE_MODEL, ensure_model
from crivo.data import (
    SOURCE_SHA256,
    download,
    partition,
    prepare,
    sha256,
    split_row_hashes,
)
from crivo.train import evaluate

REPORTS = Path(__file__).resolve().parents[1] / "reports"
B2W = Path("data/B2W-Reviews01.csv")
OLIST = Path("data") / olist.CSV_NAME


def summary(name, result, expected):
    for key in ("model_sha256", "threshold", "forced", "policy"):
        if result[key] != expected[key]:
            raise ValueError(f"{name} divergiu do relatório no campo {key}")
    forced, policy = result["forced"], result["policy"]
    (tn, fp), (fn, tp) = forced["confusion_matrix_negative_positive"]
    total = tn + fp + fn + tp
    reviewed = total - policy["accepted"]
    errors = fp + fn
    rate = policy["error_rate"]
    risk = f"{rate:.2%}" if rate is not None else "sem decisões automáticas"
    text = (
        f"{name} · {total:,} avaliações\n"
        f"  Macro-F1 classificando tudo  {forced['macro_f1']:.4f}\n"
        f"  Decisões automáticas         {policy['accepted']:,} ({policy['coverage']:.2%})\n"
        f"  Erros nessas decisões        {policy['errors']:,} ({risk})\n"
        f"  Para revisão                 {reviewed:,}\n"
        f"  Erros na fila de revisão     {errors - policy['errors']:,} de {errors:,}"
    )
    return text.translate(str.maketrans(",.", ".,"))


def check_b2w():
    metrics = json.loads((REPORTS / "metrics.json").read_text(encoding="utf-8"))
    if not (
        sha256(B2W) == SOURCE_SHA256 == metrics["source_sha256"]
        and sha256(RELEASE_MODEL) == MODEL_SHA256 == metrics["model_sha256"]
    ):
        raise ValueError("confira os arquivos da B2W e do modelo publicado")
    reviews, cleaning = prepare(B2W)
    parts = partition(reviews)
    if (
        cleaning != metrics["cleaning"]
        or split_row_hashes(parts) != metrics["split_row_sha256"]
    ):
        raise ValueError("a limpeza ou as partições da B2W mudaram")
    test = parts["test"]
    result = evaluate(
        RELEASE_MODEL, [row.text for row in test], np.array([row.label for row in test])
    )
    expected = {
        "model_sha256": metrics["model_sha256"],
        "threshold": metrics["validation_policy"]["threshold"],
        **metrics["test"],
    }
    return summary("B2W", result, expected)


def check_olist():
    report = json.loads((REPORTS / "external_olist.json").read_text(encoding="utf-8"))
    actual = olist.run(OLIST, B2W, RELEASE_MODEL)
    for key in ("source_sha256", "evaluation_text_sha256", "cleaning"):
        if actual[key] != report[key]:
            raise ValueError(f"a avaliação da Olist divergiu no campo {key}")
    return summary("Olist", actual["models"]["current"], report["models"]["current"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--olist", action="store_true", help="incluir o teste externo")
    parser.add_argument(
        "--download", action="store_true", help="baixar arquivos ausentes"
    )
    args = parser.parse_args()
    try:
        if args.download:
            ensure_model(RELEASE_MODEL)
            download(B2W)
            if args.olist:
                olist.download(OLIST)
        print(check_b2w())
        if args.olist:
            print(check_olist())
    except FileNotFoundError as error:
        parser.exit(
            1, f"arquivo ausente em {error.filename}. Execute com --download.\n"
        )
    except (OSError, HTTPException, ValueError, KeyError) as error:
        parser.exit(1, f"erro ao conferir os resultados da versão publicada. {error}\n")


if __name__ == "__main__":
    main()
