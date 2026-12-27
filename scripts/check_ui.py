"""verifica os fluxos reais no Chromium com dados sintéticos e sem downloads."""

import argparse
import shutil
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from export_demo import export_page
from playwright.sync_api import expect, sync_playwright
from sklearn.feature_extraction.text import TfidfVectorizer

from crivo.model import build_model, predict
from crivo.web import make_handler


def audit(page, axe):
    page.evaluate("document.fonts.ready")
    if axe:
        if not page.evaluate("Boolean(window.axe)"):
            page.evaluate(axe)
        violations = page.evaluate(
            """async () => (await axe.run(document, {
                runOnly: {type: 'tag', values: [
                    'wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'
                ]}
            })).violations.map(v => [v.id, v.nodes.map(n => n.target)])"""
        )
        assert not violations, violations


def check(page, url, axe):
    page.goto(url)
    field = page.get_by_role("textbox", name="Texto da avaliação")
    expect(page.locator("#decision")).to_be_visible()
    page.keyboard.press("Tab")
    expect(page.get_by_text("Pular para o conteúdo")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_be_focused()
    page.get_by_role("button", name="Emojis", exact=True).click()
    expect(page.locator("#reason")).to_contain_text("nenhum termo")
    expect(page.locator("#count")).to_have_text("3 / 10.000")
    expect(page.locator("#meter")).to_be_hidden()
    expect(page.locator("#evidence")).to_be_hidden()
    page.locator("#clear").click()
    expect(field).to_be_focused()
    expect(page.locator("#submit")).to_be_disabled()
    field.fill("a" * 10001)
    expect(page.locator("#error")).to_be_visible()
    field.fill("produto ótimo")
    field.press("Control+Enter")
    expect(page.locator("#decision")).to_have_text("Avaliação positiva")
    expect(page.locator("#terms")).to_contain_text("otimo")
    page.locator("nav a[href='/exemplos']").click()
    page.get_by_role("button", name="Nota 3").click()
    expect(page.locator("article:visible")).to_have_count(1)
    page.get_by_role("button", name="Analisar opinião mista").click()
    expect(field).to_have_value("O produto é bom, mas um dos espelhos veio quebrado")
    field.fill("rascunho")
    page.locator("nav a[href='/resultados']").click()
    page.locator("#slider").press("ArrowLeft")
    expect(page.locator("#setting")).to_have_text("0,80")
    expect(page.locator("#target-status")).to_contain_text("Fora da meta")
    page.locator("#reset").click()
    expect(page.locator("#setting")).to_have_text("0,81")
    page.go_back()
    expect(field).to_have_value("rascunho")
    pending = []
    page.route("**/predict", pending.append)
    for action in ("editar", "cancelar"):
        field.press("Control+Enter")
        expect(page.locator("#form")).to_have_attribute("aria-busy", "true")
        if action == "editar":
            field.fill("outro texto")
        else:
            field.press("Escape")
            expect(page.locator("#announcement")).to_have_text("Análise cancelada.")
        expect(page.locator("#form")).to_have_attribute("aria-busy", "false")
        expect(page.locator("#result")).to_be_hidden()
    for route in pending:
        route.abort()
    page.unroute("**/predict")
    # o termo vindo da API deve permanecer texto literal
    page.route(
        "**/predict",
        lambda route: route.fulfill(
            json={
                "decisao": "revisar",
                "motivo": "score_baixo",
                "score": 0.809963,
                "limiar": 0.81,
                "termos": [
                    {"termo": "<b>termo</b>", "peso": 0.5, "direcao": "positiva"}
                ],
            }
        ),
    )
    field.press("Control+Enter")
    expect(page.locator("#score")).to_have_text("< 0,81")
    expect(page.locator("#terms th")).to_have_text("<b>termo</b>")
    expect(page.locator("#terms b")).to_have_count(0)
    page.unroute("**/predict")
    for width in (320, 1366):
        page.set_viewport_size({"width": width, "height": 768})
        for path in ("/", "/exemplos", "/resultados"):
            page.goto(url + path)
            expect(page.locator("nav a[aria-current]")).to_have_attribute("href", path)
            if path == "/":
                expect(page.locator("#decision")).to_be_visible()
            audit(page, axe)
            for scale in (100, 200):
                page.evaluate("n=>document.documentElement.style.fontSize=n+'%'", scale)
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), (width, scale, path)


def check_portable(page, texts, labels):
    # a release usa o vetorizador original do scikit-learn
    vectorizer = TfidfVectorizer(
        strip_accents="unicode", sublinear_tf=True, ngram_range=(1, 3)
    )
    model = build_model().set_params(tfidf=vectorizer).fit(texts, labels)
    bundle = {"model": model, "threshold": 0.81}
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.set_content(export_page(bundle))
    expect(page.locator("#decision")).to_be_visible()
    for text in ("ótimo produto", "produto péssimo", "produto", "😍😍😍"):
        expected = predict(bundle, text)
        result = page.evaluate("text => predictOffline(text)", text)
        if result["score"] is not None:
            result["score"] = round(result["score"], 4)
        assert result == expected
    page.get_by_role("link", name="Resultados").click()
    expect(page.locator("#slider")).to_be_visible()
    page.get_by_role("link", name="Exemplos").click()
    page.get_by_role("button", name="Analisar emojis").click()
    expect(page.locator("#reason")).to_contain_text("nenhum termo")
    assert not requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--axe", type=Path, help="caminho de axe.min.js")
    args = parser.parse_args()
    axe = args.axe.read_text(encoding="utf-8") if args.axe else None
    texts = ["produto ótimo"] * 6 + ["produto péssimo"] * 6
    labels = [1] * 6 + [0] * 6
    model = build_model().fit(texts, labels)
    handler = make_handler({"model": model, "threshold": 0.81})
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), handler) as server,
        sync_playwright() as p,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            chrome = shutil.which("google-chrome") or shutil.which("chromium")
            with p.chromium.launch(executable_path=chrome) as browser:
                page = browser.new_page(locale="pt-BR")
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                check(page, f"http://127.0.0.1:{server.server_port}", axe)
                portable = browser.new_page(offline=True, locale="pt-BR")
                portable.on("pageerror", lambda error: errors.append(str(error)))
                check_portable(portable, texts, labels)
                assert not errors, errors
        finally:
            server.shutdown()
    print("fluxos, teclado e ampliação conferidos no Chromium")


if __name__ == "__main__":
    main()
