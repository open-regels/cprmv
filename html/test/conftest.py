import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HTML = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def generated(tmp_path_factory):
    """The html/ folder of a copy in which the generator has run."""
    version = json.loads((HTML / "package.json").read_text(encoding="utf-8"))["version"]
    root = tmp_path_factory.mktemp("spec")
    html = root / "html"
    (html / "puml").mkdir(parents=True)
    for name in ("shaclgen.py", "package.json"):
        shutil.copy(HTML / name, html)
    shutil.copytree(HTML.parent / "rdf" / version, root / "rdf" / version)
    run = subprocess.run([sys.executable, "shaclgen.py"], cwd=html, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    return html


@pytest.fixture(scope="session")
def shaclgen():
    """html/shaclgen.py as a module; importing it generates nothing."""
    spec = importlib.util.spec_from_file_location("shaclgen", HTML / "shaclgen.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["shaclgen"] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module
