"""a demo só publica downloads íntegros e preserva modelos locais."""

import hashlib
import io
from pathlib import Path

import pytest

from crivo import artifacts, data, train


@pytest.mark.parametrize("explicit", [False, True])
def test_release_is_verified_before_unpickling(tmp_path, monkeypatch, explicit):
    monkeypatch.chdir(tmp_path)
    release = artifacts.RELEASE_MODEL
    release.parent.mkdir()
    release.write_bytes(b"truncado")
    monkeypatch.setattr(train.pickle, "loads", lambda _: pytest.fail("pickle aberto"))
    path = release.resolve() if explicit else artifacts.default_model()
    with pytest.raises(ValueError, match="não corresponde à release"):
        train.load_bundle(path)
    assert release.read_bytes() == b"truncado"


def test_demo_download_is_verified_and_atomic(tmp_path, monkeypatch):
    content = b"fixture de download, nunca carregada como pickle"
    path = tmp_path / "artifacts/model.pkl"
    monkeypatch.setattr(artifacts, "MODEL_SHA256", hashlib.sha256(content).hexdigest())
    monkeypatch.setattr(
        artifacts, "urlopen", lambda *args, **kwargs: io.BytesIO(content)
    )
    assert artifacts.ensure_model(path) == path
    assert path.read_bytes() == content
    assert not path.with_suffix(".download").exists()
    monkeypatch.setattr(
        artifacts, "urlopen", lambda *args, **kwargs: pytest.fail("download duplicado")
    )
    assert artifacts.ensure_model(path) == path


def test_corrupted_download_never_becomes_a_model(tmp_path, monkeypatch):
    path = tmp_path / "model.pkl"
    monkeypatch.setattr(
        artifacts, "urlopen", lambda *args, **kwargs: io.BytesIO(b"incompleto")
    )
    with pytest.raises(ValueError, match="não corresponde"):
        artifacts.ensure_model(path)
    assert not path.exists()
    assert not path.with_suffix(".download").exists()


def test_private_release_uses_authenticated_download(tmp_path, monkeypatch):
    import subprocess
    from urllib.error import HTTPError

    content = b"fixture de release privada"
    path = tmp_path / "model.pkl"
    monkeypatch.setattr(artifacts, "MODEL_SHA256", hashlib.sha256(content).hexdigest())
    monkeypatch.setattr(artifacts.shutil, "which", lambda name: "/test/gh")

    def private(*args, **kwargs):
        raise HTTPError(artifacts.MODEL_URL, 404, "private", {}, None)

    def authenticated(command, **kwargs):
        assert command[:4] == ["gh", "release", "download", "v0.3.0"]
        assert "oyogi/crivo" in command
        assert kwargs["timeout"] == 120
        Path(command[command.index("--output") + 1]).write_bytes(content)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(artifacts, "urlopen", private)
    monkeypatch.setattr(artifacts.subprocess, "run", authenticated)
    assert artifacts.ensure_model(path).read_bytes() == content


@pytest.mark.parametrize(
    "module, fetch, checksum, filename, sibling",
    [
        (
            artifacts,
            artifacts.ensure_model,
            "MODEL_SHA256",
            "modelo.pkl",
            "modelo.download",
        ),
        (data, data.download, "SOURCE_SHA256", "base.csv", "base.part"),
    ],
)
def test_temporario_exclusivo(
    tmp_path, monkeypatch, module, fetch, checksum, filename, sibling
):
    outro = tmp_path / sibling
    outro.write_bytes(b"preservar")

    def falha(*args, **kwargs):
        raise OSError("sem rede")

    monkeypatch.setattr(module, "urlopen", falha)
    with pytest.raises(OSError, match="sem rede"):
        fetch(tmp_path / filename)
    assert outro.read_bytes() == b"preservar"

    content = b"dados ficticios"
    monkeypatch.setattr(module, checksum, hashlib.sha256(content).hexdigest())
    monkeypatch.setattr(module, "urlopen", lambda *args, **kwargs: io.BytesIO(content))
    assert fetch(tmp_path / filename).read_bytes() == content
    assert outro.read_bytes() == b"preservar"
    assert fetch(tmp_path / "outro" / sibling).read_bytes() == content
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [sibling, filename, "outro"]
    )


def test_existing_release_is_checked_and_preserved(tmp_path):
    path = tmp_path / "release.pkl"
    path.write_bytes(b"treino local")
    with pytest.raises(ValueError, match="não corresponde"):
        artifacts.ensure_model(path)
    assert path.read_bytes() == b"treino local"
