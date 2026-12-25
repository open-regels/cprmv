"""Paging the parts of a rule on /rules (#80)."""
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pyshacl import validate
from rdflib import Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, XSD

from ...src.serve import app, CPRMV
from ...src.utils.errors import ApiError
from ...src.utils.paging import (
    HYDRA, MAX_PAGE_SIZE, Page, link_header, page_links, requested_page,
)
from .test_shacl_output import SHAPES, VOCABULARY

client = TestClient(app)

# 11 parts at the top: the chapters and the closing parts of the Participatiewet.
BWB = "BWBR0015703_2025-07-01_0"
# 19 parts: the fields of one organisation in ROO.
ROO = "ROO.organisatiecode=gm1926_2026-01-01_1"


def rules(path, **params):
    return client.get(f"/rules/{quote(path, safe='')}", params=params)


def part_ids(body):
    return list(body[str(CPRMV.hasPart)])


def test_an_answer_without_paging_holds_every_part_and_states_the_total(today):
    response = rules(BWB)
    body = response.json()
    assert len(part_ids(body)) == body["total"] == 11
    assert "page" not in body and "next" not in body
    assert "link" not in response.headers


def test_a_page_holds_its_slice_of_the_parts_in_order(today):
    every = part_ids(rules(BWB).json())
    body = rules(BWB, page=2, page_size=3).json()
    assert part_ids(body) == every[3:6]
    assert (body["total"], body["page"], body["page_size"]) == (11, 2, 3)


def test_a_page_links_to_the_others_in_the_answer_and_the_link_header(today):
    response = rules(BWB, page=2, page_size=3)
    body = response.json()
    base = f"/rules/{quote(BWB, safe='')}"
    assert body["first"] == f"{base}?page=1&page_size=3"
    assert body["previous"] == f"{base}?page=1&page_size=3"
    assert body["next"] == f"{base}?page=3&page_size=3"
    assert body["last"] == f"{base}?page=4&page_size=3"
    assert response.headers["link"] == (
        f'<{base}?page=1&page_size=3>; rel="first", <{base}?page=1&page_size=3>; rel="prev", '
        f'<{base}?page=3&page_size=3>; rel="next", <{base}?page=4&page_size=3>; rel="last"')


def test_the_last_page_has_no_next_and_the_first_no_previous(today):
    first = rules(BWB, page=1, page_size=5).json()
    last = rules(BWB, page=3, page_size=5).json()
    assert first["previous"] is None and first["next"] is not None
    assert last["next"] is None and len(part_ids(last)) == 1


def test_a_page_size_alone_asks_for_page_1_and_a_page_alone_for_100_parts(today):
    assert rules(BWB, page_size=4).json()["page"] == 1
    body = rules(BWB, page=1).json()
    assert body["page_size"] == 100 and len(part_ids(body)) == 11


def test_a_page_past_the_last_is_not_found_and_names_the_end(today):
    # An empty page would be a rule set without rules, which the shapes refuse.
    response = rules(BWB, page=4, page_size=5)
    assert response.status_code == 404
    body = response.json()
    assert body["total"] == 11
    assert body["last"] == f"/rules/{quote(BWB, safe='')}?page=3&page_size=5"


def test_a_path_into_a_rule_pages_the_parts_of_that_rule(today):
    body = rules(f"{BWB}, Hoofdstuk 2", page_size=2).json()
    (chapter,) = body[str(CPRMV.hasPart)].values()
    assert len(chapter[str(CPRMV.hasPart)]) == 2
    assert body["total"] == 3


def test_the_links_keep_the_other_parameters_and_the_encoded_path(today):
    body = rules(f"{BWB}, Hoofdstuk 2", page_size=2, format="cprmv-json").json()
    assert body["next"] == f"/rules/{quote(BWB + ', Hoofdstuk 2', safe='')}?format=cprmv-json&page=2&page_size=2"


@pytest.mark.parametrize("params", [{"page": 0}, {"page": -1}, {"page_size": 0}, {"page_size": MAX_PAGE_SIZE + 1}])
def test_a_page_out_of_range_is_a_bad_request(params):
    response = rules(BWB, **params)
    assert response.status_code == 400
    assert "error" in response.json()


def test_an_rdf_answer_states_the_total_with_hydra(today):
    graph = Graph().parse(data=rules(BWB, format="turtle").text, format="turtle")
    ruleset = graph.value(None, CPRMV.id, Literal(BWB, lang="nl"))
    assert graph.value(ruleset, HYDRA.totalItems) == Literal(11, datatype=XSD.nonNegativeInteger)
    assert graph.value(ruleset, HYDRA.view) is None


def test_an_rdf_page_has_a_hydra_view_with_its_links(today):
    text = rules(ROO, format="turtle", page=2, page_size=5).text
    graph = Graph().parse(data=text, format="turtle", publicID="https://cprmv.example/")
    ruleset = graph.value(None, CPRMV.id, Literal(ROO, lang="nl"))
    assert len(list(Collection(graph, graph.value(ruleset, CPRMV.hasPart)))) == 5
    view = graph.value(ruleset, HYDRA.view)
    assert (view, RDF.type, HYDRA.PartialCollectionView) in graph
    page = f"https://cprmv.example/rules/{quote(ROO, safe='')}?format=turtle&page="
    assert {p: str(graph.value(view, p)) for p in (HYDRA.first, HYDRA.previous, HYDRA.next, HYDRA.last)} == {
        HYDRA.first: page + "1&page_size=5", HYDRA.previous: page + "1&page_size=5",
        HYDRA.next: page + "3&page_size=5", HYDRA.last: page + "4&page_size=5"}


@pytest.mark.parametrize("fmt", ["json-ld", "xml", "n3"])
def test_a_page_serialises_in_every_rdf_format(today, fmt):
    response = rules(ROO, format=fmt, page=1, page_size=5)
    assert response.status_code == 200
    graph = Graph().parse(data=response.text, format=fmt, publicID="https://cprmv.example/")
    assert (None, HYDRA.view, None) in graph


@pytest.mark.parametrize("page", [1, 4])
def test_a_page_conforms_to_the_shapes_on_its_own(today, page):
    graph = Graph().parse(data=rules(ROO, format="turtle", page=page, page_size=5).text,
                          format="turtle", publicID="https://cprmv.example/")
    conforms, _, text = validate(graph, shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]


# The rules of paging, without a rule set.

def test_no_page_is_asked_without_page_or_page_size():
    assert requested_page(None, None) is None


def test_a_bad_request_names_the_parameter():
    with pytest.raises(ApiError, match="page_size") as raised:
        requested_page(1, MAX_PAGE_SIZE + 1)
    assert raised.value.http_status == 400


def test_an_empty_list_has_one_page():
    links = page_links("/rules/X", [], Page(1, 10), 0)
    assert links["last"] == links["first"] and "next" not in links and "previous" not in links


def test_the_link_header_uses_the_registered_relations():
    links = page_links("/rules/X", [("format", "turtle")], Page(2, 1), 3)
    assert link_header(links) == (
        '</rules/X?format=turtle&page=1&page_size=1>; rel="first", '
        '</rules/X?format=turtle&page=1&page_size=1>; rel="prev", '
        '</rules/X?format=turtle&page=3&page_size=1>; rel="next", '
        '</rules/X?format=turtle&page=3&page_size=1>; rel="last"')


def test_a_page_of_a_rule_without_parts_is_empty():
    from ...src.utils.paging import page_the_parts
    graph = Graph()
    assert page_the_parts(graph, URIRef("https://cprmv.example/r"), Page(1, 10)) == 0
