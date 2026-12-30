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


def check_shop(page):
    field = page.get_by_role("textbox", name="Seu comentário")
    expect(field).to_be_visible()
    expect(page).to_have_title("Crivo · Análise de sentimentos em português")
    expect(page.locator("header p")).to_have_text("Análise de sentimentos em português")
    expect(page.locator("#submit")).to_have_accessible_name("Enviar e ver análise")
    expect(page.locator("footer #guide")).to_have_text("Nada será publicado.")
    expect(field).to_have_accessible_description("Nada será publicado. 86 / 10.000")
    expect(page.locator("#result")).to_be_hidden()
    page.keyboard.press("Tab")
    expect(page.get_by_text("Pular para o conteúdo")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_be_focused()
    assert page.evaluate("history.state") == {"key": "fone"}
    for trigger, dialog in [("#help", "#about"), ("#zoom", "#lightbox")]:
        page.locator(trigger).click()
        expect(page.locator(dialog)).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator(trigger)).to_be_focused()

    three = page.get_by_role("radio", name="3 estrelas, regular")
    expect(three).to_be_checked()
    three.press("ArrowRight")
    expect(page.locator("#rating-name")).to_have_text("Boa")
    field.fill("rascunho")
    page.locator('[data-item="tenis"]').click()
    expect(page.locator("#rating-name")).to_have_text("Excelente")
    expect(page.locator("#heading")).to_have_text("O tênis calçou bem?")
    expect(field).to_have_value(page.locator("#tenis blockquote").text_content())
    page.locator('[data-item="fone"]').click()
    expect(field).to_have_value("rascunho")
    expect(page.locator("#rating-name")).to_have_text("Boa")
    page.locator("#clear").click()
    expect(field).to_be_focused()
    expect(page.locator("#submit")).to_be_disabled()
    expect(page.locator("#rating-name")).to_have_text("Boa")
    page.locator('[data-item="tenis"]').click()
    expect(page.locator("#clear")).to_have_text("Limpar exemplo")
    page.locator('[data-item="fone"]').click()
    expect(field).to_have_value("")
    page.get_by_role("button", name="Desfazer").click()
    expect(field).to_have_value("rascunho")
    page.get_by_role("button", name="Retirar nota").press("Enter")
    expect(page.get_by_role("radio", name="4 estrelas, boa")).to_be_focused()
    expect(page.locator("#rating-name")).to_have_text("Sem nota")
    expect(field).to_have_value("rascunho")
    page.locator("#clear").click()
    for _ in range(3):
        page.locator("#smile").click()
        page.get_by_role("button", name="Amei", exact=True).click()
    expect(field).to_have_value("😍😍😍")
    expect(page.locator("#count")).to_have_text("3 / 10.000")
    page.locator("#submit").click()
    expect(page.locator("#reason")).to_contain_text("nenhum termo")
    expect(page.locator("#meter")).to_be_hidden()
    expect(page.locator("#evidence")).to_be_hidden()
    page.locator("#edit").click()
    field.fill("a" * 10001)
    expect(page.locator("#error")).to_be_visible()
    field.fill("😍" * 8190)
    expect(page.locator("#error")).to_contain_text("32 KiB")
    expect(page.locator("#submit")).to_be_disabled()
    field.fill("😍" * 8189)
    expect(page.locator("#submit")).to_be_enabled()
    page.get_by_role("radio", name="1 estrela, péssima").check()
    field.fill("produto ótimo")
    with page.expect_request("**/predict") as req:
        field.press("Control+Enter")
    assert req.value.post_data_json == {"text": "produto ótimo"}
    expect(page.locator("#decision")).to_have_text("Avaliação positiva")
    expect(page.locator("#conflict")).to_contain_text("1 estrela")
    page.get_by_role("button", name="ótimo", exact=True).click()
    expect(page.locator("#review-copy mark")).to_have_text("ótimo")
    expect(page.locator("#term-hint")).to_contain_text("“otimo”")
    page.locator("#edit").click()
    expect(field).to_be_focused()
    expect(field).to_have_value("produto ótimo")
    field.fill("rascunho")

    page.locator("nav a[href='/exemplos']").click()
    page.get_by_role("button", name="Nota 3").click()
    expect(page.locator("article:visible")).to_have_count(2)
    expect(page.get_by_role("img", name="3 de 5 estrelas")).to_have_count(2)
    page.get_by_role("button", name="Analisar opinião mista").click()
    expect(page.locator("#review-copy")).to_have_text(
        "O produto é bom, mas um dos espelhos veio quebrado"
    )
    page.locator("nav a[href='/']").click()
    expect(field).to_have_value("rascunho")
    page.get_by_role("link", name="Exemplos").click()
    expect(page.locator("article:visible")).to_have_count(2)
    page.go_back()
    expect(field).to_have_value("rascunho")
    page.get_by_role("link", name="Dados e fontes").click()
    expect(page.locator("#sources summary")).to_be_focused()
    expect(page.locator("#sources ul")).to_be_visible()
    page.go_back()
    expect(field).to_have_value("rascunho")


