"""/rules/{rule_id_path}: one recorded rule set per source, in each format."""
import json
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Literal

from ...src.serve import app, CPRMV

client = TestClient(app)

BWB = "BWBR0015703_2025-07-01_0"
CVDR = "CVDR677883"
FMX4 = "CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2"
DMN = "DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1"
CASES = {
    "bwb": (f"{BWB}, Artikel 20, onderdeel a.", BWB, "onderdeel a."),
    "cvdr": (f"{CVDR}, Artikel 5", "CVDR677883_1", "Artikel 5."),
    # A FMX4 rule set also has the file name of the document as an id; the article id
    # has the publication's no-break space, which the path matches by ignoring it.
    "fmx4": (f"{FMX4}, Artikel 1", "32018R1805.NLD.fmx4.L_2018303NL.01000101.doc.xml", "Artikel\xa01"),
    "dmn": (f"{DMN}, LiteralExpression_2021", DMN, "LiteralExpression_2021"),
}


def rules(path, **params):
    return client.get(f"/rules/{quote(path, safe='')}", params=params)


def ids(graph):
    return {str(o) for o in graph.objects(None, CPRMV.id)}


@pytest.mark.parametrize("source", CASES)
@pytest.mark.parametrize("fmt", ["turtle", "json-ld"])
def test_a_rule_set_in_an_rdf_format(today, source, fmt):
    path, ruleset, rule = CASES[source]
    response = rules(path, format=fmt)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    graph = Graph().parse(data=response.text, format=fmt)
    assert {ruleset, rule} <= ids(graph)
    assert (None, CPRMV.hasMethod, None) in graph


@pytest.mark.parametrize("source", CASES)
def test_a_rule_set_in_the_default_format(today, source):
    path, ruleset, rule = CASES[source]
    body = rules(path).json()
    # Several ids are a list (#117): FMX4's file name and the id the rule set was asked by.
    assert ruleset in [body[str(CPRMV.id)]] or ruleset in body[str(CPRMV.id)]
    assert str(CPRMV.hasPart) in body


def test_every_value_of_a_property_is_in_the_default_format(today):
    # One value replaced the other before (#117); now both, in a fixed order.
    body = rules(f"{FMX4}, Artikel 1").json()
    assert body[str(CPRMV.id)] == sorted([FMX4, "32018R1805.NLD.fmx4.L_2018303NL.01000101.doc.xml"])


def test_the_rule_path_selects_the_sub_rule(today):
    # The rule the path ends at becomes the only part of the rule set.
    body = rules(f"{BWB}, Artikel 20, onderdeel a.").json()
    (part,) = body[str(CPRMV.hasPart)].values()
    assert part[str(CPRMV.id)] == "onderdeel a."
    assert part[str(CPRMV.definition)].startswith("een alleenstaande")


def test_unformat_adds_the_named_values_to_the_rule(today):
    body = rules(f"{BWB}, Artikel 20, onderdeel a.", unformat="{situatie:param_value}: € {norm:param_value};").json()
    (part,) = body[str(CPRMV.hasPart)].values()
    values = {key.rsplit("/", 1)[-1].rsplit("#", 1)[-1]: value for key, value in part.items()}
    assert values["situatie"].startswith("een alleenstaande")
    assert values["rulesetid"] == BWB


def test_a_rule_set_without_a_version_finds_the_one_in_force_today(today, sources):
    body = rules("BWBR0015703, Artikel 20").json()
    assert body[str(CPRMV.id)] == "BWBR0015703_2026-07-01_0"
    assert "geldigheidsdatum=2026-12-01" in sources.requests[0].url


def test_a_running_api_uses_todays_date(today, sources):
    # Review Focus 1. No recording exists for the 2nd; the request made proves the
    # date moved on. The date is read per request (PublicationMethod.interpret_publication_id).
    rules("BWBR0015703, Artikel 20")
    today("2026-12-02")
    rules("BWBR0015703, Artikel 20")
    assert "geldigheidsdatum=2026-12-02" in sources.requests[-1].url


def test_an_unknown_rule_path_finds_no_rules(today):
    assert rules(f"{BWB}, Artikel 999").text == "No rules found for given path..."


def test_an_unknown_method_is_an_error(today):
    body = rules("UNKNOWN_ID_1234").json()
    assert "No supported publication repository" in body["error"]


def test_a_source_error_is_reported(today):
    body = rules("BWBR9999999_2025-07-01_0").json()
    assert "HTTP Error 301" in body["error"]


@pytest.mark.parametrize("path, status", [
    ("UNKNOWN_ID_1234", 404),
    ("BWBR9999999_2025-07-01_0", 502),
    (f"{BWB}, Artikel 999", 404),
])
def test_an_error_is_answered_with_its_status(today, path, status):
    # #67: an unknown id or rule path is 404; a source that answers with an error is 502.
    assert rules(path).status_code == status


def test_the_api_key_is_passed_on_and_not_returned(today, sources):
    value = "passed-on-not-returned"
    response = client.get(f"/rules/{quote('DSO_14_2026-01-01_1', safe='')}", headers={"x-api-key": value})
    sent = [({name.lower(): v for name, v in q.headers.items()}, q.url) for q in sources.requests]
    to_dso = [headers for headers, url in sent if url.startswith("https://service.omgevingswet.overheid.nl/")]
    elsewhere = [headers for headers, url in sent if not url.startswith("https://service.omgevingswet.overheid.nl/")]
    assert to_dso and all(headers.get("x-api-key") == value for headers in to_dso)
    assert elsewhere and not any("x-api-key" in headers for headers in elsewhere)
    assert response.status_code == 200 and str(CPRMV.id) in response.json()
    assert value not in response.text
    assert value not in json.dumps(dict(response.headers))


def test_a_second_date_as_version_part_is_400(today, sources):
    # #87: it answered with the 2004 version of the law, under the requested id.
    response = rules("BWBR0015703_2025-07-01_2026-12-01")
    assert response.status_code == 400
    assert "is not supported: use a number, or latest" in response.json()["error"]
    assert not sources.requests


def test_a_rule_id_path_shorter_than_six_characters_is_refused():
    assert rules("SC_pv").status_code == 422


def test_values_that_read_the_same_are_one_value():
    # cprmv-json drops the language tag, so "dmn13"@en and "dmn13"@nl read the same (#117).
    from ...src.serve import add_value
    r = {}
    for value in (Literal("dmn13", lang="en"), Literal("dmn13", lang="nl")):
        add_value(r, "id", value)
    assert r == {"id": Literal("dmn13", lang="en")}
    add_value(r, "id", Literal("DMN 1.3"))
    assert r["id"] == [Literal("DMN 1.3"), Literal("dmn13", lang="en")]
