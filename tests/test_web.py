"""requisições em memória para testar a demo sem abrir porta nem baixar dados."""

import io
import json

import pytest

from crivo.model import build_model
from crivo.web import MAX_BODY_BYTES, make_handler, render_page


class FakeSocket:
    def __init__(self, request):
        self.request = io.BytesIO(request)
        self.response = bytearray()

    def makefile(self, *args, **kwargs):
        return self.request

    def sendall(self, data):
        self.response.extend(data)

    def settimeout(self, timeout):
        pass


@pytest.fixture(scope="module")
def handler():
    model = build_model().fit(
        ["produto ótimo"] * 3 + ["produto péssimo"] * 3, [1] * 3 + [0] * 3
    )
    return make_handler({"model": model, "threshold": 0.8})


def request(handler, method, path, body=b"", headers=None):
    if headers is None:
        headers = [("Content-Length", str(len(body)))]
    raw = f"{method} {path} HTTP/1.0\r\n".encode()
    raw += b"".join(f"{name}: {value}\r\n".encode() for name, value in headers)
    connection = FakeSocket(raw + b"\r\n" + body)
    handler(connection, ("127.0.0.1", 12345), None)
    head, response = bytes(connection.response).split(b"\r\n\r\n", 1)
    status = int(head.split(b" ")[1])
    return status, head, response


def test_page_and_prediction(handler, capsys):
    status, head, body = request(handler, "GET", "/")
    assert status == 200
    assert b"text/html; charset=utf-8" in head
    assert "Crivo" in body.decode()
    assert b"Cache-Control: no-store" in head
    status, _, body = request(
        handler, "POST", "/predict", json.dumps({"text": "produto ótimo"}).encode()
    )
    assert status == 200
    result = json.loads(body)
    assert result["decisao"] in ("positiva", "revisar")
    assert result["termos"]
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize(
    "body", [b"{", b"[]", b"null", b"{}", b'{"text":12}', b'{"text":null}', b"\xff"]
)
def test_invalid_json_or_text_returns_400(handler, body):
    status, _, response = request(handler, "POST", "/predict", body)
    assert status == 400
    assert json.loads(response)["erro"]


@pytest.mark.parametrize("length", ["-1", "2.5", "abc", "+2", "1e5", ""])
def test_malformed_length_is_rejected(handler, length):
    status, _, _ = request(
        handler, "POST", "/predict", b"{}", [("Content-Length", length)]
    )
    assert status == 400


def test_missing_duplicated_length_and_chunked_are_rejected(handler):
    for headers in [
        [],
        [("Content-Length", "2"), ("Content-Length", "2")],
        [("Content-Length", "2"), ("Transfer-Encoding", "chunked")],
    ]:
        status, _, _ = request(handler, "POST", "/predict", b"{}", headers)
        assert status == 400


def test_oversized_body_and_huge_numeric_header_are_rejected(handler):
    for length in [str(MAX_BODY_BYTES + 1), "9" * 5000]:
        status, _, _ = request(
            handler, "POST", "/predict", b"", [("Content-Length", length)]
        )
        assert status == 413


def test_short_body_and_text_above_model_limit_are_rejected(handler):
    status, _, _ = request(
        handler, "POST", "/predict", b"{}", [("Content-Length", "20")]
    )
    assert status == 400
    status, _, body = request(
        handler, "POST", "/predict", json.dumps({"text": "a" * 10001}).encode()
    )
    assert status == 400
    assert "10 mil" in json.loads(body)["erro"]


@pytest.mark.parametrize(
    "method,path", [("GET", "/predict"), ("POST", "/"), ("GET", "/favicon.ico")]
)
def test_unknown_routes_return_404(handler, method, path):
    status, _, _ = request(handler, method, path)
    assert status == 404


def test_routes_ignore_query_strings(handler):
    assert request(handler, "GET", "/exemplos?ref=doc")[0] == 200
    assert request(handler, "GET", "/products/fone.svg?v=1")[0] == 200
    assert request(handler, "POST", "/predict?v=1", b'{"text":"produto"}')[0] == 200


def test_excessive_json_nesting_returns_400(handler):
    status, _, _ = request(handler, "POST", "/predict", b"[" * 6000 + b"]" * 6000)
    assert status == 400


