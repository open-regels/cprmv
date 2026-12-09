"""The chain of method nodes: a method is `a` another method node and inherits from it.

Every core-* method is in the cprmv-serve namespace. A link written in the cprmv
namespace (`a cprmv:core-web`) points at nothing, so the method inherits nothing
through it.
"""
from rdflib.namespace import RDF

from ...src.serve import app, CPRMV, CPRMVMETHODS, CPRMVSERVE

KG = app.cprmvsettings["CPRMVMETHODS_KG"]


def test_no_core_method_is_named_in_the_cprmv_namespace():
    wrong = str(CPRMV) + "core-"
    named = {str(term) for triple in KG for term in triple if str(term).startswith(wrong)}
    assert named == set()


def test_core_api_and_core_rdf_are_core_web_methods():
    assert (CPRMVSERVE["core-api"], RDF.type, CPRMVSERVE["core-web"]) in KG
    assert (CPRMVSERVE["core-rdf"], RDF.type, CPRMVSERVE["core-web"]) in KG


def test_every_method_node_a_method_is_a_of_exists():
    # cprmvmethods:module only marks a module; it is not a method node.
    namespaces = (str(CPRMVSERVE), str(CPRMVMETHODS), str(CPRMV))
    dangling = {
        (str(method), str(parent))
        for method, parent in KG.subject_objects(RDF.type)
        if str(parent).startswith(namespaces)
        and parent != CPRMVMETHODS.module
        and (parent, None, None) not in KG
    }
    assert dangling == set()


def test_every_acknowledged_method_has_a_definition():
    # Each member of an acknowledged list is a method defined in a method.ttl, with an id
    # (alef-regelspraak named a node that was defined as regelspraak, and regalgo had
    # no definition: #76).
    undefined = {
        (str(values), str(method))
        for values, members in KG.subject_objects(CPRMVMETHODS.acknowledged)
        for method in KG.items(members)
        if KG.value(method, CPRMV.id) is None
    }
    assert undefined == set()
