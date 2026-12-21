"""/organisations and /services: catalogues read through register methods (#80).

The core knows no register. It finds the register methods of a kind among the methods
the instance supports, in the order the method data acknowledges them, asks each
through the interface of methods/Register.py, and puts the pages together:

- Aggregated, the default: every register of the kind. A register that cannot answer
  the request (CannotAnswer), or that needs an x-api-key the request lacks (401), is
  left out and listed under skipped, with its reason.
- Selected: register=<id>, repeatable, reads only those. An id the instance does not
  have as a register of the kind gives 404; a selected register that cannot answer,
  400.

Filters other than the generic ones (q, id, valid_on, and organisation for
/services) are a register's own: they are
accepted only when exactly one register is selected, and only those it declares.

Paging runs over the registers in their order: the total is the sum of their totals,
and each register is asked only for its slice of the page.
"""
from datetime import date

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from urllib.parse import quote, urlsplit

from rdflib.namespace import RDF, RDFS, SKOS, XSD

from .constants import CPRMV, CPSV
from .errors import BadRequest, NotFound, http_status_of, is_cannot_answer
from .paging import HYDRA, page_links

CV = Namespace("http://data.europa.eu/m8g/")

ORGANISATION_FILTERS = ("q", "id", "valid_on")
SERVICE_FILTERS = ("q", "id", "valid_on", "organisation")


def valid_on_date(value):
    """The date valid_on names, default today; 400 for anything but YYYY-MM-DD."""
    if value is None:
        return date.today()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise BadRequest(f"valid_on must be a date, YYYY-MM-DD, not {value!r}.") from None


def select_registers(available, names):
    """The registers to read, and whether the answer aggregates them.

    available holds (id, method) for the registers of the kind, in their order; names
    the ids asked for with register=, possibly none.
    """
    if not names:
        return list(available), True
    by_id = dict(available)
    unknown = [n for n in names if n not in by_id]
    if unknown:
        known = ", ".join(i for i, _ in available) or "none"
        raise NotFound(f"Not a register of this kind on this instance: {', '.join(unknown)}. Registers: {known}.")
    seen = []
    for n in names:
        if n not in seen:
            seen.append(n)
    return [(n, by_id[n]) for n in seen], False


def check_filters(registers, aggregated, own_filters):
    """Refuse a register's own filter unless one register is selected and declares it."""
    if not own_filters:
        return
    names = ", ".join(sorted(own_filters))
    if aggregated or len(registers) != 1:
        raise BadRequest(f"The filters {names} belong to one register: select it with register=.")
    register_id, method = registers[0]
    undeclared = sorted(set(own_filters) - method.declared_filters())
    if undeclared:
        declared = ", ".join(sorted(method.declared_filters())) or "none"
        raise BadRequest(f"{register_id} does not filter on {', '.join(undeclared)}. Its filters: {declared}.")


def find_page(registers, aggregated, filters, page):
    """(entries, total, skipped) for page over registers, in their order."""
    counted, skipped = [], []
    for register_id, method in registers:
        try:
            counted.append((register_id, method, method.count(filters)))
        except Exception as e:
            if aggregated and (is_cannot_answer(e) or http_status_of(e) == 401):
                skipped.append({"register": register_id, "reason": str(e)})
            else:
                raise
    total = sum(n for _, _, n in counted)
    start, stop = (page.number - 1) * page.size, page.number * page.size
    entries, before = [], 0
    for register_id, method, n in counted:
        lo, hi = max(start - before, 0), min(stop - before, n)
        if lo < hi:
            found, _ = method.find(filters, lo, hi - lo)
            entries += found
        before += n
    return entries, total, skipped


def is_absolute_iri(value):
    parts = urlsplit(value)
    return bool(parts.scheme) and (bool(parts.netloc) or parts.scheme == "urn")


def catalogue_json(entries, total, skipped, page, links):
    body = {"total": total, "page": page.number, "page_size": page.size}
    for name in ("first", "previous", "next", "last"):
        body[name] = links.get(name)
    body["items"] = entries
    if skipped:
        body["skipped"] = skipped
    return body