def test_empty_vocabulary_omits_score(handler):
    status, _, response = request(
        handler, "POST", "/predict", json.dumps({"text": "😍😍😍"}).encode()
    )
    assert status == 200
    result = json.loads(response)
    assert result["motivo"] == "sem_vocabulario"
    assert result["score"] is None
    assert result["termos"] == []


def test_packaged_scripts_and_fonts(handler):
    from crivo.web import ASSETS

    for url, mime in ASSETS.items():
        status, headers, response = request(handler, "GET", url)
        assert status == 200
        assert mime.encode() in headers
        assert b"script-src 'self'" in headers
        assert b"unsafe-inline" not in headers
        assert response
        if url.endswith(".woff2"):
            assert response.startswith(b"wOF2")
        if url.endswith(".svg"):
            from xml.etree import ElementTree

            assert ElementTree.fromstring(response).tag.endswith("}svg")


def test_body_limit_is_inclusive_and_length_allows_leading_zeroes(handler):
    body = b'{"text":"produto"}'
    padded = body + b" " * (MAX_BODY_BYTES - len(body))
    status, _, _ = request(handler, "POST", "/predict", padded)
    assert status == 200
    status, _, _ = request(
        handler, "POST", "/predict", body, [("Content-Length", "000" + str(len(body)))]
    )
    assert status == 200


@pytest.mark.parametrize("page", ["/", "/exemplos", "/resultados"])
def test_views_include_sources_and_identify_local_models(handler, page):
    status, _, response = request(handler, "GET", page)
    assert status == 200
    html = response.decode()
    assert f'data-view="{page}"' in html
    assert "Você está usando um modelo local" in html
    assert "@@" not in html
    for row, product in (
        (14, 29302228),
        (79, 27818579),
        (345, 14738991),
        (3502, 27564039),
        (4875, 28609570),
        (54628, 24630914),
    ):
        assert f"Registro {row} · Produto {product}" in html
    assert "4639429ec698d7821fc99a0bc665fa213d9fcd5a/B2W-Reviews01.csv" in html
    assert "CC BY-NC-SA 4.0" in html


def test_published_page_keeps_notice_in_footer_only():
    html = render_page(published=True)
    before, footer = html.split("<footer")
    assert "Simulação local" not in html
    assert "Modelo local" not in html
    assert "Nada será publicado." not in before
    assert 'id="guide">Nada será publicado.</p>' in footer.split("</footer>")[0]
    assert "Decisões da versão" not in html
    assert "Modelo " not in footer.split("</footer>")[0]


def test_demo_summary_matches_published_reports():
    from importlib.resources import files
    from pathlib import Path

    from crivo.artifacts import MODEL_SHA256, VERSION

    reports = Path(__file__).parents[1] / "reports"
    summary = json.loads(files("crivo").joinpath("results.json").read_text())
    m = json.loads((reports / "metrics.json").read_text())
    olist = json.loads((reports / "external_olist.json").read_text())["models"][
        "current"
    ]
    assert summary["version"] == VERSION
    assert m["model_sha256"] == olist["model_sha256"] == MODEL_SHA256
    for key, report in [("b2w", m["test"]), ("olist", olist)]:
        matrix = report["forced"]["confusion_matrix_negative_positive"]
        assert summary[key]["rows"] == sum(map(sum, matrix))
        assert summary[key]["forced_errors"] == matrix[0][1] + matrix[1][0]
        for name in ("accepted", "errors", "positive_coverage", "negative_coverage"):
            assert summary[key][name] == report["policy"][name]
    eligible = [
        row
        for row in summary["validation"]
        if row["accepted"] >= 100 and row["wilson_upper_95"] <= summary["target"]
    ]
    choice = max(eligible, key=lambda row: row["accepted"])
    assert (
        choice["threshold"]
        == summary["threshold"]
        == m["validation_policy"]["threshold"]
    )
    assert choice["errors"] == m["validation_policy"]["errors"]


def test_shared_stylesheet_is_served(handler):
    status, headers, response = request(handler, "GET", "/style.css")
    assert status == 200
    assert b"text/css; charset=utf-8" in headers
    assert b"style-src 'self'" in headers
    assert b".shell" in response
