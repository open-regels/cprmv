"""The API's version comes from pyproject.toml, and the method IRIs of every
released version keep resolving, each with its own version's definitions."""
import re
import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph

from ...src import serve
from ...src.serve import FROZEN_METHODS, app
from ...src.utils.constants import CPRMV, CPRMVMETHODS, CPRMVSERVE, COREAPI, VERSION, method_namespaces

client = TestClient(app)
SERVE_API = Path(__file__).resolve().parents[2]
DATA = SERVE_API / "data"
# Any versioned IRI of the API or of the vocabulary.
VERSIONED_IRI = re.compile(r"(?:cprmv\.open-regels\.nl/|standards/cprmv/)(\d+\.\d+\.\d+)")


def released_versions():
    """The versions whose method definitions are frozen in serve_api/data/<version>/."""
    return sorted(p.name for p in DATA.iterdir() if p.is_dir() and re.fullmatch(r"\d+\.\d+\.\d+", p.name))


def methods_ttl(path):
    response = client.get(path, params={"format": "ttl"})
    return response.status_code, response.text


def test_the_version_comes_from_pyproject():
    with open(SERVE_API / "pyproject.toml", "rb") as f:
        assert VERSION == tomllib.load(f)["project"]["version"]
    assert app.version == VERSION


def test_namespaces_follow_the_version():
    assert str(CPRMV) == f"https://standaarden.open-regels.nl/standards/cprmv/{VERSION}#"
    assert str(CPRMVSERVE) == f"https://cprmv.open-regels.nl/{VERSION}/serve-api/"
    assert str(CPRMVMETHODS) == f"https://cprmv.open-regels.nl/{VERSION}/methods/"
    assert str(COREAPI) == f"https://cprmv.open-regels.nl/{VERSION}/methods/core-api#"
    assert method_namespaces(VERSION) == (CPRMVSERVE, CPRMVMETHODS)


def test_0_4_3_is_frozen():
    assert "0.4.3" in released_versions()
    # The current version is answered from the current knowledge, not a frozen copy.
    assert set(FROZEN_METHODS) == set(released_versions()) - {VERSION}


def renumbered(text, version):
    return text.replace(f"/{VERSION}/", f"/{version}/").replace(f"cprmv/{VERSION}", f"cprmv/{version}")


def test_frozen_folders_are_loaded_except_the_current_version(tmp_path):
    for name in ["0.4.2", VERSION, "notes"]:
        (tmp_path / name).mkdir()
        for f in ["cprmvmethods.ttl", "cprmv.ttl"]:
            (tmp_path / name / f).write_text(renumbered((DATA / f).read_text(encoding="utf-8"), "0.4.2"), encoding="utf-8")
    frozen = serve.load_frozen_methods(tmp_path)
    assert set(frozen) == {"0.4.2"}
    assert len(frozen["0.4.2"]) > 0


def test_a_frozen_graph_answers_in_its_own_namespaces(monkeypatch):
    """A version other than the current one is answered from its frozen graph."""
    graph = Graph()
    for f in ["cprmvmethods.ttl", "cprmv.ttl"]:
        graph.parse(data=renumbered((DATA / f).read_text(encoding="utf-8"), "0.4.2"), format="turtle")
    monkeypatch.setattr(serve, "FROZEN_METHODS", {"0.4.2": graph})
    for name in ["bwb", "core-api", "frbr-sru"]:
        status, body = methods_ttl(f"/0.4.2/methods/{name}")
        assert status == 200
        assert set(VERSIONED_IRI.findall(body)) == {"0.4.2"}
    assert methods_ttl("/0.4.2/methods/no-such-method")[0] == 404


@pytest.mark.parametrize("name", ["bwb", "core-api", "frbr-sru"])
def test_a_current_method_iri_resolves(name):
    status, body = methods_ttl(f"/{VERSION}/methods/{name}")
    assert status == 200
    assert set(VERSIONED_IRI.findall(body)) == {VERSION}


@pytest.mark.parametrize("version", released_versions())
@pytest.mark.parametrize("name", ["bwb", "core-api", "frbr-sru"])
def test_a_frozen_method_iri_resolves_with_its_own_version(version, name):
    status, body = methods_ttl(f"/{version}/methods/{name}")
    assert status == 200
    assert body.strip()
    # Only IRIs of that version: not the current version's.
    assert set(VERSIONED_IRI.findall(body)) == {version}


@pytest.mark.parametrize("version", released_versions())
def test_a_frozen_version_answers_with_its_own_definitions(version):
    """The answer for a frozen version is taken from its own files."""
    _, body = methods_ttl(f"/{version}/methods/bwb")
    frozen = (DATA / version / "cprmvmethods.ttl").read_text(encoding="utf-8")
    assert f"https://cprmv.open-regels.nl/{version}/methods/" in body
    assert f"https://cprmv.open-regels.nl/{version}/methods/" in frozen


def test_a_version_never_served_is_not_found():
    assert methods_ttl("/0.4.1/methods/bwb")[0] == 404


@pytest.mark.parametrize("path", ["/0.4.3.1/methods/bwb", "/x/methods/bwb", "/respec/methods/bwb", "/04.3/methods/bwb"])
def test_a_path_that_is_not_a_version_is_not_found(path):
    assert methods_ttl(path)[0] == 404


def test_respec_is_still_served():
    assert client.get("/respec/").status_code == 200


@pytest.mark.parametrize("version", [VERSION, *released_versions()])
def test_a_method_the_version_does_not_have_is_not_found(version):
    assert methods_ttl(f"/{version}/methods/no-such-method")[0] == 404


@pytest.mark.parametrize("name", ["roo", "dso"])
def test_a_method_without_an_instance_answers_with_its_own_specification(name):
    """#64: such names answered with nearly the whole graph; now with the method itself."""
    status, body = methods_ttl(f"/{VERSION}/methods/{name}")
    _, whole = methods_ttl("/methods")
    assert status == 200
    assert body.strip() and len(body) < len(whole) / 10


def test_methods_without_a_version_is_the_current_graph():
    status, body = methods_ttl("/methods")
    assert status == 200
    assert f"cprmv.open-regels.nl/{VERSION}/methods/" in body
