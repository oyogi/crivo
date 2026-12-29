"""entradas de lote inválidas precisam produzir erro legível, sem traceback."""

import hashlib
import io
import pickle
import sys
from http.client import IncompleteRead
from pathlib import Path

import pytest

from crivo import __main__ as cli
from crivo import artifacts, data


def test_missing_model_suggests_how_to_get_it(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["crivo", "predict", "produto"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    message = capsys.readouterr().err
    assert "crivo download --model" in message and "crivo demo" in message


def test_download_model_keeps_local_training_and_reuses_cache(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    local = artifacts.LOCAL_MODEL
    local.parent.mkdir()
    local.write_bytes(b"treino existente")
    content = b"publicado"
    monkeypatch.setattr(artifacts, "MODEL_SHA256", hashlib.sha256(content).hexdigest())
    monkeypatch.setattr(
        artifacts, "urlopen", lambda *args, **kwargs: io.BytesIO(content)
    )
    monkeypatch.setattr(sys, "argv", ["crivo", "download", "--model"])
    cli.main()
    assert capsys.readouterr().out.strip() == str(artifacts.RELEASE_MODEL)
    assert artifacts.RELEASE_MODEL.read_bytes() == content
    assert local.read_bytes() == b"treino existente"
    assert artifacts.default_model() == local
    assert not cli.DEFAULT_CSV.exists()
    monkeypatch.setattr(
        artifacts, "urlopen", lambda *args, **kwargs: pytest.fail("acessou a rede")
    )
    cli.main()
    artifacts.RELEASE_MODEL.write_bytes(b"alterado")
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "não corresponde" in capsys.readouterr().err
    assert artifacts.RELEASE_MODEL.read_bytes() == b"alterado"


@pytest.mark.parametrize(
    "args, expected",
    [([], cli.DEFAULT_CSV), (["--csv", "copia.csv"], Path("copia.csv"))],
)
def test_download_uses_csv_by_default(monkeypatch, args, expected):
    paths = []
    monkeypatch.setattr(cli, "download", paths.append)
    monkeypatch.setattr(sys, "argv", ["crivo", "download", *args])
    cli.main()
    assert paths == [expected]


def test_download_requires_only_one_target(monkeypatch):
    monkeypatch.setattr(
        sys, "argv", ["crivo", "download", "--csv", "base.csv", "--model"]
    )
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2


@pytest.mark.parametrize(
    "args, module, target",
    [
        (["download", "--model"], artifacts, artifacts.RELEASE_MODEL),
        (["demo"], artifacts, artifacts.RELEASE_MODEL),
        (["download"], data, cli.DEFAULT_CSV),
    ],
)
def test_incomplete_download_cleans_up(
    tmp_path, monkeypatch, capsys, args, module, target
):
    class Incomplete(io.BytesIO):
        def read(self, size):
            if self.tell():
                raise IncompleteRead(b"")
            return super().read(size)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        module, "urlopen", lambda *args, **kwargs: Incomplete(b"parcial")
    )
    monkeypatch.setattr(sys, "argv", ["crivo", *args])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "download interrompido" in capsys.readouterr().err
    assert list(target.parent.iterdir()) == []


def test_missing_monitor_batch_mentions_jsonl(tmp_path):
    with pytest.raises(ValueError, match="lote não encontrado.*JSONL"):
        next(cli.read_texts(tmp_path / "ausente.jsonl"))


def test_missing_corpus_suggests_how_to_get_it(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["crivo", "train"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "crivo download" in capsys.readouterr().err


@pytest.mark.parametrize("content", ["null", "[]", '"texto"', "{}", '{"text": 42}'])
def test_monitor_rejects_invalid_jsonl_schema(tmp_path, monkeypatch, capsys, content):
    path = tmp_path / "lote.jsonl"
    path.write_text(content + "\n", encoding="utf-8")
    monkeypatch.setattr(
        cli, "load_bundle", lambda path: {"model": None, "threshold": 0.81}
    )
    monkeypatch.setattr(sys, "argv", ["crivo", "monitor", str(path)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "linha 1" in capsys.readouterr().err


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
    from crivo.artifacts import RELEASE_MODEL

    monkeypatch.chdir(tmp_path)
    calls = []

    def train(csv, artifacts, reports, target):
        assert target == 0.02
        calls.append((artifacts / "model.pkl", reports))
        return {"test": {}}

    monkeypatch.setattr(cli, "run", train)
    monkeypatch.setattr(sys, "argv", ["crivo", "train"])
    cli.main()
    assert calls == [(Path("artifacts/model.pkl"), Path("artifacts/reports"))]
    assert calls[0][0] != RELEASE_MODEL
    monkeypatch.setattr(cli, "ensure_model", lambda path: calls.append(path))
    monkeypatch.setattr(cli, "load_bundle", lambda path: calls.append(path))
    monkeypatch.setattr("crivo.web.serve", lambda bundle, port: calls.append(port))
    monkeypatch.setattr(sys, "argv", ["crivo", "demo"])
    cli.main()
    assert calls[1:] == [RELEASE_MODEL, RELEASE_MODEL, 8000]


@pytest.mark.parametrize("command,port", [("demo", "65536"), ("serve", "-1")])
def test_invalid_port_fails_before_loading_model(monkeypatch, capsys, command, port):
    monkeypatch.setattr(sys, "argv", ["crivo", command, "--port", port])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert "porta" in capsys.readouterr().err


@pytest.mark.parametrize("rate", [None, "0.2", float("nan"), True, 1.1])
def test_monitor_needs_valid_reference(tmp_path, monkeypatch, capsys, rate):
    path = tmp_path / "lote.jsonl"
    path.write_text('{"text":"produto"}\n', encoding="utf-8")
    bundle = {"model": None, "threshold": 0.81}
    if rate is not None:
        bundle["reference"] = {"review_rate": rate}
    monkeypatch.setattr(cli, "load_bundle", lambda path: bundle)
    monkeypatch.setattr(
        cli, "batch_signals", lambda *args: {"rows": 1, "review_rate": 0.5}
    )
    monkeypatch.setattr(sys, "argv", ["crivo", "monitor", str(path)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "taxas de referência" in capsys.readouterr().err


@pytest.mark.parametrize("invalid", [b'{"text":"privado"', b'{"text":"privado\xff"}'])
def test_monitor_identifies_invalid_line_without_echoing_text(tmp_path, invalid):
    path = tmp_path / "lote.jsonl"
    path.write_bytes(b'{"text":"ok"}\n\n' + invalid + b"\n")
    with pytest.raises(ValueError, match="linha 3") as error:
        cli.monitor_file(path, {"model": None, "threshold": 0.81})
    assert "privado" not in str(error.value)
