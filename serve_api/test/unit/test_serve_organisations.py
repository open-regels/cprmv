"""/organisations: the organisation registers, read through their method modules (#80)."""
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pyshacl import validate
from rdflib import Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, SKOS

from ...src.serve import app, CPRMV, CPRMVMETHODS
from ...src.utils.errors import BadRequest, CannotAnswer, NotFound
from ...src.utils.paging import HYDRA, Page
from ...src.utils.registers import CV, check_filters, find_page, select_registers, valid_on_date
from .test_shacl_output import SHAPES, VOCABULARY

client = TestClient(app)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

UTRECHT = "https://identifier.overheid.nl/tooi/id/gemeente/gm0344"
# Merged into Haarlemmermeer: its TOOI end date is 2018-12-31.
ENDED = "https://identifier.overheid.nl/tooi/id/gemeente/gm0393"
# Valid on, for the recorded catalogue (21 December 2026).
ON = "2026-12-21"


@pytest.fixture(autouse=True)
def fresh_catalogue():
    # The catalogue is kept in memory for an hour; every test reads the recordings anew.
    sys.modules["roo"].clear_cache()
    yield
    sys.modules["roo"].clear_cache()


def organisations(**params):
    params.setdefault("valid_on", ON)
    return client.get("/organisations", params=params)


def test_a_search_by_part_of_the_name_in_any_case():
    body = organisations(q="UTRECHT").json()
    assert body["total"] == 13
    assert all("utrecht" in e["name"].casefold() for e in body["items"])
    assert UTRECHT in [e["id"] for e in body["items"]]


def test_an_entry_has_the_generic_fields():
    (entry,) = organisations(id=UTRECHT).json()["items"]
    assert entry == {
        "id": UTRECHT,
        "name": "gemeente Utrecht",
        "type": "https://identifier.overheid.nl/tooi/def/ont/Gemeente",
        "register": "roo-catalogus",
        "rules": "/rules/" + quote("ROOURI" + quote(UTRECHT, safe=""), safe=""),
    }


def test_the_catalogue_is_in_the_order_of_its_ids_and_pages_through_it():
    first = organisations(page_size=50).json()
    second = organisations(page=2, page_size=50).json()
    ids = [e["id"] for e in first["items"] + second["items"]]
    assert ids == sorted(ids) and len(set(ids)) == 100
    assert first["next"] == f"/organisations?valid_on={ON}&page=2&page_size=50"
    assert second["previous"] == f"/organisations?valid_on={ON}&page=1&page_size=50"


def test_a_page_links_in_a_link_header():
    response = organisations(q="utrecht", page_size=5)
    assert response.headers["link"] == (
        f'</organisations?q=utrecht&valid_on={ON}&page=1&page_size=5>; rel="first", '
        f'</organisations?q=utrecht&valid_on={ON}&page=2&page_size=5>; rel="next", '
        f'</organisations?q=utrecht&valid_on={ON}&page=3&page_size=5>; rel="last"')


def test_an_organisation_that_ended_is_left_out_on_a_later_date():
    assert organisations(id=ENDED).json()["total"] == 0
    assert organisations(id=ENDED, valid_on="2018-12-31").json()["total"] == 1


def test_an_organisation_that_had_not_begun_is_left_out_on_an_earlier_date():
    # Dijk en Waard began on 1 January 2022.
    dijk_en_waard = "https://identifier.overheid.nl/tooi/id/gemeente/gm1980"
    assert organisations(id=dijk_en_waard).json()["total"] == 1
    assert organisations(id=dijk_en_waard, valid_on="2021-12-31").json()["total"] == 0


def test_valid_on_defaults_to_today():
    assert valid_on_date(None) == date.today()


def test_a_page_past_the_last_is_empty():
    body = organisations(q="utrecht", page=9).json()
    assert body["items"] == [] and body["total"] == 13


# Which registers a request reads.

def test_without_register_every_organisation_register_is_read_and_the_others_are_skipped():
    body = organisations(q="utrecht").json()
    assert {e["register"] for e in body["items"]} == {"roo-catalogus"}
    # roo and roo-uri look one organisation up; they do not list a catalogue.
    assert {s["register"] for s in body["skipped"]} == {"roo", "roo-uri"}
    assert all(s["reason"] for s in body["skipped"])


