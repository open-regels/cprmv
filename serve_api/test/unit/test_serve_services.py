"""/services: the service registers, read through their method modules (#80)."""
import sys
from datetime import date
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pyshacl import validate
from rdflib import Graph, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS

from ...src.serve import app, CPRMV, CPRMVMETHODS
from ...src.utils.paging import HYDRA
from ...src.utils.registers import CV
from .test_shacl_output import SHAPES, VOCABULARY

client = TestClient(app)

UTRECHT = "https://identifier.overheid.nl/tooi/id/gemeente/gm0344"
UTRECHT_OIN = "00000001002220647000"
DAKKAPEL = "nl.imow-gm0344.activiteit.Dakkapel"
ON = "2026-12-21"
# The DSO methods pass the caller's key on; the recordings answer without looking at it.
KEY = {"x-api-key": "a-key-of-the-caller"}


@pytest.fixture(autouse=True)
def fresh_registers():
    # Both registers keep what they read for an hour; every test reads the recordings anew.
    for name in ("dso", "roo"):
        sys.modules[name].clear_cache()
    yield
    for name in ("dso", "roo"):
        sys.modules[name].clear_cache()


def services(headers=KEY, **params):
    params.setdefault("valid_on", ON)
    return client.get("/services", params=params, headers=headers)


def test_the_services_of_an_organisation_by_its_tooi_uri():
    body = services(organisation=UTRECHT).json()
    # 171 rule sets of Utrecht on 21 December 2026, about 93 activities.
    assert body["total"] == 93 == len(body["items"])
    ids = [e["id"] for e in body["items"]]
    assert ids == sorted(ids) and DAKKAPEL in ids


def test_every_rule_set_of_the_organisation_is_in_one_service():
    every = services(organisation=UTRECHT).json()["items"]
    assert sum(len(e["rulesets"]) for e in every) == 171


def test_an_entry_names_its_organisation_and_its_rule_sets():
    (entry,) = services(organisation=UTRECHT, id=DAKKAPEL).json()["items"]
    assert entry == {
        "id": DAKKAPEL,
        "name": None,
        "type": None,
        "register": "dso-service-register",
        "rules": None,
        "organisation": UTRECHT,
        "rulesets": ["DSO_40346_2026-12-21_1"],
    }


def test_an_organisation_by_its_oin_is_named_by_its_tooi_uri():
    (entry,) = services(organisation=UTRECHT_OIN, id=DAKKAPEL).json()["items"]
    assert entry["organisation"] == UTRECHT


def test_q_searches_the_code_of_the_activity():
    body = services(organisation=UTRECHT, q="DAKKAPEL").json()
    assert [e["id"] for e in body["items"]] == [DAKKAPEL]


def test_services_page_with_links():
    response = services(organisation=UTRECHT, page=2, page_size=10)
    body = response.json()
    assert len(body["items"]) == 10 and body["last"].endswith("page=10&page_size=10")
    assert 'rel="prev"' in response.headers["link"] and 'rel="next"' in response.headers["link"]


def test_without_an_organisation_the_dso_is_skipped():
    # The service model repository lists its services without one (#113).
    body = services().json()
    assert [e["register"] for e in body["items"]] == ["git-service-repository"]
    assert body["skipped"] == [{"register": "dso-service-register",
                                "reason": "The DSO lists services per organisation: give organisation=, an IRI or an OIN."}]


def test_without_an_organisation_the_dso_asked_for_is_a_bad_request():
    response = services(register="dso-service-register")
    assert response.status_code == 400
    assert "organisation=" in response.json()["error"]


def test_without_a_key_the_dso_is_skipped():
    body = services(headers={}, organisation=UTRECHT).json()
    assert body["total"] == 0 and "x-api-key" in body["skipped"][0]["reason"]


def test_without_a_key_the_dso_asked_for_is_unauthorised():
    assert services(headers={}, register="dso-service-register", organisation=UTRECHT).status_code == 401


def test_an_organisation_without_an_oin_is_not_found():
    response = services(register="dso-service-register", organisation="https://example.org/no-organisation")
    assert response.status_code == 404


