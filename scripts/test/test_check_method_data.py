"""Tests for scripts/check-method-data.py, on a small fake repository (#76)."""
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "check-method-data.py"
spec = importlib.util.spec_from_file_location("check_method_data", SCRIPT)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

REPO = Path(__file__).resolve().parent.parent.parent


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


@pytest.fixture
def fake_repo(tmp_path):
    r = tmp_path
    write(r / "serve_api/pyproject.toml", '[project]\nname = "cprmv"\nversion = "1.2.3"\n')
    v = r / "rdf/1.2.3"
    write(v / "cprmv.ttl", "cprmv: a owl:Ontology .\n")
    write(v / "cprmvmethods.ttl", "m: a owl:Ontology .\n")
    write(v / "methods/beta/method.ttl", "m:beta a m:x .\n")
    write(v / "methods/alpha/method.ttl", "m:alpha a m:x .\n")
    write(v / "methods/alpha/alpha2cprmv.xsl", "<x/>\n")
    d = r / "serve_api/data"
    write(d / "cprmv.ttl", "cprmv: a owl:Ontology .\n")
    write(d / "cprmvmethods.ttl", "m: a owl:Ontology .\nm:alpha a m:x .\nm:beta a m:x .\n")
    write(d / "alpha2cprmv.xsl", "<x/>\n")
    return r


def test_data_that_is_what_rdf_defines_passes(fake_repo, capsys):
    assert C.main(fake_repo) == 0
    assert "serve_api/data/ is what rdf/1.2.3/ defines" in capsys.readouterr().out


def test_a_windows_checkout_passes(fake_repo):
    data = fake_repo / "serve_api/data/cprmv.ttl"
    data.write_bytes(data.read_bytes().replace(b"\n", b"\r\n"))
    assert C.main(fake_repo) == 0


def test_a_hand_edit_fails_and_names_the_file(fake_repo, capsys):
    data = fake_repo / "serve_api/data/cprmvmethods.ttl"
    data.write_text(data.read_text() + "m:alpha m:url <https://local.example> .\n")
    assert C.main(fake_repo) == 1
    out = capsys.readouterr().out
    assert "serve_api/data/cprmvmethods.ttl" in out
    assert "make -B methods" in out


def test_a_method_definition_not_regenerated_fails(fake_repo, capsys):
    write(fake_repo / "rdf/1.2.3/methods/gamma/method.ttl", "m:gamma a m:x .\n")
    assert C.main(fake_repo) == 1
    assert "serve_api/data/cprmvmethods.ttl" in capsys.readouterr().out


def test_a_missing_file_fails(fake_repo, capsys):
    (fake_repo / "serve_api/data/alpha2cprmv.xsl").unlink()
    assert C.main(fake_repo) == 1
    assert "serve_api/data/alpha2cprmv.xsl" in capsys.readouterr().out


def test_this_checkout_passes():
    assert C.main(REPO) == 0
