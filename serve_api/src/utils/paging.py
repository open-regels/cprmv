"""Paging the parts of a rule on /rules (#80).

A page holds part of the rules that the requested rule (set) directly has as its
cprmv:hasPart, in the order the method built them. Paging is asked for with page
and page_size; without either the answer holds every part, as before, and states
the total all the same. A page past the last is answered with 404, naming the
total and the last page: an empty page would be a rule set without rules, which
the shapes refuse. Every method pages this way: the rule set is built whole
and its parts are sliced. A register whose source pages itself can later fetch
only the page asked for.

The total and the links to other pages travel in three forms:

- cprmv-json: the fields total, page, page_size, first, previous, next and last;
- the RDF formats: Hydra Core on the rule (hydra:totalItems, and a hydra:view
  with hydra:first, hydra:previous, hydra:next and hydra:last);
- every format: a Link header with rel first, prev, next and last.

The links are relative references to /rules with the same path and parameters, so
that they resolve against the address the client used, behind any proxy.
"""
from dataclasses import dataclass
from math import ceil
from urllib.parse import quote, urlencode

from rdflib import BNode, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, XSD

from .constants import CPRMV
from .errors import BadRequest

HYDRA = Namespace("http://www.w3.org/ns/hydra/core#")

DEFAULT_PAGE_SIZE = 100
MAX_PAGE_SIZE = 500


@dataclass(frozen=True)
class Page:
    """The page asked for: a number from 1 and a size from 1 to MAX_PAGE_SIZE."""

    number: int
    size: int


def requested_page(page, page_size):
    """The Page that page and page_size ask for, or None when neither is given.

    A page_size without a page asks for page 1; a page without a page_size asks for
    DEFAULT_PAGE_SIZE rules. Values out of range raise BadRequest (400).
    """
    if page is None and page_size is None:
        return None
    number = 1 if page is None else page
    size = DEFAULT_PAGE_SIZE if page_size is None else page_size
    if number < 1:
        raise BadRequest(f"page must be 1 or more, not {number}.")
    if not 1 <= size <= MAX_PAGE_SIZE:
        raise BadRequest(f"page_size must be from 1 to {MAX_PAGE_SIZE}, not {size}.")
    return Page(number, size)


def last_page(total, size):
    """The number of the last page: 1 for an empty list, which is its only page."""
    return max(1, ceil(total / size))


def page_the_parts(graph, rule, page):
    """Leave only the parts of rule on page in graph, and return how many it had.

    The parts are the members of the list that rule's cprmv:hasPart holds. A page past
    the last leaves an empty list (rdf:nil); /rules answers it with 404, because a rule
    set holds at least one rule. With page None the parts stay as they are.
    """
    head = graph.value(rule, CPRMV.hasPart)
    if head is None:
        return 0
    parts = list(Collection(graph, head))
    if page is None:
        return len(parts)
    start = (page.number - 1) * page.size
    kept = parts[start:start + page.size]
    graph.remove((rule, CPRMV.hasPart, head))
    if kept:
        new_head = BNode()
        Collection(graph, new_head, kept)
    else:
        new_head = RDF.nil
    graph.add((rule, CPRMV.hasPart, new_head))
    return len(parts)


def page_links(path, params, page, total):
    """The relative links to the first, previous, next and last page, by relation.

    path is the request path as the client sent it (still percent-encoded), params
    the other query parameters in their order. A relation without a page is left out:
    previous on page 1, next on the last page and past it.
    """
    last = last_page(total, page.size)

    def link(number):
        query = [(k, v) for k, v in params if k not in ("page", "page_size")]
        query += [("page", str(number)), ("page_size", str(page.size))]
        return f"{path}?{urlencode(query, quote_via=quote)}"

    links = {"first": link(1), "last": link(last)}
    if page.number > 1:
        links["previous"] = link(min(page.number - 1, last))
    if page.number < last:
        links["next"] = link(page.number + 1)
    links["self"] = link(page.number)
    return links


def link_header(links):
    """The Link header for links, in the relations RFC 8288 registers."""
    rels = {"first": "first", "previous": "prev", "next": "next", "last": "last"}
    return ", ".join(f'<{links[name]}>; rel="{rel}"' for name, rel in rels.items() if name in links)


def describe_page_in_json(body, page, total, links):
    """Add the total, and on a page the page and its links, to a cprmv-json answer."""
    body["total"] = total
    if page is not None:
        body["page"] = page.number
        body["page_size"] = page.size
        for name in ("first", "previous", "next", "last"):
            body[name] = links.get(name)
    return body


def describe_page_in_rdf(graph, rule, page, total, links):
    """Add the total, and on a page a Hydra view with its links, to rule in graph."""
    graph.bind("hydra", HYDRA)
    graph.add((rule, HYDRA.totalItems, Literal(total, datatype=XSD.nonNegativeInteger)))
    if page is None:
        return
    view = URIRef(links["self"])
    graph.add((rule, HYDRA.view, view))
    graph.add((view, RDF.type, HYDRA.PartialCollectionView))
    for name, prop in (("first", HYDRA.first), ("previous", HYDRA.previous),
                       ("next", HYDRA.next), ("last", HYDRA.last)):
        if name in links:
            graph.add((view, prop, URIRef(links[name])))
