"""obtém o modelo publicado quando a demo ainda não tem artefato local."""

import hashlib
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import urlopen

from .data import sha256

VERSION = "0.3.0"
RELEASE_MODEL = Path(f"artifacts/release-{VERSION}.pkl")
LOCAL_MODEL = Path("artifacts/model.pkl")
LOCAL_REPORTS = Path("artifacts/reports")
MODEL_URL = f"https://github.com/oyogi/crivo/releases/download/v{VERSION}/model.pkl"
MODEL_SHA256 = "261583a46fabe6d1718cbfcf6f4b0f50a24f076323b675edbb37d0d40f78afc8"


def default_model() -> Path:
    """prioriza o treino local e permite usar a release logo após a demo."""
    if LOCAL_MODEL.exists() or not RELEASE_MODEL.exists():
        return LOCAL_MODEL
    return RELEASE_MODEL


def model_bytes(path: Path) -> bytes:
    """confere os mesmos bytes que serão entregues ao pickle, inclusive com --model."""
    try:
        data = path.read_bytes()
    except FileNotFoundError as error:
        raise ValueError(
            f"modelo ausente em {path}. Rode 'crivo download --model' para baixar "
            "a versão publicada, 'crivo demo' para abrir a interface ou indique "
            "um treino local com --model."
        ) from error
    if RELEASE_MODEL.name in (path.name, path.resolve().name):
        if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
            raise ValueError(f"{path} não corresponde à release {VERSION}")
    return data


def ensure_model(path: Path) -> Path:
    if path.exists():
        if sha256(path) != MODEL_SHA256:
            raise ValueError(
                f"{path} não corresponde à release {VERSION}. "
                "Use outro caminho para a demo ou serve --model para um treino local."
            )
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as scratch:
        temporary = Path(scratch) / "model.download"
        try:
            with (
                urlopen(MODEL_URL, timeout=60) as response,
                temporary.open("wb") as output,
            ):
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
        except HTTPError as error:
            if error.code not in (403, 404) or not shutil.which("gh"):
                raise ValueError(
                    "modelo indisponível; confira o acesso ao repositório"
                ) from error
            temporary.unlink(missing_ok=True)
            try:
                result = subprocess.run(
                    [
                        "gh",
                        "release",
                        "download",
                        f"v{VERSION}",
                        "--repo",
                        "oyogi/crivo",
                        "--pattern",
                        "model.pkl",
                        "--output",
                        str(temporary),
                    ],
                    capture_output=True,
                    timeout=120,
                )
            except subprocess.TimeoutExpired as timeout:
                raise ValueError(
                    "o download do modelo excedeu o tempo limite"
                ) from timeout
            if result.returncode:
                raise ValueError(
                    "modelo indisponível; confira a autenticação do GitHub CLI"
                )
        if sha256(temporary) != MODEL_SHA256:
            raise ValueError("o modelo baixado não corresponde à release")
        temporary.replace(path)
    return path