def check_history(page):
    # o mesmo produto pode ter um rascunho e um exemplo independentes
    field = page.locator("#text")
    field.fill("rascunho pessoal")
    rating = page.get_by_role("radio", name="4 estrelas, boa")
    rating.check()
    requests = []

    def capture(request):
        if request.method == "POST":
            requests.append(request.url)

    page.on("request", capture)
    page.get_by_role("link", name="Exemplos").click()
    expect(page).to_have_title("Exemplos · Crivo")
    page.get_by_role("button", name="Nota 3").click()
    trigger = page.get_by_role("button", name="Analisar fone sem fio Onda")
    trigger.press("Enter")
    sample = page.locator("#fone blockquote").text_content()
    expect(page.locator("#review-copy")).to_have_text(sample)
    sent = len(requests)
    page.go_back()
    expect(trigger).to_be_focused()
    page.go_back()
    expect(field).to_have_value("rascunho pessoal")
    expect(rating).to_be_checked()
    assert page.evaluate("history.state") == {"key": "fone"}
    page.go_forward()
    page.go_forward()
    expect(page.locator("#decision")).to_be_focused()
    expect(page.locator("#review-copy")).to_have_text(sample)
    assert len(requests) == sent
    page.remove_listener("request", capture)
    page.get_by_role("link", name="Avaliar compra").click()
    expect(field).to_have_value("rascunho pessoal")
    expect(page).to_have_title("Crivo · Análise de sentimentos em português")


def check_guide(page, axe=None):
    field = page.locator("#text")
    field.fill("rascunho antes do teste")
    sample = page.locator("#tenis blockquote").text_content()
    posts = []

    def capture(request):
        if request.method == "POST":
            posts.append(request.post_data_json)

    page.on("request", capture)
    page.get_by_role("button", name="Como funciona").press("Enter")
    dialog = page.get_by_role("dialog", name="Como funciona")
    expect(dialog).to_contain_text("TF-IDF")
    expect(dialog).to_contain_text("regressão logística")
    audit(page, axe)
    dialog.get_by_role("button", name="Testar com o tênis").press("Enter")
    expect(dialog).to_be_hidden()
    expect(page.locator("#decision")).to_be_focused()
    expect(page.locator("#analysis-label")).to_have_text("Análise do modelo")
    expect(page.locator("#review-copy")).to_have_text(sample)
    expect(page.locator("#stars-copy")).to_have_accessible_name("5 de 5 estrelas")
    expect(page.locator("#conflict")).to_be_hidden()
    score = page.locator("#score").text_content()
    assert score
    page.keyboard.press("Tab")
    change = page.get_by_role("button", name="Trocar para 1 estrela")
    expect(change).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#same-comment")).to_be_visible()
    expect(page.locator("#review-copy")).to_have_text(sample)
    expect(page.locator("#stars-copy")).to_have_accessible_name("1 de 5 estrelas")
    expect(page.locator("#conflict")).to_contain_text("1 estrela")
    expect(page.locator("#before-rating")).to_have_text("5 estrelas")
    expect(page.locator("#after-rating")).to_have_text("1 estrela")
    for version in ("before", "after"):
        expect(page.locator(f"#{version}-decision")).to_have_text(
            f"Positiva · Score {score}"
        )
    expect(change).to_be_hidden()
    audit(page, axe)
    page.go_back()
    expect(field).to_have_value("rascunho antes do teste")
    page.go_forward()
    expect(page.locator("#same-comment")).to_be_visible()
    page.get_by_role("link", name="Avaliar compra").click()
    expect(field).to_have_value("rascunho antes do teste")
    page.remove_listener("request", capture)
    assert posts == (
        [] if page.locator("#offline-model").count() else [{"text": sample}] * 2
    )


