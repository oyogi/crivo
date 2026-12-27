"""compara a demonstração portátil com o modelo publicado, sem registrar textos."""

import argparse
import shutil
from pathlib import Path

import numpy as np
from evaluate_olist import CSV_NAME, load_external
from evaluate_olist import SOURCE_SHA256 as OLIST_SHA256
from playwright.sync_api import sync_playwright

from crivo.artifacts import MODEL_SHA256, RELEASE_MODEL
from crivo.data import SOURCE_SHA256, partition, prepare, sha256
from crivo.model import score_texts
from crivo.train import load_bundle

B2W = Path("data/B2W-Reviews01.csv")
OLIST = Path("data") / CSV_NAME


def compare(page, bundle, name, texts):
    probabilities, known = score_texts(bundle["model"], texts)
    scores = np.maximum(probabilities, 1 - probabilities)
    accepted = known & (scores >= bundle["threshold"])
    decisions = np.where(accepted, (probabilities >= 0.5).astype(int), -1)
    predict_js = """texts => texts.map(text => {
        const result = predictOffline(text);
        return [
            ({negativa: 0, positiva: 1, revisar: -1})[result.decisao],
            result.score === null ? null : Number(result.score.toFixed(4))
        ];
    })"""
    for start in range(0, len(texts), 512):
        batch = page.evaluate(predict_js, texts[start : start + 512])
        for i, (decision, value) in enumerate(batch, start):
            expected = round(float(scores[i]), 4) if known[i] else None
            if decisions[i] != decision or value != expected:
                raise ValueError(f"{name} divergiu na posição {i}")
    print(f"{name} · {len(texts)} decisões e scores conferidos")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, default=Path("artifacts/crivo.html"))
    parser.add_argument("--olist", action="store_true", help="incluir o CSV da Olist")
    args = parser.parse_args()
    if sha256(RELEASE_MODEL) != MODEL_SHA256 or sha256(B2W) != SOURCE_SHA256:
        parser.error("confira o modelo da release e o CSV da B2W")
    if args.olist and sha256(OLIST) != OLIST_SHA256:
        parser.error("confira o CSV da Olist")

    bundle = load_bundle(RELEASE_MODEL)
    parts = partition(prepare(B2W)[0])
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as p, p.chromium.launch(executable_path=chrome) as browser:
        page = browser.new_page(offline=True, locale="pt-BR")
        page.set_content(args.html.read_text(encoding="utf-8"))
        for key, name in [("validation", "Validação B2W"), ("test", "Teste B2W")]:
            compare(page, bundle, name, [r.text for r in parts[key]])
        if args.olist:
            compare(page, bundle, "Olist", load_external(OLIST, B2W)[0])


if __name__ == "__main__":
    main()
