"""The instance overlay: what one CPRMV API instance supports and sets differently (#76).

The catalog (serve_api/data/, generated from rdf/<version>/) is the standard. An
instance may be given a folder of Turtle files (CPRMV_CONFIG_DIR), read after it:

- for each subject and property the overlay states, its values replace the catalog's;
- a subject with a cprmv:id the catalog lacks is a method of the instance's own (the
  local level);
- cprmv-serve:instance selects what the instance supports: by area
  (cprmv-serve:selectsArea, matched against a method's own dct:spatial), by name
  (cprmv-serve:selectsMethod), less cprmv-serve:excludesMethod; a supported method
  brings the methods it needs, whatever their area.

A method not supported is not loaded; it stays in the catalog the instance serves.
"""
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF

from .constants import CPRMV, CPRMVSERVE

INSTANCE = CPRMVSERVE.instance


def read_overlay(kg: Graph, folder: Path) -> set[URIRef]:
    """Apply the overlay in folder to kg; return the instance's own methods."""
    overlay = Graph()
    for file in sorted(Path(folder).glob("*.ttl")):
        overlay.parse(file, format="turtle")
    catalog = set(kg.subjects())
    own = {s for s in overlay.subjects(CPRMV.id) if s not in catalog}
    for subject, predicate in {(s, p) for s, p, _ in overlay}:
        kg.remove((subject, predicate, None))
    kg += overlay
    return own


def supported_methods(kg: Graph, own: set[URIRef] = frozenset()) -> set[URIRef] | None:
    """The methods the instance supports, or None when it supports every method.

    Selected by area or by name, plus the instance's own and the API's own core
    methods (cprmv-serve namespace, which have no area), less the excluded; then every
    method a supported one needs, as it cannot work without it, even if excluded: the
    methods it is (rdf:type: iou-operaton is an operaton, which is a dmn13) and the
    methods it utilizes (cprmv-serve:utilizes: a publication method's register).
    """
    areas = set(kg.objects(INSTANCE, CPRMVSERVE.selectsArea))
    named = set(kg.objects(INSTANCE, CPRMVSERVE.selectsMethod))
    excluded = set(kg.objects(INSTANCE, CPRMVSERVE.excludesMethod))
    if not (areas or named or excluded):
        return None
    methods = set(kg.subjects(CPRMV.id))
    if areas or named:
        chosen = {m for m in methods if set(kg.objects(m, DCTERMS.spatial)) & areas}
        chosen |= named | set(own) | {m for m in methods if m.startswith(str(CPRMVSERVE))}
    else:
        chosen = methods
    supported = chosen - excluded
    todo = list(supported)
    while todo:
        method = todo.pop()
        needs = set(kg.objects(method, CPRMVSERVE.utilizes))
        needs |= set(kg.objects(method, RDF.type)) & methods
        for needed in needs:
            if needed not in supported:
                if needed in excluded:
                    print(f"Warning: {needed} is excluded, but a supported method needs it")
                supported.add(needed)
                todo.append(needed)
    return supported


def mark_supported(kg: Graph, methods: dict[str, object]) -> None:
    """State cprmv-serve:instance cprmv-serve:supports for each loaded method."""
    for method in methods.values():
        kg.add((INSTANCE, CPRMVSERVE.supports, method.config))
