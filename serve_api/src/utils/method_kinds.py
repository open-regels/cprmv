"""The kinds of a RuleMethod, read from cprmv:methodKind (soft typing, #69).

A kind is a concept in cprmv:MethodKinds (cprmv:AnalysisMethod, cprmv:PublicationMethod,
...), not a class. A method states its kinds with cprmv:methodKind. It also has the kinds
of the method nodes it is `a` (cprmvmethods:dso a cprmv-serve:core-api, core-api a
cprmv-serve:core-web, core-web cprmv:methodKind cprmv:PublicationMethod), and every kind
broader than those (skos:broader: a ReferenceMethod is a PublicationMethod).

The Python classes of the methods keep their own hierarchy; unmatched_method_kinds
reports where it and the kinds in the knowledge graph disagree.
"""
from rdflib import Graph, URIRef
from rdflib.namespace import RDF, SKOS

from .constants import CPRMV

# The Python base classes named after the kind they stand for. Matched by name: the
# method modules import them as top-level modules, so the class objects differ between
# import paths.
KIND_BASES = {"PublicationMethod", "ReferenceMethod", "SerialisationMethod",
              "OrganisationRegister", "ServiceRegister"}


def _chain(kg: Graph, method: URIRef) -> list[list[URIRef]]:
    """The method and the method nodes it is `a`, level by level, each node once."""
    levels, seen, level = [], {method}, [method]
    while level:
        levels.append(level)
        following = []
        for node in level:
            for parent in kg.objects(node, RDF.type):
                if isinstance(parent, URIRef) and parent not in seen:
                    seen.add(parent)
                    following.append(parent)
        level = following
    return levels


def stated_method_kinds(kg: Graph, method: URIRef) -> set[URIRef]:
    """The kinds the method states; if it states none, those of its nearest method nodes."""
    for level in _chain(kg, method):
        kinds = {kind for node in level for kind in kg.objects(node, CPRMV.methodKind)}
        if kinds:
            return kinds
    return set()


def method_kinds(kg: Graph, method: URIRef) -> set[URIRef]:
    """Every kind the method has: through its method nodes and along skos:broader."""
    kinds = {kind for level in _chain(kg, method) for node in level
             for kind in kg.objects(node, CPRMV.methodKind)}
    found, todo = set(), list(kinds)
    while todo:
        kind = todo.pop()
        if kind not in found:
            found.add(kind)
            todo.extend(kg.objects(kind, SKOS.broader))
    return found


def has_method_kind(kg: Graph, method: URIRef, kind: URIRef) -> bool:
    return kind in method_kinds(kg, method)


def unmatched_method_kinds(kg: Graph, methods: dict[str, object]) -> list[str]:
    """Messages for the loaded methods whose Python class stands for a kind they lack."""
    messages = []
    for name, method in sorted(methods.items()):
        kinds = method_kinds(kg, method.config)
        for base in type(method).__mro__:
            if base.__name__ in KIND_BASES and CPRMV[base.__name__] not in kinds:
                messages.append(
                    f"method {name} ({method.config}) is a {base.__name__} in Python, "
                    f"but has no cprmv:methodKind {base.__name__}"
                )
    return messages
