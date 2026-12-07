"""dso and sttr: a DSO rule set from its STTR file, with its service and competent authority.

Recorded by the owner with their key (scripts/record-fixtures.py dso); the key is in no
fixture. That the key reaches the DSO requests and nothing else is tested in
test_serve_rules.py (test_the_api_key_is_passed_on_and_not_returned).
"""
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Namespace
from rdflib.namespace import RDF

from ...src.serve import app, CPRMV, CPRMVMETHODS

CPSV = Namespace("http://purl.org/vocab/cpsv#")
DSO = "https://service.omgevingswet.overheid.nl/"
KEY = {"x-api-key": "a-test-value"}


def rules(ident, headers=KEY):
    return TestClient(app).get("/rules/" + quote(ident, safe=""), params={"format": "turtle"}, headers=headers)


def rule_set():
    response = rules("DSO_14_2026-01-01_1")
    assert response.status_code == 200
    return Graph().parse(data=response.text, format="turtle")


def test_the_sttr_file_becomes_a_decision_model(today):
    graph = rule_set()
    (model,) = [s for s, o in graph.subject_objects(CPRMV.id) if str(o) == "DSO_14_2026-01-01_1"]
    assert (model, RDF.type, CPRMV.DecisionModel) in graph
    assert (model, CPRMV.hasMethod, CPRMVMETHODS.sttr) in graph
    ids = {str(o) for o in graph.objects(None, CPRMV.id)}
    assert {"Decision0001", "Decision0002", "InputData0001"} <= ids


def test_the_service_and_its_competent_authority(today):
    graph = rule_set()
    (service,) = graph.subjects(RDF.type, CPSV.PublicService)
    assert str(graph.value(service, CPSV.identifier)).startswith(
        "http://toepasbare-regels.omgevingswet.overheid.nl/00000001003214345000/")
    authority = graph.value(service, CPSV.has_competent_authority)
    assert (authority, RDF.type, CPSV.PublicOrganisation) in graph
    # Found in the organisation register by the service's OIN; the label is the TOOI IRI.
    assert str(graph.value(authority, CPSV.preferredLabel)) == "https://identifier.overheid.nl/tooi/id/ministerie/mnre1034"


def test_a_rule_set_dso_does_not_know_is_an_error(today):
    # DSO answers an unknown id with 500, not 404 (recorded as dso/unknown-sttr.json).
    assert "HTTP Error 500" in rules("DSO_999999999_2026-01-01_1").json()["error"]


def test_without_a_key_nothing_is_sent_to_dso(today, sources):
    rules("DSO_14_2026-01-01_1", headers={})
    assert not [request for request in sources.requests if request.url.startswith(DSO)]


@pytest.mark.xfail(strict=True, reason="#67: a missing key answers 200 with {'error': \"'x-api-key'\"}")
def test_without_a_key_the_answer_is_401(today):
    assert rules("DSO_14_2026-01-01_1", headers={}).status_code == 401


@pytest.mark.parametrize("register", ["dso_service_register", "roo"])
def test_a_register_that_is_not_loaded_is_an_error(today, monkeypatch, register):
    loaded = dict(app.cprmvmethods)
    del loaded[register]
    monkeypatch.setattr(app, "cprmvmethods", loaded)
    assert "error" in rules("DSO_14_2026-01-01_1").json()