def check_comparison(page, axe=None):
    field = page.locator("#text")
    submit = page.locator("#submit")
    edit = page.locator("#edit")
    summary = page.locator("#comparison summary")
    field.fill("produto ótimo")
    page.get_by_role("radio", name="5 estrelas, excelente").check()
    submit.click()
    expect(page.locator("#decision")).to_have_text("Avaliação positiva")
    expect(summary).to_be_hidden()
    edit.click()
    field.fill("produto péssimo")
    submit.click()
    summary.press("Enter")
    expect(page.locator("#before-decision")).to_contain_text("Positiva")
    expect(page.locator("#after-decision")).to_contain_text("Negativa")
    expect(page.locator("#before-text")).to_have_text("produto ótimo")
    expect(page.locator("#after-text")).to_have_text("produto péssimo")
    expect(page.locator("#same-comment")).to_be_hidden()
    audit(page, axe)
    edit.click()
    page.get_by_role("radio", name="1 estrela, péssima").check()
    submit.click()
    expect(page.locator("#same-comment")).to_be_visible()
    expect(page.locator("#before-rating")).to_have_text("5 estrelas")
    expect(page.locator("#after-rating")).to_have_text("1 estrela")
    before = page.locator("#before-decision").text_content()
    expect(page.locator("#after-decision")).to_have_text(before)
    page.locator('[data-item="tenis"]').click()
    page.locator('[data-item="fone"]').click()
    field.fill("😍😍😍")
    submit.click()
    summary.click()
    expect(page.locator("#before-text")).to_have_text("produto péssimo")
    expect(page.locator("#after-decision")).to_have_text("Revisão · Sem score")
    page.locator("#new-review").click()
    field.fill("produto ótimo")
    submit.click()
    expect(page.locator("#decision")).to_have_text("Avaliação positiva")
    expect(summary).to_be_hidden()
    expect(page.locator("#before-text")).to_be_empty()


def check_requests(page):
    field = page.get_by_role("textbox", name="Seu comentário")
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
        expect(page.locator("#submit")).to_have_accessible_name("Enviar e ver análise")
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


def check_layout(page, url, axe):
    for width in (320, 1366):
        page.set_viewport_size({"width": width, "height": 768})
        for path in ("/", "/exemplos"):
            page.goto(url + path)
            expect(page.locator("nav a[aria-current]")).to_have_attribute("href", path)
            audit(page, axe)
            if path == "/":
                expect(page.locator("#form")).to_be_visible()
                for product in ("tenis", "mochila", "fone"):
                    page.locator(f'[data-item="{product}"]').click()
                    page.locator("#product-photo").evaluate("img => img.decode()")
                    assert page.locator("#text").evaluate(
                        "el => el.scrollHeight <= el.clientHeight + 2"
                    ), (width, product)
                page.locator("#text").fill("produto ótimo")
                page.locator("#submit").click()
                expect(page.locator("#decision")).to_be_visible()
                audit(page, axe)
                page.locator("#edit").click()
            for scale in (100, 200):
                page.evaluate("n=>document.documentElement.style.fontSize=n+'%'", scale)
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), (width, scale, path)
                if path == "/":
                    page.locator("#help").click()
                    assert page.locator("#about").evaluate(
                        "dialog => dialog.scrollWidth <= dialog.clientWidth"
                    ), (width, scale)
                    assert page.locator("#about-title").evaluate(
                        "el => el.offsetHeight <= 2 * parseFloat(getComputedStyle(el).lineHeight) + 1"
                    ), (width, scale)
                    page.keyboard.press("Escape")
                    assert page.evaluate("""() => {
                        const star = document.querySelector(".stars svg").getBoundingClientRect();
                        const clear = document.querySelector("#unrate").getBoundingClientRect();
                        const card = document.querySelector(".card").getBoundingClientRect();
                        const next = document.querySelector(".field-head").getBoundingClientRect();
                        const nav = document.querySelector("nav").getBoundingClientRect();
                        const photo = document.querySelector(".photo").getBoundingClientRect();
                        return star.bottom < next.top && nav.bottom < photo.top
                            && clear.right <= card.right && clear.bottom < next.top;
                    }"""), (width, scale)
                    page.locator("#text").fill(
                        page.locator("#tenis blockquote").text_content()
                    )
                    page.locator("#submit").click()
                    expect(page.locator("#decision")).to_be_focused()
                    expect(page.locator("#decision")).to_be_in_viewport()
                    page.locator("#edit").click()


