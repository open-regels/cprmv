"""The instance overlay: what one API instance supports and sets differently (#76).

Each test writes an overlay and re-runs the start-up with it (configure); afterwards the
start-up runs again without one, so the other tests keep the plain catalog.
"""
import io
import json
import sys

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, Literal, URIRef

from ...src import serve
from ...src.serve import app, configure, CPRMV, CPRMVMETHODS, CPRMVSERVE
from ...src.utils.instance import INSTANCE, supported_methods

client = TestClient(app)

PREFIXES = """
@prefix cprmv: <https://standaarden.open-regels.nl/standards/cprmv/0.4.4#> .
@prefix cprmv-serve: <https://cprmv.open-regels.nl/0.4.4/serve-api/> .
@prefix cprmvmethods: <https://cprmv.open-regels.nl/0.4.4/methods/> .
@prefix core-api: <https://cprmv.open-regels.nl/0.4.4/methods/core-api#> .
"""
NLD = "<http://publications.europa.eu/resource/authority/country/NLD>"
EARTH = "<http://sws.geonames.org/6295630/>"
CORE_API = "https://cprmv.open-regels.nl/0.4.4/methods/core-api#"
ELI = "http://data.europa.eu/eli/reg/2018/1805/oj"
FMX4 = "CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2"

ALL = set(app.cprmvmethods)
CORE = {name for name in ALL if name.startswith("core_")}


@pytest.fixture
def instance(tmp_path):
    """Start the API with the overlay given; returns its knowledge graph."""

    def start(turtle):
        (tmp_path / "instance.ttl").write_text(PREFIXES + turtle, encoding="utf-8")
        configure(tmp_path)
        return app.cprmvsettings["CPRMVMETHODS_KG"]

    yield start
    configure(None)


def kg():
    return app.cprmvsettings["CPRMVMETHODS_KG"]


# without an overlay


def test_without_an_overlay_every_method_is_supported():
    assert supported_methods(kg()) is None
    assert set(app.cprmvmethods) == ALL
    assert "fmx4" in ALL and "bwb" in ALL


def test_the_instance_states_what_it_supports():
    supported = set(kg().objects(INSTANCE, CPRMVSERVE.supports))
    assert supported == {method.config for method in app.cprmvmethods.values()}


def test_methods_shows_what_the_instance_supports():
    graph = Graph().parse(data=client.get("/methods", params={"format": "turtle"}).text,
                          format="turtle")
    assert set(graph.objects(INSTANCE, CPRMVSERVE.supports)) == {
        method.config for method in app.cprmvmethods.values()}


# replacing


def test_the_overlay_replaces_only_what_it_states(instance):
    before = kg()
    roo_ids = set(before.objects(CPRMVMETHODS.roo, CPRMV.id))
    roo_uri_base = set(before.objects(CPRMVMETHODS["roo-uri"], URIRef(CORE_API + "api-base-url")))
    graph = instance('cprmvmethods:roo core-api:api-base-url <https://roo.test.example/v1/> .')
    assert set(graph.objects(CPRMVMETHODS.roo, URIRef(CORE_API + "api-base-url"))) == {
        URIRef("https://roo.test.example/v1/")}
    assert set(graph.objects(CPRMVMETHODS.roo, CPRMV.id)) == roo_ids
    assert set(graph.objects(CPRMVMETHODS["roo-uri"], URIRef(CORE_API + "api-base-url"))) == roo_uri_base
    # Nothing selected: every method is still supported.
    assert set(app.cprmvmethods) == ALL


# selecting


def test_an_area_selects_its_methods(instance):
    instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD} .")
    loaded = set(app.cprmvmethods)
    assert {"bwb", "cvdr", "dso", "roo", "juriconnect", "elinl"} <= loaded
    assert not {"fmx4", "eucellar_fmx4", "elifmx4", "cprmvapi"} & loaded
    # The API's own core methods have no area and are always supported.
    assert {"core_web", "core_xml", "core_api", "core_json"} <= loaded


def test_areas_add_up_and_a_name_adds_a_method(instance):
    instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD}, {EARTH} ;"
             " cprmv-serve:selectsMethod cprmvmethods:fmx4 .")
    loaded = set(app.cprmvmethods)
    assert {"bwb", "dmn13", "cprmvapi", "fmx4"} <= loaded
    assert not {"eucellar_fmx4", "elifmx4"} & loaded


