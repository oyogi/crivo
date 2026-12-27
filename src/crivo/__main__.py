"""comandos para reproduzir o experimento e testar o artefato local."""

import argparse
import json
from pathlib import Path

from .artifacts import MODEL_SHA256, RELEASE_MODEL, default_model, ensure_model
from .data import download, sha256
from .model import DEFAULT_TARGET_ERROR, MAX_TEXT_CHARS, batch_signals, predict
from .train import load_bundle, run


def monitor_file(path: Path, bundle: dict) -> dict:
    texts = []
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, RecursionError) as error:
                raise ValueError(f"json inválido na linha {number} do lote") from error
            if not isinstance(row, dict) or "text" not in row:
                raise ValueError(
                    f"linha {number} precisa de um objeto json com o campo text"
                )
            text = row["text"]
            if not isinstance(text, str) or len(text) > MAX_TEXT_CHARS:
                raise ValueError(
                    f"texto inválido na linha {number}. Use até 10 mil caracteres"
                )
            texts.append(text)

    signals = batch_signals(bundle["model"], texts, bundle["threshold"])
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
        description="classifica avaliações ou pede revisão"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    get = commands.add_parser("download", help="baixa e confere o corpus original")
    get.add_argument("--csv", type=Path, default=Path("data/B2W-Reviews01.csv"))
    train = commands.add_parser("train", help="treina, escolhe limiar e avalia")
    train.add_argument("--csv", type=Path, default=Path("data/B2W-Reviews01.csv"))
    train.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    train.add_argument("--reports", type=Path, help="padrão: <artifacts>/reports")
    train.add_argument(
        "--target-error",
        type=float,
        default=DEFAULT_TARGET_ERROR,
        help="meta de erro na validação (padrão %(default)s)",
    )
    infer = commands.add_parser("predict", help="classifica um texto")
    infer.add_argument("text")
    monitor = commands.add_parser("monitor", help="compara sinais de um lote jsonl")
    monitor.add_argument("input", type=Path)
    serve = commands.add_parser("serve", help="abre uma demo local no navegador")
    serve.add_argument("--port", type=int, default=8000)
    demo = commands.add_parser("demo", help="abre a demo com o modelo publicado")
    demo.add_argument("--port", type=int, default=8000)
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
            print(download(args.csv))
        elif args.command == "train":
            reports = args.reports or args.artifacts / "reports"
            result = run(args.csv, args.artifacts, reports, args.target_error)
            print(json.dumps(result["test"], indent=2, ensure_ascii=False))
        else:
            if args.command == "demo":
                ensure_model(args.model)
            path = args.model or default_model()
            bundle = load_bundle(path)
            if args.command == "predict":
                print(
                    json.dumps(predict(bundle, args.text), indent=2, ensure_ascii=False)
                )
            elif args.command in ("serve", "demo"):
                from .web import serve

                serve(
                    bundle,
                    args.port,
                    published=args.command == "demo" or sha256(path) == MODEL_SHA256,
                )
            else:
                summary = monitor_file(args.input, bundle)
                print(json.dumps(summary, indent=2, ensure_ascii=False))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"erro: {error}\n")


if __name__ == "__main__":
    main()
