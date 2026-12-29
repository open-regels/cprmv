"""The PRA's methods: its explanation methods, pra-explanation and pra-qa (#115), and its
decision binding, pra-binding.

They are defined, not implemented: a rule set of either is published by the method that
holds it. The CPSV editor publishes them in a service's package in a service model
repository, so the git method serves them, and its answers describe the method from the
API's own knowledge.
"""
import subprocess
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pyshacl import validate
from rdflib import Graph, URIRef
from rdflib.namespace import RDF

from ...src.serve import app, CPRMV, CPRMVMETHODS
from .test_methods_git import URL, commit
from .test_shacl_output import SHAPES, VOCABULARY
from ..conftest import FIXTURES

client = TestClient(app)
KG = app.cprmvsettings["CPRMVMETHODS_KG"]

EXPLANATION = CPRMVMETHODS["pra-explanation"]
QA = CPRMVMETHODS["pra-qa"]
BINDING = CPRMVMETHODS["pra-binding"]
DESCRIPTION = "PS_pv24_thuisbatterij_2026-03-01_2"
EXPL = "EXPL_thuisbatterij-nl_PLACEHOLDER_2026-03-01_1"
PROPOSED = "https://standaarden.open-regels.nl/standards/cprmv/proposed#"


def acknowledged(value_list):
    return set(KG.items(KG.value(CPRMVMETHODS[value_list], CPRMVMETHODS.acknowledged)))


@pytest.mark.parametrize("method, name", [(EXPLANATION, "pra-explanation"), (QA, "pra-qa")])
def test_both_methods_are_explanation_methods(method, name):
    assert (method, RDF.type, CPRMV.RuleMethod) in KG
    assert set(KG.objects(method, CPRMV.methodKind)) == {CPRMV.ExplanationMethod}
    assert {str(i) for i in KG.objects(method, CPRMV.id)} == {name}


def test_both_are_acknowledged_rule_methods_and_explanation_methods():
    assert {EXPLANATION, QA} <= acknowledged("rulemethods")
    assert acknowledged("explanationmethods") == {EXPLANATION, QA}


def test_the_binding_is_an_acknowledged_execution_method():
    assert (BINDING, RDF.type, CPRMV.RuleMethod) in KG
    assert set(KG.objects(BINDING, CPRMV.methodKind)) == {CPRMV.ExecutionMethod}
    assert {str(i) for i in KG.objects(BINDING, CPRMV.id)} == {"pra-binding"}
    assert BINDING in acknowledged("rulemethods")
    assert BINDING in acknowledged("executionmethods")
    assert BINDING not in acknowledged("explanationmethods")


def test_the_module_lists_all_three():
    module = CPRMVMETHODS.pra
    assert list(KG.items(KG.value(module, CPRMVMETHODS.hasMethods))) == [EXPLANATION, QA, BINDING]


def test_methods_lists_all_three():
    graph = Graph().parse(data=client.get("/methods", params={"format": "turtle"}).text, format="turtle")
    assert {EXPLANATION, QA, BINDING} <= set(graph.subjects(RDF.type, CPRMV.RuleMethod))


@pytest.fixture
def renamed_repository(tmp_path, monkeypatch, git_repositories):
    """The recorded repository, with the explanation rule sets naming this module's method
    in place of the editor's proposed term, as the editor writes them after #115."""
    work = tmp_path / "repository"
    subprocess.run(["git", "clone", "-q", "-b", "main", str(FIXTURES / "git" / "service-repository.bundle"),
                    str(work)], check=True)
    renamed = {}
    for path in work.rglob("EXPL_*.ttl"):
        text = path.read_text(encoding="utf-8")
        renamed[path.relative_to(work).as_posix()] = (
            text.replace("cprmvp:pra-explanation", "cprmvmethods:pra-explanation"))
    commit(work, renamed, "name the PRA's explanation method")
    listed = tmp_path / "mirrors.json"
    listed.write_text('{"%s": "%s"}' % (URL, work.as_posix()), encoding="utf-8")
    monkeypatch.setenv(git_repositories.MIRRORS_VARIABLE, str(listed))
    git_repositories.clear_cache()
    return work


def explanation():
    response = client.get("/rules/" + quote(f"{DESCRIPTION},{EXPL}", safe=","), params={"format": "turtle"})
    assert response.status_code == 200, response.text[:500]
    return Graph().parse(data=response.text, format="turtle")


def test_an_explanation_rule_set_names_and_describes_the_method(renamed_repository):
    graph = explanation()
    ruleset = URIRef(f"https://cprmv.open-regels.nl/rules/{EXPL}")
    assert graph.value(ruleset, CPRMV.hasMethod) == EXPLANATION
    assert (EXPLANATION, CPRMV.methodKind, CPRMV.ExplanationMethod) in graph
    assert {str(i) for i in graph.objects(EXPLANATION, CPRMV.id)} == {"pra-explanation"}
    assert not any(str(o).startswith(PROPOSED + "pra-") for o in graph.objects())


def test_the_method_of_an_explanation_rule_set_conforms_to_the_shapes(renamed_repository):
    _, report, _ = validate(explanation(), shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    sh = "http://www.w3.org/ns/shacl#"
    focus = set(report.objects(None, URIRef(sh + "focusNode")))
    assert EXPLANATION not in focus
