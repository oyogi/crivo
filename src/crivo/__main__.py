"""comandos para reproduzir o experimento e testar o artefato local."""

import argparse
import json
from collections.abc import Iterator
from http.client import HTTPException
from pathlib import Path
from urllib.error import URLError

from .artifacts import RELEASE_MODEL, default_model, ensure_model
from .data import download
from .model import DEFAULT_TARGET_ERROR, MAX_TEXT_CHARS, batch_signals, predict
from .train import load_bundle, run

DEFAULT_CSV = Path("data/B2W-Reviews01.csv")


def fetch(path: Path, *, model: bool) -> Path:
    try:
        return ensure_model(path) if model else download(path)
    except (HTTPException, URLError, TimeoutError, ConnectionError) as error:
        raise ValueError(
            "download interrompido. Confira a conexão e tente novamente."
        ) from error


def read_texts(path: Path) -> Iterator[str]:
    try:
        source = path.open("rb")
    except FileNotFoundError as error:
        raise ValueError(
            f"lote não encontrado em {path}. Confira o caminho do JSONL."
        ) from error
    with source as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line.decode("utf-8"))
            except (ValueError, RecursionError) as error:
                raise ValueError(
                    f"JSON inválido na linha {number} do lote. Use UTF-8."
                ) from error
            if not isinstance(row, dict) or "text" not in row:
                raise ValueError(
                    f"linha {number} precisa de um objeto json com o campo text"
                )
            text = row["text"]
            if not isinstance(text, str) or len(text) > MAX_TEXT_CHARS:
                raise ValueError(
                    f"texto inválido na linha {number}. Use até 10 mil caracteres"
                )
            yield text


def monitor_file(path: Path, bundle: dict) -> dict:
    signals = batch_signals(bundle["model"], read_texts(path), bundle["threshold"])
    reference = bundle.get("reference")
    delta = {}
    for key, value in signals.items():
        if key == "rows":
            continue
        rate = reference.get(key) if isinstance(reference, dict) else None
        if (
            isinstance(rate, bool)
            or not isinstance(rate, (int, float))
            or not 0 <= rate <= 1
        ):
            raise ValueError(
                "o monitor precisa de um modelo com taxas de referência válidas"
            )
        delta[key] = round(value - rate, 4)
    return {
        "signals": signals,
        "delta_vs_test_reference": delta,
        "note": "variação de sinais não prova queda de acurácia",
    }


def main():
    parser = argparse.ArgumentParser(
        description="classifica avaliações ou pede revisão",
        epilog="Para começar, rode 'crivo demo'. Para usar só o terminal, rode 'crivo download --model'.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    get = commands.add_parser(
        "download", help="baixa e confere a base B2W ou o modelo publicado"
    )
    target = get.add_mutually_exclusive_group()
    target.add_argument(
        "--csv",
        type=Path,
        default=DEFAULT_CSV,
        help="destino da base B2W (padrão %(default)s)",
    )
    target.add_argument(
        "--model",
        action="store_true",
        help=f"baixa somente o modelo publicado em {RELEASE_MODEL}",
    )
    train = commands.add_parser("train", help="treina, escolhe limiar e avalia")
    train.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    train.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    train.add_argument("--reports", type=Path, help="padrão: <artifacts>/reports")
    train.add_argument(
        "--target-error",
        type=float,
        default=DEFAULT_TARGET_ERROR,
        help="meta de erro na validação (padrão %(default)s)",
    )
    infer = commands.add_parser("predict", help="classifica um texto")
    infer.add_argument(
        "text", metavar="TEXTO", help="comentário de até 10 mil caracteres"
    )
    monitor = commands.add_parser("monitor", help="compara sinais de um lote JSONL")
    monitor.add_argument(
        "input", type=Path, metavar="JSONL", help="um objeto com o campo text por linha"
    )
    serve = commands.add_parser("serve", help="inicia a interface com um modelo local")
    demo = commands.add_parser("demo", help="inicia a interface com o modelo publicado")
    for cmd in (serve, demo):
        cmd.add_argument(
            "--port",
            type=int,
            default=8000,
            help="porta local (padrão %(default)s). Use 0 para escolher uma porta livre.",
        )
    demo.add_argument(
        "--model", type=Path, default=RELEASE_MODEL, help="cópia da release verificada"
    )
    for cmd in (infer, monitor, serve):
        cmd.add_argument("--model", type=Path, help="arquivo confiável de modelo")
    args = parser.parse_args()
    if args.command in ("serve", "demo") and not 0 <= args.port <= 65535:
        parser.error("a porta deve estar entre 0 e 65535")
    try:
        if args.command == "download":
            print(fetch(RELEASE_MODEL if args.model else args.csv, model=args.model))
        elif args.command == "train":
            reports = args.reports or args.artifacts / "reports"
            result = run(args.csv, args.artifacts, reports, args.target_error)
            print(json.dumps(result["test"], indent=2, ensure_ascii=False))
        else:
            if args.command == "demo":
                fetch(args.model, model=True)
            path = args.model or default_model()
            bundle = load_bundle(path)
            if args.command == "predict":
                print(
                    json.dumps(predict(bundle, args.text), indent=2, ensure_ascii=False)
                )
            elif args.command in ("serve", "demo"):
                from .web import serve

                serve(bundle, args.port)
            else:
                summary = monitor_file(args.input, bundle)
                print(json.dumps(summary, indent=2, ensure_ascii=False))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"erro: {error}\n")


if __name__ == "__main__":
    main()
