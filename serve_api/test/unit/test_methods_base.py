"""The base classes of the methods: their defaults, which subclasses may override."""
import sys

from rdflib import Graph, Literal

from ...src.serve import app, CPRMVMETHODS


def base(name):
    return getattr(sys.modules[name], name)


def test_a_method_without_a_register_utilizes_none():
    method = base("PublicationMethod")(app, CPRMVMETHODS.cprmvapi)
    assert method.service_register is None and method.organisation_register is None


def test_a_method_without_id_formats_interprets_no_id():
    assert base("PublicationMethod")(app, CPRMVMETHODS.cprmvapi).interpret_publication_id("BWBR0015703") is None


def test_valid_date():
    method = base("PublicationMethod")(app, CPRMVMETHODS.cprmvapi)
    assert method.valid_date("2026-12-01") and not method.valid_date("soon")


def test_the_default_raw_publication_is_empty():
    assert base("PublicationMethod")(app, CPRMVMETHODS.cprmvapi).get_raw_publication({}) == ""


def test_a_cprmv_api_reference_becomes_its_rules_path():
    assert app.cprmvmethods["cprmvapi"].transform_reference(
        "https://cprmv.open-regels.nl/rules/BWBR0015703/Artikel 20") == "/rules/BWBR0015703, Artikel 20"


def test_the_default_serialisation_leaves_the_graph_as_it_is():
    graph = Graph()
    assert base("SerialisationMethod")(app, CPRMVMETHODS.cprmvapi).get_cprmv_rule_set_from_raw_publication(graph) is graph


def test_core_json_names_its_method_by_label():
    method = app.cprmvmethods["iou_norms"]
    assert method.determin_method({}, {}) == Literal(method.get_method_label())
