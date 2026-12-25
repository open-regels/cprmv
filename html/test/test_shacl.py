"""The examples, the method definitions and stored API output against the SHACL shapes (#72).

What rdf/<version>/test.sh does for a person, as assertions: pyshacl with RDFS and OWL-RL
inference (-i both) and cprmv.ttl as the ontology (-e). The kinds of RuleMethod and the
echelons are data (SKOS concepts) in cprmv.ttl, so where a file uses them without
describing them, cprmv.ttl is passed as data too. API output describes the kinds it
names, so it is validated on its own.
"""
import json
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Graph, Namespace
from rdflib.namespace import RDF, RDFS, SH

HTML = Path(__file__).resolve().parents[1]
VERSION = json.loads((HTML / "package.json").read_text(encoding="utf-8"))["version"]
RDF_DIR = HTML.parent / "rdf" / VERSION
EX = Namespace("http://example.com/")


def graph(*names, with_vocabulary=False):
    g = Graph()
    for name in names:
        g.parse(RDF_DIR / name, format="turtle")
    if with_vocabulary:
        g.parse(RDF_DIR / "cprmv.ttl", format="turtle")
    return g


def shacl(data):
    conforms, report, text = validate(
        data,
        shacl_graph=graph("cprmv.shacl.ttl"),
        ont_graph=graph("cprmv.ttl"),
        inference="both",
    )
    return conforms, report, text


METHOD_DEFINITIONS = sorted(str(p.relative_to(RDF_DIR)) for p in RDF_DIR.glob("methods/*/method.ttl"))


@pytest.mark.parametrize("names, with_vocabulary", [
    (["test.ttl"], True),
    (METHOD_DEFINITIONS, True),
    (["testbwb.ttl"], False),
    (["testcvdr.ttl"], False),
    (["testdmn.ttl"], False),
    (["testfmx4.ttl"], False),
], ids=["examples", "method definitions", "API output BWB", "API output CVDR", "API output DMN",
        "API output FMX4"])
def test_conforms(names, with_vocabulary):
    conforms, _, text = shacl(graph(*names, with_vocabulary=with_vocabulary))
    assert conforms, text


def test_the_list_hasPart_points_to_is_not_a_rule():
    # #72: with rdfs:range cprmv:Rule, inference made the list node a cprmv:Rule, and
    # RuleShape then asked it for a cprmv:id. The range is rdf:List.
    vocabulary = graph("cprmv.ttl")
    cprmv = Namespace(f"https://standaarden.open-regels.nl/standards/cprmv/{VERSION}#")
    assert vocabulary.value(cprmv.hasPart, RDFS.range) == RDF.List


def test_each_invalid_rule_method_is_reported():
    conforms, report, text = shacl(graph("testinvalid.ttl", with_vocabulary=True))
    assert not conforms
    focus = {node for node in report.objects(None, SH.focusNode)}
    # Each of the four methods breaks one rule; the kind and the echelon they use are
    # reported in their own right.
    assert {EX.noKind, EX.unknownKind, EX.unknownEchelon, EX.areaAsText, EX.SomeKind, EX.SomeEchelon} <= focus, text
