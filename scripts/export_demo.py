"""exporta um HTML autônomo com os pesos da release verificada."""

import base64
import json
import sys
import unicodedata
from html import escape
from pathlib import Path

from crivo.artifacts import RELEASE_MODEL, VERSION, ensure_model
from crivo.train import load_bundle
from crivo.web import ASSETS, render_page

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src/crivo"
POLICY = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "img-src data:; font-src data:; form-action 'none'; base-uri 'none'"
)


def parameters(bundle):
    model = bundle["model"]
    tfidf = model["tfidf"]
    classifier = model["classifier"]
    # strip_accents="unicode" remove apenas marcas com classe de combinação não nula
    combining = "".join(
        chr(i) for i in range(sys.maxunicode + 1) if unicodedata.combining(chr(i))
    )
    data = {
        "threshold": bundle["threshold"],
        "names": tfidf.get_feature_names_out().tolist(),
        "maxGram": tfidf.ngram_range[1],
        "idf": tfidf.idf_.tolist(),
        "weights": classifier.coef_[0].tolist(),
        "intercept": float(classifier.intercept_[0]),
        "combining": combining,
    }
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )


def data_uri(path, mime):
    encoded = base64.b64encode((SRC / path).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def export_page(bundle):
    html = render_page(published=True)
    css = (SRC / "style.css").read_text(encoding="utf-8")
    licenses = [ROOT / "LICENSE"]
    for font in ("newsreader", "public-sans"):
        path = f"fonts/{font}.woff2"
        css = css.replace("/" + path, data_uri(path, "font/woff2"))
        licenses.append(SRC / f"fonts/{font}-LICENSE.txt")
    notices = "\n".join(p.read_text(encoding="utf-8") for p in licenses)
    html = (
        html.replace(
            '<meta charset="utf-8">',
            f'<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{POLICY}">',
        )
        .replace("/mark.svg", data_uri("mark.svg", "image/svg+xml"))
        .replace('<link rel="stylesheet" href="/style.css">', f"<style>{css}</style>")
        .replace(f"Modelo {VERSION}", f"Modelo {VERSION} · Offline")
    )
    for url, mime in ASSETS.items():
        if mime == "image/webp":
            html = html.replace(url, data_uri(url[1:], mime))
    scripts = [
        Path(__file__).with_name("portable.js"),
        SRC / "results.js",
        SRC / "receipt.js",
        SRC / "app.js",
    ]
    for script in scripts[1:]:
        html = html.replace(f'<script src="/{script.name}" defer></script>', "")
    javascript = "\n".join(p.read_text(encoding="utf-8") for p in scripts)
    return html.replace(
        "</body>",
        f"<pre hidden>{escape(notices)}</pre>\n"
        f'<script type="application/json" id="offline-model">{parameters(bundle)}</script>\n'
        f"<script>{javascript}</script>\n</body>",
    )


if __name__ == "__main__":
    bundle = load_bundle(ensure_model(ROOT / RELEASE_MODEL))
    path = ROOT / "artifacts/crivo.html"
    path.write_text(export_page(bundle), encoding="utf-8")
    print(f"Abra {path} no navegador.")
