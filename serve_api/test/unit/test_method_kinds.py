"""The kinds of RuleMethods: cprmv:methodKind, SKOS concepts instead of subclasses (#69)."""
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, SKOS

from ...src.serve import app, CPRMV, CPRMVMETHODS, CPRMVSERVE
from ...src.utils.method_kinds import (
    has_method_kind,
    method_kinds,
    stated_method_kinds,
    unmatched_method_kinds,
)

client = TestClient(app)
KG = app.cprmvsettings["CPRMVMETHODS_KG"]
KINDS = set(KG.subjects(SKOS.inScheme, CPRMV.MethodKinds))
ECHELONS = set(KG.subjects(SKOS.inScheme, CPRMV.Echelons))

# The echelons each kind of method could refine from and towards, as the per-kind shapes
# of rdf/0.4.4/cprmv.shacl.ttl said before the kinds became concepts (61817f0). The
# registers and ReferenceMethod had PublicationMethod's; SerialisationMethod had no limit.
PUBLICATION = ({"Natural", "Semantic", "Ontologic", "Logic", "Operable"}, {"Operable"})
REFINES_BEFORE = {
    "AnalysisMethod": ({"Natural", "Semantic", "Ontologic"}, {"Natural", "Semantic", "Ontologic"}),
    "FormalisationMethod": ({"Natural", "Semantic", "Ontologic", "Logic"}, {"Logic", "Operable"}),
    "CodificationMethod": ({"Natural", "Semantic", "Ontologic", "Logic"}, {"Operable"}),
    "ExecutionMethod": ({"Natural", "Logic", "Operable"}, {"Operable"}),
    "ExplanationMethod": ({"Natural", "Semantic", "Ontologic", "Logic", "Operable"}, {"Operable"}),
    "TestMethod": ({"Operable"}, {"Support"}),
    "PublicationMethod": PUBLICATION,
    "OrganisationRegister": PUBLICATION,
    "ServiceRegister": PUBLICATION,
    "ReferenceMethod": PUBLICATION,
    "SerialisationMethod": (set(), set()),
}


def echelons(kind, prop):
    """The echelons a kind allows for prop: its own and those of the kinds above it."""
    kinds = method_kinds_of_kind(kind)
    return {str(e).split("#")[1].removesuffix("Echelon") for k in kinds for e in KG.objects(k, prop)}


def method_kinds_of_kind(kind):
    found, todo = set(), [kind]
    while todo:
        k = todo.pop()
        if k not in found:
            found.add(k)
            todo.extend(KG.objects(k, SKOS.broader))
    return found


def test_the_eleven_kinds_and_six_echelons_are_concepts():
    assert {str(k).split("#")[1] for k in KINDS} == set(REFINES_BEFORE)
    assert len(ECHELONS) == 6
    assert (CPRMV.Echelon, None, None) not in KG and (None, None, CPRMV.Echelon) not in KG


def test_every_rule_method_has_a_kind_in_the_scheme():
    for method in KG.subjects(RDF.type, CPRMV.RuleMethod):
        kinds = set(KG.objects(method, CPRMV.methodKind))
        assert kinds, method
        assert kinds <= KINDS, method


def test_no_method_is_typed_with_a_kind():
    assert [(s, k) for k in KINDS for s in KG.subjects(RDF.type, k)] == []


def test_every_method_with_a_python_class_has_a_kind():
    assert [name for name, m in app.cprmvmethods.items() if not method_kinds(KG, m.config)] == []


@pytest.mark.parametrize("kind", sorted(REFINES_BEFORE))
def test_the_echelons_per_kind_are_those_of_the_shapes_before(kind):
    assert (echelons(CPRMV[kind], CPRMV.refinesFrom),
            echelons(CPRMV[kind], CPRMV.refinesTowards)) == REFINES_BEFORE[kind]


def test_every_echelon_refined_is_in_the_scheme():
    refined = set(KG.objects(None, CPRMV.refinesFrom)) | set(KG.objects(None, CPRMV.refinesTowards))
    assert refined and refined <= ECHELONS


