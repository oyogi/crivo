"""demo local sem dependências extras, persistência ou logs dos textos."""

import errno
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files

from .model import MAX_TEXT_CHARS, predict

MAX_BODY_BYTES = 32 * 1024
PAGES = ("/", "/exemplos")
STYLES = ("style.css", "checkout.css", "receipt.css", "examples.css")
SCRIPTS = ("receipt.js", "app.js")
PRODUCTS = ("fone", "tenis", "mochila", "pacote")
ASSETS = {
    **{f"/{name}": "text/css; charset=utf-8" for name in STYLES},
    **{f"/{name}": "text/javascript; charset=utf-8" for name in SCRIPTS},
    **{f"/products/{name}.svg": "image/svg+xml" for name in PRODUCTS},
    "/fonts/newsreader.woff2": "font/woff2",
    "/fonts/public-sans.woff2": "font/woff2",
    "/mark.svg": "image/svg+xml",
}


def render_page(*, inline_head: str | None = None) -> str:
    def read(filename):
        return files("crivo").joinpath(filename).read_text(encoding="utf-8")

    head = inline_head
    if head is None:
        head = "\n    ".join(
            [f'<link rel="stylesheet" href="/{name}">' for name in STYLES]
            + [f'<script src="/{name}" defer></script>' for name in SCRIPTS]
        )
    return (
        read("demo.html")
        .replace("@@head@@", head)
        .replace("@@max_bytes@@", str(MAX_BODY_BYTES))
        .replace("@@max_chars@@", str(MAX_TEXT_CHARS))
        .replace("@@wordmark@@", read("wordmark.svg"))
        .replace("@@stamp@@", read("stamp.svg"))
        .replace("@@examples@@", read("examples.html"))
        .replace("@@receipt@@", read("receipt.html"))
    )


def make_handler(bundle: dict):
    page = render_page().encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # o texto enviado e o caminho da requisição não vão para logs
            pass

        def respond(self, status: int, body: bytes, content_type: str):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; "
                "script-src 'self'; style-src 'self'; object-src 'none'; "
                "base-uri 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def json_response(self, status: int, value: dict):
            body = json.dumps(value, ensure_ascii=False, allow_nan=False).encode(
                "utf-8"
            )
            self.respond(status, body, "application/json; charset=utf-8")

        def do_GET(self):
            path = self.path.partition("?")[0]
            if path in PAGES:
                self.respond(200, page, "text/html; charset=utf-8")
            elif path == "/resultados":
                self.send_response(302)
                self.send_header("Location", "/")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path in ASSETS:
                asset = files("crivo").joinpath(path[1:])
                self.respond(200, asset.read_bytes(), ASSETS[path])
            else:
                self.json_response(404, {"erro": "rota não encontrada"})

        def do_POST(self):
            if self.path.partition("?")[0] != "/predict":
                self.json_response(404, {"erro": "rota não encontrada"})
                return
            lengths = self.headers.get_all("Content-Length", [])
            if (
                self.headers.get("Transfer-Encoding")
                or len(lengths) != 1
                or not lengths[0].isascii()
                or not lengths[0].isdigit()
            ):
                self.json_response(400, {"erro": "content-length ausente ou inválido"})
                return
            # comparar pelo tamanho evita converter inteiros gigantes enviados no cabeçalho
            significant = lengths[0].lstrip("0") or "0"
            if len(significant) > 5 or int(significant) > MAX_BODY_BYTES:
                self.json_response(413, {"erro": "o corpo deve ter até 32 kib"})
                return
            length = int(significant)
            try:
                self.connection.settimeout(3)
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError("corpo incompleto")
                payload = json.loads(raw.decode("utf-8"))
                if not isinstance(payload, dict) or not isinstance(
                    payload.get("text"), str
                ):
                    raise ValueError(
                        "envie um objeto json com o campo text em formato de texto"
                    )
                result = predict(bundle, payload["text"])
            except (RecursionError, json.JSONDecodeError, UnicodeError):
                self.json_response(
                    400, {"erro": "envie um objeto json válido em utf-8"}
                )
                return
            except (TimeoutError, ValueError) as error:
                self.json_response(400, {"erro": str(error)})
                return
            self.json_response(200, result)

    return Handler


def serve(bundle: dict, port: int = 8000):
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(bundle))
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        raise ValueError(
            f"a porta {port} já está em uso. Use --port 0 para escolher uma porta livre."
        ) from error
    with server:
        print(
            f"demo em http://127.0.0.1:{server.server_port} (Ctrl+C para sair)",
            flush=True,
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\ndemo encerrada")