def catalogue_rdf(entries, total, page, links, registers, valid_on, catalog_class, member_class, describe_methods,
                  one=False):
    """The page as RDF: one catalog rule set per register on it, in a Hydra collection.

    Each catalog is a cprmv:OrganisationCatalog (or ServiceCatalog), a RuleSet whose
    rules are the register's entries on this page: each entry is the organisation or
    service itself, by its IRI (a node of its own when its id is no absolute IRI), also
    typed cprmv:Rule. A service names its organisation as cv:hasCompetentAuthority
    (CPSV-AP 3, as decided on #80), and its rule sets with rdfs:seeAlso.
    describe_methods(graph) adds the description of the register methods, as /rules
    does, so the page validates on its own. With one (a request for one entry, by id),
    each register adds what more it knows of its entry (Register.describe).
    """
    g = Graph()
    g.bind("hydra", HYDRA)
    g.bind("cprmv", CPRMV)
    g.bind("cv", CV)
    answer = BNode()
    g.add((answer, RDF.type, HYDRA.Collection))
    g.add((answer, HYDRA.totalItems, Literal(total, datatype=XSD.nonNegativeInteger)))
    view = URIRef(links["self"])
    g.add((answer, HYDRA.view, view))
    g.add((view, RDF.type, HYDRA.PartialCollectionView))
    for name, prop in (("first", HYDRA.first), ("previous", HYDRA.previous),
                       ("next", HYDRA.next), ("last", HYDRA.last)):
        if name in links:
            g.add((view, prop, URIRef(links[name])))
    methods = dict(registers)
    for register_id in dict.fromkeys(e["register"] for e in entries):
        catalog = BNode()
        g.add((answer, HYDRA.member, catalog))
        g.add((catalog, RDF.type, catalog_class))
        g.add((catalog, CPRMV.id, Literal(f"{register_id}_{valid_on.isoformat()}", lang="nl")))
        g.add((catalog, CPRMV.validFrom, Literal(valid_on.isoformat(), datatype=XSD.date)))
        g.add((catalog, CPRMV.hasMethod, methods[register_id].config))
        service = BNode()  # the catalogue is published in a service, implied (#99)
        g.add((service, RDF.type, CPSV.PublicService))
        g.add((catalog, CPRMV.isOutputOf, service))
        members = []
        for e in entries:
            if e["register"] != register_id:
                continue
            # An id that is no absolute IRI, such as the DSO's activity code, which every
            # municipality's service of that activity shares, names a node of its own.
            member = URIRef(e["id"]) if is_absolute_iri(e["id"]) else BNode()
            members.append(member)
            g.add((member, RDF.type, CPRMV.Rule))
            g.add((member, RDF.type, member_class))
            g.add((member, CPRMV.id, Literal(e["id"], lang="nl")))
            if e.get("name"):
                g.add((member, SKOS.prefLabel, Literal(e["name"], lang="nl")))
            if e.get("type"):
                g.add((member, RDF.type, URIRef(e["type"])))
            if e.get("rules"):
                g.add((member, RDFS.seeAlso, URIRef(e["rules"])))
            if e.get("organisation"):
                g.add((member, CV.hasCompetentAuthority, URIRef(e["organisation"])))
            for ruleset in e.get("rulesets") or ():
                g.add((member, RDFS.seeAlso, URIRef("/rules/" + quote(ruleset, safe=""))))
            if one:
                methods[register_id].describe(e, g, member)
        head = BNode()
        Collection(g, head, members)
        g.add((catalog, CPRMV.hasPart, head))
    describe_methods(g)
    return g


def read_catalogue(available, names, query, page, link_base, generic=ORGANISATION_FILTERS):
    """Validate a request and answer its page: (entries, total, skipped, registers, filters, links).

    query is the request's query parameters other than register, page, page_size and
    format: the generic filters (generic) and a register's own.
    """
    registers, aggregated = select_registers(available, names)
    filters = {k: v for k, v in query.items() if k in generic and k != "valid_on" and v not in (None, "")}
    filters["valid_on"] = valid_on_date(query.get("valid_on"))
    own = {k: v for k, v in query.items() if k not in generic}
    check_filters(registers, aggregated, own)
    filters.update(own)
    entries, total, skipped = find_page(registers, aggregated, filters, page)
    links = page_links(*link_base, page, total)
    return entries, total, skipped, registers, filters, links