def test_the_dso_list_that_cannot_be_read_is_a_bad_gateway(answers):
    roo = "https://api-organisaties.overheid.nl/v1/overheidsorganisaties/identificatie-uitgebreid?oin=" + UTRECHT_OIN
    answers({("GET", roo): {"error": "URLError", "reason": "refused"}})
    assert services(organisation=UTRECHT_OIN).status_code == 502


def test_an_organisation_register_is_not_a_service_register():
    assert services(register="roo-catalogus", organisation=UTRECHT).status_code == 404


# The RDF formats.

def test_an_rdf_page_names_the_competent_authority_and_the_rule_sets():
    graph = Graph().parse(data=services(organisation=UTRECHT, id=DAKKAPEL, format="turtle").text,
                          format="turtle", publicID="https://cprmv.example/")
    (answer,) = graph.subjects(RDF.type, HYDRA.Collection)
    (catalog,) = graph.objects(answer, HYDRA.member)
    assert (catalog, RDF.type, CPRMV.ServiceCatalog) in graph
    assert graph.value(catalog, CPRMV.hasMethod) == CPRMVMETHODS["dso-service-register"]
    (service,) = Collection(graph, graph.value(catalog, CPRMV.hasPart))
    # The activity code is no IRI, and every municipality's service of it shares the code.
    assert str(graph.value(service, CPRMV.id)) == DAKKAPEL and not isinstance(service, URIRef)
    assert graph.value(service, CV.hasCompetentAuthority) == URIRef(UTRECHT)
    assert graph.value(service, RDFS.seeAlso) == URIRef(
        "https://cprmv.example/rules/" + quote("DSO_40346_2026-12-21_1", safe=""))


@pytest.mark.parametrize("params", [{"organisation": UTRECHT, "page_size": 5}, {}])
def test_an_rdf_page_conforms_to_the_shapes_on_its_own(params):
    graph = Graph().parse(data=services(format="turtle", **params).text, format="turtle",
                          publicID="https://cprmv.example/")
    conforms, _, text = validate(graph, shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]


# The reverse lookups of the ServiceRegister interface.

def register():
    return app.cprmvmethods["dso_service_register"]


def with_key():
    token = app.current_request_headers.set({"x-api-key": "a-key-of-the-caller"})
    return token


def test_the_services_of_an_organisation_through_the_interface(monkeypatch):
    from OrganisationRegister import AcknowledgedOrganisation
    # dso asks the DSO for the services valid on date.today(), and the recording is of
    # 21 December 2026. The today fixture fixes datetime.now(), which dso does not read.
    monkeypatch.setattr(sys.modules["dso"], "date", type("D", (), {"today": staticmethod(lambda: date(2026, 12, 21))}))
    token = with_key()
    try:
        found = register().get_services_by_organisation(AcknowledgedOrganisation(UTRECHT))
    finally:
        app.current_request_headers.reset(token)
    assert len(found) == 93 and found[0].get_organisation().ref == UTRECHT


def test_the_rule_sets_of_a_service_through_the_interface(monkeypatch):
    from ServiceRegister import AcknowledgedService
    monkeypatch.setattr(sys.modules["dso"], "date", type("D", (), {"today": staticmethod(lambda: date(2026, 12, 21))}))
    token = with_key()
    try:
        assert register().get_rulesets_by_service(AcknowledgedService(DAKKAPEL, UTRECHT)) == ["DSO_40346_2026-12-21_1"]
        assert register().get_rulesets_by_service(AcknowledgedService("nl.imow-gm0344.activiteit.None", UTRECHT)) == []
    finally:
        app.current_request_headers.reset(token)


def test_an_organisation_register_that_knows_no_other_identifiers():
    from OrganisationRegister import OrganisationRegister
    assert OrganisationRegister().identifier_of(UTRECHT, "oin") is None
    assert OrganisationRegister().organisation_with("oin", UTRECHT_OIN) is None


def test_roo_converts_only_tooi_uris():
    assert app.cprmvmethods["roo"].identifier_of("https://example.org/x", "oin") is None
