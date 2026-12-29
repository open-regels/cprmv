"""The competent authority of a rule set fetched outside a service model context (#119).

A rule set is cprmv:isOutputOf a cpsv:PublicService (SHACL requires one). When the API
fetches a rule set from its publication, which service produced it is unknown: the
transformation gives a blank node for it. What the publication does say is which
organisation is responsible for it, and that is attached here, as CPSV-AP has it:

    <rule set> cprmv:isOutputOf [ a cpsv:PublicService ;
        cv:hasCompetentAuthority <https://identifier.overheid.nl/tooi/id/ministerie/mnre1153> ] .

Each method says where its publication names the organisation:

- BWB: overheid:authority in the SRU record (the responsible ministry);
- CVDR: dcterms:creator in the publication's own metadata (its scheme gives the kind:
  overheid:Gemeente, overheid:Provincie, ...);
- Formex 4 from EU CELLAR: cdm:work_created_by_agent of the work, an EU corporate body;
- a DMN in Operaton names a service instead, by the deployment's source (operaton.py).

A Dutch organisation is named by its TOOI IRI, found by name in the organisation register
the method utilizes (cprmv-serve:utilizes, roo-catalogus). An organisation the register
does not know, or one found without a register, is kept by its name alone, on a blank node.
"""
from datetime import date

from rdflib import BNode, Literal, Namespace, URIRef
from rdflib.namespace import RDF, SKOS

from utils.constants import CPRMV, CPSV
from utils.errors import SourceFailed

CV = Namespace("http://data.europa.eu/m8g/")
TOOI_TYPES = "https://identifier.overheid.nl/tooi/def/ont/"

# The kinds of organisation a CVDR publication names (the scheme of its dcterms:creator),
# as TOOI classes, with the word ROO puts before such an organisation's name.
CVDR_KINDS = {
    "overheid:Gemeente": ("Gemeente", "gemeente"),
    "overheid:Provincie": ("Provincie", "provincie"),
    "overheid:Waterschap": ("Waterschap", "waterschap"),
    "overheid:Ministerie": ("Ministerie", "ministerie van"),
}


def services(g):
    """The blank service nodes the rule sets in g are an output of."""
    return [o for o in set(g.objects(None, CPRMV.isOutputOf)) if isinstance(o, BNode)]


def attach(g, authorities):
    """Attaches each authority to the blank service node(s): an IRI, or a name the register
    did not know. authorities holds (iri or None, name or None) pairs."""
    for service in services(g):
        for iri, name in authorities:
            if iri is None and not name:
                continue
            organisation = URIRef(iri) if iri else BNode()
            g.add((organisation, RDF.type, CV.PublicOrganisation))
            if name:
                g.add((organisation, SKOS.prefLabel, Literal(name, lang="nl")))
            g.add((service, CV.hasCompetentAuthority, organisation))


def valid(entry, on):
    begin, end = entry.get("_begin"), entry.get("_end")
    return not ((begin and on < begin) or (end and on > end))


def match(entries, name, kind=None, prefix=None, on=None):
    """The TOOI IRI of the one organisation in the register's catalogue that has this name,
    or None. Tried in order: '{prefix} {name}' exactly, the name exactly, then the one name
    that starts with '{prefix} {name}' (BWB names a ministry by its older, shorter name,
    "Economische Zaken", where ROO has "ministerie van Economische Zaken en Klimaat")."""
    name = " ".join(name.split()).rstrip(",")
    if not name:
        return None
    on = on or date.today()
    candidates = [e for e in entries if e.get("name") and valid(e, on)]
    if kind:
        kind_iri = TOOI_TYPES + kind
        typed = [e for e in candidates if e.get("type") == kind_iri]
    else:
        typed = candidates
    wanted = f"{prefix} {name}".casefold() if prefix else name.casefold()
    for pool, test in (
        (typed, lambda n: n == wanted),
        (candidates, lambda n: n == name.casefold()),
        (typed, lambda n: n.startswith(wanted)),
    ):
        found = [e for e in pool if test(e["name"].casefold())]
        if len(found) == 1:
            return found[0]["id"]
    return None


def register_of(method):
    """The organisation register module the method utilizes, or None."""
    node = getattr(method, "organisation_register", None)
    if node is None:
        return None
    kg = method.app.cprmvsettings["CPRMVMETHODS_KG"]
    module_id = str(kg.value(subject=node, predicate=CPRMV.id)).replace("-", "_").replace(".", "_")
    register = method.app.cprmvmethods.get(module_id)
    return register if register is not None and hasattr(register, "catalogue") else None


def find(method, name, kind=None, prefix=None):
    """(TOOI IRI or None, name): the organisation of this name in the method's register, by
    the register's name for it; one it does not know by the name given."""
    register = register_of(method)
    if register is None:
        return None, name
    try:
        entries = register.catalogue()
    except SourceFailed as e:
        print(f"the organisation register could not be read, {name} is kept by its name: {e}")
        return None, name
    iri = match(entries, name, kind, prefix)
    # Named as the register names it, once it is found there.
    known = next((e["name"] for e in entries if e["id"] == iri), None) if iri else None
    return iri, known or name


def output_of_service(g, iri):
    """Names the service the rule sets in g are an output of: iri, in place of the blank
    node the transformation gave."""
    for service in services(g):
        for ruleset in list(g.subjects(CPRMV.isOutputOf, service)):
            g.remove((ruleset, CPRMV.isOutputOf, service))
            g.add((ruleset, CPRMV.isOutputOf, URIRef(iri)))
        for p, o in list(g.predicate_objects(service)):
            g.remove((service, p, o))
    g.add((URIRef(iri), RDF.type, CPSV.PublicService))