def test_a_register_can_be_asked_for_by_its_id():
    body = organisations(register="roo-catalogus", q="utrecht").json()
    assert body["total"] == 13 and "skipped" not in body


def test_a_register_that_cannot_answer_is_a_bad_request_when_asked_for():
    response = organisations(register="roo")
    assert response.status_code == 400
    assert "catalogue" in response.json()["error"]


def test_a_register_the_instance_does_not_have_is_not_found():
    response = organisations(register="nope")
    assert response.status_code == 404
    assert "roo-catalogus" in response.json()["error"]


def test_a_method_of_another_kind_is_not_a_register():
    assert organisations(register="bwb").status_code == 404


# The filters a register declares.

def test_a_register_filters_on_the_filters_it_declares():
    body = organisations(register="roo-catalogus", type="Gemeente", page_size=1).json()
    assert body["total"] == 342
    assert organisations(register="roo-catalogus", type="https://identifier.overheid.nl/tooi/def/ont/Provincie").json()["total"] == 12
    (entry,) = organisations(register="roo-catalogus", code="GM0344").json()["items"]
    assert entry["id"] == UTRECHT


def test_a_register_s_own_filter_needs_that_register():
    response = organisations(type="Gemeente")
    assert response.status_code == 400
    assert "register=" in response.json()["error"]


def test_a_filter_the_register_does_not_declare_is_a_bad_request():
    response = organisations(register="roo-catalogus", colour="blue")
    assert response.status_code == 400
    assert "code, type" in response.json()["error"]


def test_the_filters_are_shown_with_the_method():
    graph = Graph().parse(data=client.get("/0.4.4/methods/roo-catalogus", params={"format": "turtle"}).text, format="turtle")
    serve = "https://cprmv.open-regels.nl/0.4.4/serve-api/"
    names = {str(graph.value(f, URIRef(serve + "name"))) for f in graph.objects(CPRMVMETHODS["roo-catalogus"], URIRef(serve + "filter"))}
    assert names == {"type", "code"}


@pytest.mark.parametrize("params, status", [
    ({"valid_on": "21-12-2026"}, 400), ({"page": 0}, 400), ({"page_size": 501}, 400), ({"format": "csv"}, 400)])
def test_a_bad_parameter_is_a_bad_request(params, status):
    assert organisations(**params).status_code == status


def test_a_register_that_cannot_be_read_is_a_bad_gateway(answers):
    answers({("GET", "https://api-organisaties.overheid.nl/v1/overheidsorganisaties"): {"error": "URLError", "reason": "refused"}})
    response = organisations(q="utrecht")
    assert response.status_code == 502


# The RDF formats.

def test_an_rdf_page_is_a_hydra_collection_of_one_catalog_per_register():
    text = organisations(q="utrecht", page_size=5, format="turtle").text
    graph = Graph().parse(data=text, format="turtle", publicID="https://cprmv.example/")
    (answer,) = graph.subjects(RDF.type, HYDRA.Collection)
    assert int(graph.value(answer, HYDRA.totalItems)) == 13
    (catalog,) = graph.objects(answer, HYDRA.member)
    assert (catalog, RDF.type, CPRMV.OrganisationCatalog) in graph
    assert graph.value(catalog, CPRMV.hasMethod) == CPRMVMETHODS["roo-catalogus"]
    members = list(Collection(graph, graph.value(catalog, CPRMV.hasPart)))
    assert len(members) == 5
    assert all((m, RDF.type, CV.PublicOrganisation) in graph for m in members)
    view = graph.value(answer, HYDRA.view)
    assert str(graph.value(view, HYDRA.next)).endswith("page=2&page_size=5")


def test_an_organisation_in_rdf_has_its_name_and_type():
    graph = Graph().parse(data=organisations(id=UTRECHT, format="turtle").text, format="turtle",
                          publicID="https://cprmv.example/")
    org = URIRef(UTRECHT)
    assert graph.value(org, SKOS.prefLabel) == Literal("gemeente Utrecht", lang="nl")
    assert (org, RDF.type, URIRef("https://identifier.overheid.nl/tooi/def/ont/Gemeente")) in graph


