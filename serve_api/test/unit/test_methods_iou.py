"""iou_norms: the norms of the IOU backend as a rule set."""
import json
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient
from rdflib import Graph, URIRef
from rdflib.namespace import RDF

from ...src.serve import app, CPRMV

RECORDED = json.loads((Path(__file__).resolve().parents[1] / "fixtures/iou/norms-BWBR0015703.body.json")
                      .read_text(encoding="utf-8"))["data"]["rules"]


def rule_set():
    response = TestClient(app).get("/rules/" + quote("IOU-NORMS_BWBR0015703_2026-01-01_1", safe=""),
                                   params={"format": "turtle"})
    assert response.status_code == 200
    return Graph().parse(data=response.text, format="turtle")


def test_every_norm_becomes_a_rule_with_its_id():
    graph = rule_set()
    ids = {str(o) for o in graph.objects(None, CPRMV.id)}
    assert {rule["https://standaarden.open-regels.nl/standards/cprmv/0.4.1#id"] for rule in RECORDED} <= ids


def test_a_rule_keeps_the_type_the_backend_gave_it():
    # The backend still answers with 0.4.1 type IRIs; they are copied as they are.
    graph = rule_set()
    assert (None, RDF.type, URIRef("https://standaarden.open-regels.nl/standards/cprmv/0.4.1#Rule")) in graph


def test_the_other_keys_become_the_definition():
    # Ids repeat across norms ("onderdeel 2°."), so any rule with the id may carry it.
    graph = rule_set()
    first = RECORDED[0]
    rules = [s for s, o in graph.subject_objects(CPRMV.id)
             if str(o) == first["https://standaarden.open-regels.nl/standards/cprmv/0.4.1#id"]]
    text = first["https://standaarden.open-regels.nl/standards/cprmv/0.4.1#definition"][:40]
    assert any(text in str(graph.value(rule, CPRMV.definition)) for rule in rules)