def check_portable(page, texts, labels):
    # a release usa o vetorizador original do scikit-learn
    vectorizer = TfidfVectorizer(
        strip_accents="unicode", sublinear_tf=True, ngram_range=(1, 3)
    )
    model = build_model().set_params(tfidf=vectorizer).fit(texts, labels)
    bundle = {"model": model, "threshold": 0.81}
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    html = export_page(bundle)
    page.set_content(html)
    expect(page.locator("#submit")).to_be_visible()
    assert page.locator("#product-photo").evaluate("img => img.naturalWidth > 0")
    page.locator("#text").fill("😍" * 8190)
    expect(page.locator("#error")).to_contain_text("32 KiB")
    expect(page.locator("#submit")).to_be_disabled()
    page.locator("#text").fill("produto ótimo")
    page.locator("#submit").click()
    expect(page.locator("#decision")).to_have_text("Avaliação positiva")
    for text in ("ótimo produto", "produto péssimo", "produto", "😍😍😍"):
        expected = predict(bundle, text)
        result = page.evaluate("text => predictOffline(text)", text)
        if result["score"] is not None:
            result["score"] = round(result["score"], 4)
        assert result == expected
    expect(page.locator("nav a")).to_have_text(["Avaliar compra", "Exemplos"])
    page.get_by_role("link", name="Exemplos").click()
    page.get_by_role("button", name="Analisar emojis").click()
    expect(page.locator("#reason")).to_contain_text("nenhum termo")
    assert not requests

    # o Pages serve uma única página em um subdiretório, inclusive após recarregar
    site = "https://example.test/crivo/"
    page.route(site, lambda route: route.fulfill(content_type="text/html", body=html))
    page.goto(site + "#/resultados")
    expect(page).to_have_url(site + "#/")
    expect(page.locator("#form")).to_be_visible()
    page.get_by_role("link", name="Exemplos").click()
    expect(page).to_have_url(site + "#/exemplos")
    page.reload()
    expect(page.locator("#samples")).to_be_visible()
    page.get_by_role("link", name="Avaliar compra").click()
    check_history(page)
    check_guide(page)
    check_comparison(page)
    assert requests == [site, site]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--axe", type=Path, help="caminho de axe.min.js")
    args = parser.parse_args()
    axe = args.axe.read_text(encoding="utf-8") if args.axe else None
    texts = ["produto ótimo", "adorei", "produto péssimo", "detestei"] * 6
    labels = [1, 1, 0, 0] * 6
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
                url = f"http://127.0.0.1:{server.server_port}"
                page.goto(url)
                check_shop(page)
                check_history(page)
                check_guide(page, axe)
                check_requests(page)
                page.goto(url)
                check_comparison(page, axe)
                check_layout(page, url, axe)
                portable = browser.new_page(offline=True, locale="pt-BR")
                portable.on("pageerror", lambda error: errors.append(str(error)))
                check_portable(portable, texts, labels)
                assert not errors, errors
        finally:
            server.shutdown()
    print("fluxos, teclado e ampliação conferidos no Chromium")


if __name__ == "__main__":
    main()