@pytest.mark.parametrize("params", [{"q": "utrecht", "page_size": 5}, {"q": "no such organisation"}])
def test_an_rdf_page_conforms_to_the_shapes_on_its_own(params):
    graph = Graph().parse(data=organisations(format="turtle", **params).text, format="turtle",
                          publicID="https://cprmv.example/")
    conforms, _, text = validate(graph, shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]


@pytest.mark.parametrize("fmt", ["json-ld", "xml", "n3"])
def test_a_page_serialises_in_every_rdf_format(fmt):
    response = organisations(q="utrecht", format=fmt)
    assert response.status_code == 200
    Graph().parse(data=response.text, format=fmt, publicID="https://cprmv.example/")


# The whole register as a rule set on /rules: stable ids.

def test_the_rule_set_of_the_register_names_each_organisation_by_its_tooi_uri(today):
    body = client.get("/rules/ROO_2026-12-21_1", params={"page_size": 3}).json()
    assert body["total"] == 1449
    ids = list(body[str(CPRMV.hasPart)])
    assert ids == sorted(ids) and all(i.startswith("https://identifier.overheid.nl/tooi/id/") for i in ids)


def test_one_organisation_of_the_register_by_its_tooi_uri(today):
    response = client.get("/rules/" + quote(f"ROO_2026-12-21_1,{UTRECHT}", safe=""))
    (part,) = response.json()[str(CPRMV.hasPart)].values()
    assert part[str(CPRMV.id)] == UTRECHT


# Paging over several registers, without a source.

class Listed:
    def __init__(self, name, n, declared=()):
        self.name, self.n, self.declared, self.asked = name, n, set(declared), []

    def count(self, filters):
        return self.n

    def find(self, filters, offset, limit):
        self.asked.append((offset, limit))
        return [{"id": f"{self.name}{i}", "register": self.name} for i in range(offset, min(offset + limit, self.n))], self.n

    def declared_filters(self):
        return self.declared


class Lookup(Listed):
    def count(self, filters):
        raise CannotAnswer("only looks up")


def test_a_page_over_two_registers_asks_each_only_for_its_slice():
    a, b = Listed("a", 3), Listed("b", 4)
    entries, total, skipped = find_page([("a", a), ("b", b)], True, {}, Page(2, 2))
    assert [e["id"] for e in entries] == ["a2", "b0"] and total == 7 and skipped == []
    assert a.asked == [(2, 1)] and b.asked == [(0, 1)]


def test_a_register_without_entries_on_the_page_is_not_asked():
    a, b = Listed("a", 3), Listed("b", 4)
    find_page([("a", a), ("b", b)], True, {}, Page(1, 2))
    assert b.asked == []


def test_an_aggregated_page_skips_a_register_that_cannot_answer():
    entries, total, skipped = find_page([("l", Lookup("l", 0)), ("a", Listed("a", 1))], True, {}, Page(1, 5))
    assert total == 1 and skipped == [{"register": "l", "reason": "only looks up"}]


def test_a_selected_register_that_cannot_answer_raises():
    with pytest.raises(CannotAnswer):
        find_page([("l", Lookup("l", 0))], False, {}, Page(1, 5))


def test_registers_asked_for_twice_are_read_once():
    a = Listed("a", 1)
    assert select_registers([("a", a)], ["a", "a"]) == ([("a", a)], False)


def test_an_unknown_register_is_not_found():
    with pytest.raises(NotFound):
        select_registers([("a", Listed("a", 1))], ["b"])


def test_own_filters_need_exactly_one_register_that_declares_them():
    a = Listed("a", 1, declared=["kind"])
    check_filters([("a", a)], False, {"kind": "x"})
    check_filters([("a", a)], True, {})
    with pytest.raises(BadRequest):
        check_filters([("a", a)], True, {"kind": "x"})
    with pytest.raises(BadRequest):
        check_filters([("a", a), ("b", Listed("b", 1))], False, {"kind": "x"})


