"""confere o wheel instalado fora do ambiente editável do projeto."""

import json
import pickle
import shutil
import subprocess
import sys
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

import sklearn

from crivo.model import build_model
from crivo.web import ASSETS, render_page

for asset in ASSETS:
    assert files("crivo").joinpath(asset[1:]).read_bytes()
assert "@@" not in render_page()

with TemporaryDirectory() as directory:
    cli = shutil.which("crivo", path=str(Path(sys.executable).parent))
    assert cli, "o wheel precisa instalar o comando crivo"
    help_text = subprocess.check_output(
        [sys.executable, "-m", "crivo", "download", "--help"],
        cwd=directory,
        text=True,
    )
    assert "--model" in help_text and "--csv" in help_text
    path = Path(directory) / "model.pkl"
    model = build_model().fit(
        ["ótimo produto recomendo"] * 3 + ["péssimo produto quebrado"] * 3,
        [1] * 3 + [0] * 3,
    )
    with path.open("wb") as handle:
        pickle.dump(
            {"model": model, "threshold": 0.5, "sklearn_version": sklearn.__version__},
            handle,
        )
    output = subprocess.check_output(
        [
            cli,
            "predict",
            "ótimo recomendo",
            "--model",
            str(path),
        ],
        cwd=directory,
        text=True,
    )
    assert json.loads(output)["decisao"] == "positiva"
print("wheel instalado: inferência e arquivos da interface conferidos")
