"""The parts of html/shaclgen.py, on small inputs. The whole is in test_shaclgen_output.py."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from rdflib import Graph

HTML = Path(__file__).resolve().parents[1]


# version, paths and files


def test_version_comes_from_package_json(shaclgen, tmp_path):
    package_json = tmp_path / "package.json"
    package_json.write_text('{"version": "1.2.3"}', encoding="utf-8")
    assert shaclgen.read_version(package_json) == "1.2.3"


def test_a_version_that_is_not_x_y_z_is_refused(shaclgen, tmp_path):
    package_json = tmp_path / "package.json"
    package_json.write_text('{"version": "../1.2"}', encoding="utf-8")
    with pytest.raises(ValueError, match="package.json"):
        shaclgen.read_version(package_json)


def test_namespaces_carry_the_version(shaclgen):
    assert str(shaclgen.CPRMV) == f"https://standaarden.open-regels.nl/standards/cprmv/{shaclgen.VERSION}#"
    assert str(shaclgen.CPRMVMETHODS) == f"https://cprmv.open-regels.nl/{shaclgen.VERSION}/methods/"


def test_a_module_without_method_ttl_is_allowed(shaclgen, tmp_path):
    assert shaclgen.load_method_module(Graph(), tmp_path / "method.ttl") is False


def test_a_method_ttl_that_does_not_parse_stops_the_build(shaclgen, tmp_path):
    method = tmp_path / "method.ttl"
    method.write_text("this is not turtle", encoding="utf-8")
    with pytest.raises(ValueError, match="method.ttl"):
        shaclgen.load_method_module(Graph(), method)


def test_files_are_utf8_with_lf(shaclgen, tmp_path):
    shaclgen.write_text(tmp_path / "x.md", "één ’regel’\n")
    assert (tmp_path / "x.md").read_bytes() == "één ’regel’\n".encode("utf-8")


def test_a_missing_vocabulary_folder_is_named(tmp_path):
    html = tmp_path / "html"
    html.mkdir()
    shutil.copy(HTML / "shaclgen.py", html)
    (html / "package.json").write_text('{"version": "9.9.9"}', encoding="utf-8")
    run = subprocess.run([sys.executable, "shaclgen.py"], cwd=html, capture_output=True, text=True)
    assert run.returncode != 0
    assert "9.9.9" in run.stderr


def test_it_does_not_matter_where_it_is_started(generated, tmp_path):
    # Its own copy: other tests read the shared one.
    copy = tmp_path / "copy"
    shutil.copytree(generated.parent, copy)
    (copy / "html" / "ch03.md").unlink()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    run = subprocess.run(
        [sys.executable, str(copy / "html" / "shaclgen.py")], cwd=elsewhere, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stderr
    assert (copy / "html" / "ch03.md").read_bytes() == (generated / "ch03.md").read_bytes()
    assert list(elsewhere.iterdir()) == []
