"""The chain of method nodes: a method is `a` another method node and inherits from it.

Every core-* method is in the cprmv-serve namespace. A link written in the cprmv
namespace (`a cprmv:core-web`) points at nothing, so the method inherits nothing
through it.
"""
from rdflib.namespace import RDF

from ...src.serve import app, CPRMV, CPRMVSERVE

KG = app.cprmvsettings["CPRMVMETHODS_KG"]


def test_no_core_method_is_named_in_the_cprmv_namespace():
    wrong = str(CPRMV) + "core-"
    named = {str(term) for triple in KG for term in triple if str(term).startswith(wrong)}
    assert named == set()


def test_core_api_and_core_rdf_are_core_web_methods():
    assert (CPRMVSERVE["core-api"], RDF.type, CPRMVSERVE["core-web"]) in KG
    assert (CPRMVSERVE["core-rdf"], RDF.type, CPRMVSERVE["core-web"]) in KG