def test_an_exclusion_wins(instance):
    instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD} ;"
             " cprmv-serve:excludesMethod cprmvmethods:juriconnect .")
    assert "juriconnect" not in app.cprmvmethods
    assert "bwb" in app.cprmvmethods


def test_exclusions_alone_keep_everything_else(instance):
    instance("cprmv-serve:instance cprmv-serve:excludesMethod cprmvmethods:cprmvapi .")
    assert set(app.cprmvmethods) == ALL - {"cprmvapi"}


def test_a_method_brings_the_methods_it_utilizes(instance):
    # dso utilizes dso-service-register, which utilizes roo.
    instance("cprmv-serve:instance cprmv-serve:selectsMethod cprmvmethods:dso .")
    # dso is also a sttr, which it builds on.
    assert set(app.cprmvmethods) - CORE == {"dso", "dso_service_register", "roo", "sttr"}
    assert app.cprmvmethods["dso"].service_register == CPRMVMETHODS["dso-service-register"]


def test_a_utilized_method_is_supported_even_if_excluded(instance, capsys):
    instance("cprmv-serve:instance cprmv-serve:selectsMethod cprmvmethods:dso ;"
             " cprmv-serve:excludesMethod cprmvmethods:roo .")
    assert "roo" in app.cprmvmethods
    assert "is excluded, but a supported method needs it" in capsys.readouterr().out


def test_a_method_brings_the_methods_it_is(instance):
    # iou-operaton is an operaton, which is a dmn13; dmn13 itself is worldwide.
    graph = instance("cprmv-serve:instance cprmv-serve:selectsMethod cprmvmethods:iou-operaton .")
    assert {CPRMVMETHODS.operaton, CPRMVMETHODS.dmn13} <= supported_methods(graph)
    assert {"iou_operaton", "dmn13"} <= set(app.cprmvmethods)


def test_an_area_brings_what_its_methods_build_on(instance):
    instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD} .")
    assert "dmn13" in app.cprmvmethods
    # Nothing Dutch builds on the EU methods.
    assert not {"fmx4", "eucellar_fmx4", "elifmx4"} & set(app.cprmvmethods)


def test_a_method_it_is_is_supported_even_if_excluded(instance, capsys):
    instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD} ;"
             " cprmv-serve:excludesMethod cprmvmethods:dmn13 .")
    assert "dmn13" in app.cprmvmethods
    assert "is excluded, but a supported method needs it" in capsys.readouterr().out


def test_an_own_method_is_supported(instance):
    graph = instance(f"cprmv-serve:instance cprmv-serve:selectsArea {EARTH} ."
                     ' cprmvmethods:roo-test a cprmvmethods:roo ; cprmv:id "roo-test" .')
    own = {CPRMVMETHODS["roo-test"]}
    assert own <= supported_methods(graph, own)
    # Listed in the catalog the instance serves; without a Python class it is not loaded.
    assert (CPRMVMETHODS["roo-test"], CPRMV.id, Literal("roo-test")) in graph
    assert "roo_test" not in app.cprmvmethods


def test_the_instance_states_only_the_methods_it_loaded(instance):
    graph = instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD} .")
    supported = set(graph.objects(INSTANCE, CPRMVSERVE.supports))
    assert supported == {method.config for method in app.cprmvmethods.values()}
    assert CPRMVMETHODS.fmx4 not in supported


# requests for a method the instance does not support


def test_a_reference_of_an_unsupported_method_is_not_resolved(instance, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("an unsupported method must not query CELLAR")

    monkeypatch.setattr(sys.modules["eli"], "urlopen", refuse)
    instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD} .")
    assert serve.detect_cprmv_serve_reference_method_and_transform(ELI) is None
    response = client.get("/ref", params={"reference": ELI}, follow_redirects=False)
    # The answer to any reference the instance cannot resolve.
    assert response.json() == {"error": "not a valid or supported reference..."}


def test_a_publication_of_an_unsupported_method_is_not_found(instance):
    instance(f"cprmv-serve:instance cprmv-serve:selectsArea {NLD} .")
    assert serve.detect_publication(FMX4) is None
    # The answer to any rule set id the instance cannot place.
    assert client.get(f"/rules/{FMX4}").json() == client.get("/rules/nonsense-id").json()
