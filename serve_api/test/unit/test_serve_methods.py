"""/methods and /{version}/methods/{name}: the method knowledge, in each format."""
import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, URIRef
from rdflib.namespace import RDF

from ...src.serve import app, CPRMV, CPRMVMETHODS, VERSION

client = TestClient(app)
PARSE_AS = {"json-ld": "json-ld", "xml": "xml", "turtle": "turtle", "ttl": "turtle", "n3": "n3"}


@pytest.mark.parametrize("fmt", list(PARSE_AS))
def test_all_methods_in_each_format(fmt):
    response = client.get("/methods", params={"format": fmt})
    assert response.status_code == 200
    graph = Graph().parse(data=response.text, format=PARSE_AS[fmt])
    assert (CPRMVMETHODS.bwb, RDF.type, CPRMVMETHODS.module) in graph


def test_the_default_format_is_json_ld():
    graph = Graph().parse(data=client.get("/methods").text, format="json-ld")
    assert (CPRMVMETHODS.bwb, RDF.type, CPRMVMETHODS.module) in graph


def test_one_method_of_the_current_version():
    # #64: the method's own specification, not the first node typed by it
    # (repository-overheid-nl-bwb, the BWB instance at repository.overheid.nl).
    response = client.get(f"/{VERSION}/methods/bwb", params={"format": "turtle"})
    assert response.status_code == 200
    graph = Graph().parse(data=response.text, format="turtle")
    assert (CPRMVMETHODS.bwb, RDF.type, CPRMVMETHODS.module) in graph
    assert (CPRMVMETHODS["repository-overheid-nl-bwb"], None, None) not in graph


def test_one_method_by_the_query_parameter():
    # /methods has no version in its path; it serves the current version (#75).
    response = client.get("/methods", params={"method_name": "bwb", "format": "turtle"})
    assert response.status_code == 200
    graph = Graph().parse(data=response.text, format="turtle")
    assert (CPRMVMETHODS.bwb, RDF.type, CPRMVMETHODS.module) in graph


def test_a_core_method_by_the_query_parameter():
    assert client.get("/methods", params={"method_name": "core-api"}).status_code == 200


def test_an_unknown_method_by_the_query_parameter_is_404():
    response = client.get("/methods", params={"method_name": "nonexistent"})
    assert response.status_code == 404
    assert response.json()["detail"] == f"no method nonexistent in version {VERSION}"


def test_a_core_method_is_found_in_the_serve_namespace():
    assert client.get(f"/{VERSION}/methods/core-api").status_code == 200


def test_one_method_of_a_frozen_version():
    response = client.get("/0.4.3/methods/bwb", params={"format": "turtle"})
    assert response.status_code == 200
    graph = Graph().parse(data=response.text, format="turtle")
    frozen = "https://cprmv.open-regels.nl/0.4.3/methods/"
    assert (URIRef(frozen + "bwb"), RDF.type, URIRef(frozen + "module")) in graph


def test_an_unserved_version_is_404():
    assert client.get("/0.0.9/methods/bwb").status_code == 404


def test_an_unknown_method_is_404():
    assert client.get(f"/{VERSION}/methods/nonexistent").status_code == 404


def test_an_unknown_format_is_400():
    # #67, #64: it answered 200 null before.
    response = client.get("/methods", params={"format": "bogus"})
    assert response.status_code == 400
    assert "format bogus is not supported" in response.json()["detail"]


def test_an_unknown_format_is_400_also_for_a_version_not_served():
    assert client.get("/9.9.9/methods/bwb", params={"format": "bogus"}).status_code == 400


@pytest.mark.parametrize("name", ["roo", "dso", "dso-service-register", "juriconnect", "repository-overheid-nl-bwb"])
def test_a_method_nothing_is_typed_by_answers_with_its_own_specification(name):
    # #64: these answered with nearly the whole graph.
    response = client.get(f"/{VERSION}/methods/{name}", params={"format": "turtle"})
    assert response.status_code == 200
    graph = Graph().parse(data=response.text, format="turtle")
    # Only the method itself is described (its blank nodes, such as lists, aside).
    assert {s for s in graph.subjects() if isinstance(s, URIRef)} == {CPRMVMETHODS[name]}


@pytest.mark.parametrize("cprmv_id, name", [
    ("RegelSpraak", "regelspraak"),
    ("repository.overheid.nl-bwb", "repository-overheid-nl-bwb"),
])
def test_a_method_is_found_by_its_cprmv_id(cprmv_id, name):
    response = client.get(f"/{VERSION}/methods/{cprmv_id}", params={"format": "turtle"})
    assert response.status_code == 200
    graph = Graph().parse(data=response.text, format="turtle")
    assert (CPRMVMETHODS[name], CPRMV.id, None) in graph


def test_a_core_method_is_found_by_its_cprmv_id():
    by_id = client.get(f"/{VERSION}/methods/core.api", params={"format": "turtle"})
    by_name = client.get(f"/{VERSION}/methods/core-api", params={"format": "turtle"})
    assert by_id.status_code == 200 and by_id.text == by_name.text


@pytest.mark.parametrize("name", ["jrm", "module"])
def test_a_name_that_is_not_described_is_404(name):
    # jrm is acknowledged but has no definition yet (#77); module is a class.
    response = client.get(f"/{VERSION}/methods/{name}")
    assert response.status_code == 404
    assert response.json()["detail"] == f"method {name} is named in version {VERSION}, but not described"