def test_regelrecht_has_two_kinds():
    assert set(KG.objects(CPRMVMETHODS.regelrecht, CPRMV.methodKind)) == {
        CPRMV.FormalisationMethod, CPRMV.ExecutionMethod}


def test_method_kinds_follow_broader():
    assert {CPRMV.OrganisationRegister, CPRMV.PublicationMethod} <= method_kinds(KG, CPRMVMETHODS.roo)
    assert method_kinds(KG, CPRMVMETHODS.elinl) == {CPRMV.ReferenceMethod, CPRMV.PublicationMethod}
    assert has_method_kind(KG, CPRMVMETHODS.elinl, CPRMV.PublicationMethod)
    assert not has_method_kind(KG, CPRMVMETHODS.elinl, CPRMV.AnalysisMethod)


def test_method_kinds_follow_the_method_chain():
    # repository-overheid-nl-bwb a frbr-sru, a bwb; frbr-sru a core-web.
    kinds = method_kinds(KG, CPRMVMETHODS["repository-overheid-nl-bwb"])
    assert {CPRMV.PublicationMethod, CPRMV.AnalysisMethod} <= kinds
    # dso a core-api, a core-web: corrected in rdf/0.4.4/methods/core.api (#69).
    assert has_method_kind(KG, CPRMVMETHODS.dso, CPRMV.PublicationMethod)


def test_the_stated_kinds_are_the_nearest_in_the_chain():
    # bwb states its kind; that it is a core-xml (a SerialisationMethod) does not add one.
    assert stated_method_kinds(KG, CPRMVMETHODS.bwb) == {CPRMV.AnalysisMethod}
    # dso states none; of its method nodes core-api states none and sttr a
    # FormalisationMethod. core-web's PublicationMethod is one level further.
    assert stated_method_kinds(KG, CPRMVMETHODS.dso) == {CPRMV.FormalisationMethod}
    assert stated_method_kinds(KG, CPRMVSERVE["core-api"]) == {CPRMV.PublicationMethod}
    assert stated_method_kinds(KG, CPRMVMETHODS.module) == set()


def test_a_chain_with_a_cycle_ends():
    a, b = URIRef("http://example.com/a"), URIRef("http://example.com/b")
    g = Graph()
    g.add((a, RDF.type, b))
    g.add((b, RDF.type, a))
    g.add((b, CPRMV.methodKind, CPRMV.TestMethod))
    g.add((CPRMV.TestMethod, SKOS.broader, CPRMV.TestMethod))
    assert method_kinds(g, a) == {CPRMV.TestMethod}
    assert stated_method_kinds(g, a) == {CPRMV.TestMethod}


def test_publication_methods_find_their_register():
    assert app.cprmvmethods["dso"].service_register == CPRMVMETHODS["dso-service-register"]
    assert app.cprmvmethods["dso_service_register"].organisation_register == CPRMVMETHODS.roo


def test_the_start_up_check_is_quiet_for_the_shipped_methods():
    assert unmatched_method_kinds(KG, app.cprmvmethods) == []


def test_the_start_up_check_reports_a_class_without_its_kind():
    class PublicationMethod:
        config = URIRef("http://example.com/kindless")

    class kindless(PublicationMethod):
        pass

    g = Graph()
    g.add((kindless.config, CPRMV.id, Literal("kindless")))
    assert unmatched_method_kinds(g, {"kindless": kindless()}) == [
        "method kindless (http://example.com/kindless) is a PublicationMethod in Python, "
        "but has no cprmv:methodKind PublicationMethod"
    ]


def test_a_published_rule_set_carries_the_kind_of_its_method(today):
    path = quote("BWBR0015703_2025-07-01_0, Artikel 20, onderdeel a.", safe="")
    graph = Graph().parse(data=client.get(f"/rules/{path}", params={"format": "turtle"}).text,
                          format="turtle")
    (method,) = set(graph.objects(None, CPRMV.hasMethod))
    assert (method, RDF.type, CPRMV.RuleMethod) in graph
    assert set(graph.objects(method, CPRMV.methodKind)) == stated_method_kinds(KG, method)
    assert set(graph.objects(method, CPRMV.methodKind))
