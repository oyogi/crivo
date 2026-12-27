"""entradas de lote inválidas precisam produzir erro legível, sem traceback."""

import pickle
import sys

import pytest

from crivo import __main__ as cli


@pytest.mark.parametrize("content", ["null", "[]", '"texto"', "{}", '{"text": 42}'])
def test_monitor_rejects_invalid_jsonl_schema(tmp_path, monkeypatch, capsys, content):
    path = tmp_path / "lote.jsonl"
    path.write_text(content + "\n", encoding="utf-8")
    monkeypatch.setattr(cli, "load_bundle", lambda path: {})
    monkeypatch.setattr(sys, "argv", ["crivo", "monitor", str(path)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "erro:" in capsys.readouterr().err


@pytest.mark.parametrize("conteudo", [b"", b"?", pickle.dumps({}), pickle.dumps([])])
def test_modelo_incompleto_sem_traceback(tmp_path, monkeypatch, capsys, conteudo):
    path = tmp_path / "modelo.pkl"
    path.write_bytes(conteudo)
    monkeypatch.setattr(
        sys, "argv", ["crivo", "predict", "produto", "--model", str(path)]
    )
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "modelo incompleto ou inválido" in capsys.readouterr().err
    assert path.read_bytes() == conteudo


def test_default_training_keeps_published_files_separate(tmp_path, monkeypatch):
    from pathlib import Path

    from crivo.artifacts import RELEASE_MODEL

    monkeypatch.chdir(tmp_path)
    calls = []

    def train(csv, artifacts, reports, target):
        calls.append((artifacts / "model.pkl", reports))
        return {"test": {}}

    monkeypatch.setattr(cli, "run", train)
    monkeypatch.setattr(sys, "argv", ["crivo", "train"])
    cli.main()
    assert calls == [(Path("artifacts/model.pkl"), Path("artifacts/reports"))]
    assert calls[0][0] != RELEASE_MODEL
    monkeypatch.setattr(cli, "ensure_model", lambda path: calls.append(path))
    monkeypatch.setattr(cli, "load_bundle", lambda path: calls.append(path))
    monkeypatch.setattr(
        "crivo.web.serve", lambda bundle, port, published: calls.append(published)
    )
    monkeypatch.setattr(sys, "argv", ["crivo", "demo"])
    cli.main()
    assert calls[1:] == [RELEASE_MODEL, RELEASE_MODEL, True]