@pytest.mark.parametrize("value, absolute", [
    ("https://identifier.overheid.nl/tooi/id/gemeente/gm0344", True), ("urn:isbn:0451450523", True),
    ("nl.imow-gm0344.activiteit.Dakkapel", False), ("mailto:", False)])
def test_which_ids_name_their_node_in_rdf(value, absolute):
    from ...src.utils.registers import is_absolute_iri
    assert is_absolute_iri(value) is absolute


# One organisation as CPOV (#80, the CPSV editor's request).

def one_organisation(**params):
    text = organisations(id=UTRECHT, format="turtle", **params).text
    return Graph().parse(data=text, format="turtle", publicID="https://cprmv.example/")


def test_one_organisation_has_its_homepage_contact_point_and_jurisdiction():
    from rdflib.namespace import DCTERMS, FOAF
    graph = one_organisation()
    org = URIRef(UTRECHT)
    assert graph.value(org, FOAF.homepage) == URIRef("https://www.utrecht.nl")
    assert graph.value(org, DCTERMS.spatial) == URIRef("http://publications.europa.eu/resource/authority/country/NLD")
    point = graph.value(org, CV.contactPoint)
    assert (point, RDF.type, CV.ContactPoint) in graph
    assert str(graph.value(point, CV.email)) == "Gemeente@utrecht.nl"
    assert str(graph.value(point, CV.telephone)) == "(014) 030"
    # Utrecht's only contact form is the Omgevingsloket's, not a general one.
    assert graph.value(point, CV.contactPage) is None


def test_one_organisation_in_cpov_conforms_to_the_shapes_on_its_own():
    conforms, _, text = validate(one_organisation(), shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]


def test_a_list_is_not_described_beyond_its_entries(sources):
    graph = Graph().parse(data=organisations(q="utrecht", format="turtle").text, format="turtle",
                          publicID="https://cprmv.example/")
    assert (None, CV.contactPoint, None) not in graph
    assert not any(r.url.endswith("/contact") for r in sources.requests)


def test_an_organisation_without_a_contact_record_has_only_its_jurisdiction(answers):
    from rdflib.namespace import DCTERMS, FOAF
    base = "https://api-organisaties.overheid.nl/v1/overheidsorganisaties"
    contact = f"{base}/{quote(UTRECHT, safe='')}/contact"
    answers({
        ("GET", base): (FIXTURES / "roo/catalogue.body.json").read_bytes(),
        ("GET", sys.modules["roo"].TOOI_DATES_URL): (FIXTURES / "roo/tooi-dates.body.json").read_bytes(),
        ("GET", contact): {"error": "HTTPError", "status": 404, "reason": "Not Found"},
    })
    graph = one_organisation()
    org = URIRef(UTRECHT)
    assert graph.value(org, FOAF.homepage) is None and graph.value(org, CV.contactPoint) is None
    assert graph.value(org, DCTERMS.spatial) is not None


def test_a_contact_record_that_cannot_be_read_is_a_bad_gateway(answers):
    base = "https://api-organisaties.overheid.nl/v1/overheidsorganisaties"
    answers({
        ("GET", base): (FIXTURES / "roo/catalogue.body.json").read_bytes(),
        ("GET", sys.modules["roo"].TOOI_DATES_URL): (FIXTURES / "roo/tooi-dates.body.json").read_bytes(),
        ("GET", f"{base}/{quote(UTRECHT, safe='')}/contact"): {"error": "HTTPError", "status": 500, "reason": "Error"},
    })
    assert organisations(id=UTRECHT, format="turtle").status_code == 502


@pytest.mark.parametrize("items, first, value", [
    ([{"label": "Omgevingsloket", "url": "a"}], False, None),
    ([{"label": "Omgevingsloket", "url": "a"}], True, "a"),
    ([{"label": "x", "url": "a"}, {"label": "Algemeen", "url": "b"}], False, "b"),
    (None, True, None)])
def test_the_general_contact_detail(items, first, value):
    assert sys.modules["roo"].general(items, "url", first=first) == value
