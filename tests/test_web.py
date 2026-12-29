"""requisições em memória para testar a demo sem abrir porta nem baixar dados."""

import errno
import io
import json
from unittest.mock import MagicMock

import pytest

from crivo import web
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


@pytest.mark.parametrize("page", ["/", "/exemplos"])
def test_views_include_sources_and_only_two_destinations(handler, page):
    status, _, response = request(handler, "GET", page)
    assert status == 200
    html = response.decode()
    assert f'data-view="{page}"' in html
    assert html.count("data-view=") == 2
    assert 'id="metrics"' not in html
    assert 'href="/resultados"' not in html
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


def test_page_keeps_notice_in_footer_only():
    html = render_page()
    before, footer = html.split("<footer")
    assert "Simulação local" not in html
    assert "Modelo local" not in html
    assert "Nada será publicado." not in before
    assert 'id="guide">Nada será publicado.</p>' in footer.split("</footer>")[0]
    assert "Decisões da versão" not in html
    assert "Modelo " not in footer.split("</footer>")[0]


def test_legacy_link_returns_to_review(handler):
    status, headers, _ = request(handler, "GET", "/resultados")
    assert status == 302
    assert b"Location: /\r\n" in headers


@pytest.mark.parametrize("path", ["/results.js", "/results.json", "/reports.css"])
def test_aggregate_results_are_not_served(handler, path):
    assert request(handler, "GET", path)[0] == 404


def test_shared_stylesheet_is_served(handler):
    status, headers, response = request(handler, "GET", "/style.css")
    assert status == 200
    assert b"text/css; charset=utf-8" in headers
    assert b"style-src 'self'" in headers
    assert b".shell" in response


def test_busy_port_suggests_dynamic_port(monkeypatch):
    server = MagicMock(side_effect=OSError(errno.EADDRINUSE, "Address already in use"))
    monkeypatch.setattr(web, "ThreadingHTTPServer", server)
    with pytest.raises(ValueError, match="8000.*--port 0"):
        web.serve({}, 8000)


def test_dynamic_port_announced_before_serving(monkeypatch):
    output = io.BytesIO()
    stream = io.TextIOWrapper(output, encoding="utf-8")
    monkeypatch.setattr("sys.stdout", stream)
    server = MagicMock()
    server.server_port = 43210
    monkeypatch.setattr(web, "ThreadingHTTPServer", lambda address, handler: server)

    def check_address():
        assert b"http://127.0.0.1:43210" in output.getvalue()

    server.serve_forever.side_effect = check_address
    web.serve({}, 0)
    server.serve_forever.assert_called_once_with()
