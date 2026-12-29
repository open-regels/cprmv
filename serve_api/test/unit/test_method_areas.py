"""Where a method is deemed applicable: dct:spatial on every method of the catalog (#76).

A country (national), the European Union (regional) or the Earth (worldwide). The area
is the method's own: it is not inherited along the chain of method nodes.
"""
from rdflib import URIRef
from rdflib.namespace import DCTERMS

from ...src.serve import app, CPRMVMETHODS, CPRMVSERVE

KG = app.cprmvsettings["CPRMVMETHODS_KG"]

COUNTRY = "http://publications.europa.eu/resource/authority/country/"
NLD = URIRef(COUNTRY + "NLD")
FRA = URIRef(COUNTRY + "FRA")
EUR = URIRef(COUNTRY + "EUR")
EARTH = URIRef("http://sws.geonames.org/6295630/")

# The areas decided on 9 December 2026 (docs/superpowers/specs/2026-12-09-governance-layering-design.md).
AREAS = {
    NLD: {
        "bwb", "cvdr", "juriconnect", "elinl", "repository-overheid-nl", "repository-overheid-nl-bwb",
        "repository-overheid-nl-cvdr", "dso", "dso-service-register", "sttr", "roo",
        "roo-catalogus", "roo-uri", "jas", "regelspraak", "regelrecht", "iou-norms",
        "iou-operaton", "norms-backend.linkeddata.open-regels.nl", "operaton.open-regels.nl",
        "pra", "pra-explanation", "pra-qa", "pra-binding",
    },
    EUR: {"fmx4", "eucellar-fmx4", "elifmx4"},
    FRA: {"regalgo"},
    EARTH: {"dmn13", "operaton", "openfisca", "catala", "flint", "cprmvapi", "frbr-sru", "git",
            "git-service-repository"},
}


def acknowledged():
    return {method for _, members in KG.subject_objects(CPRMVMETHODS.acknowledged)
            for method in KG.items(members)}


def test_every_acknowledged_method_of_the_catalog_states_where_it_is_applicable():
    missing = {str(m) for m in acknowledged()
               if str(m).startswith(str(CPRMVMETHODS)) and KG.value(m, DCTERMS.spatial) is None}
    assert missing == set()


def test_the_core_methods_of_the_api_have_no_area():
    core = {m for m in acknowledged() if str(m).startswith(str(CPRMVSERVE))}
    assert core
    assert {str(m) for m in core if KG.value(m, DCTERMS.spatial) is not None} == set()


def test_the_areas_are_as_decided():
    stated = {}
    for method, area in KG.subject_objects(DCTERMS.spatial):
        stated.setdefault(area, set()).add(str(method).removeprefix(str(CPRMVMETHODS)))
    assert stated == AREAS


def test_an_area_is_not_inherited_along_the_chain():
    # repository-overheid-nl-bwb a frbr-sru (Earth), bwb (NLD); loading its Python
    # class copies its parents' settings onto it, but not their areas.
    assert "repository_overheid_nl_bwb" in app.cprmvmethods
    method = CPRMVMETHODS["repository-overheid-nl-bwb"]
    assert set(KG.objects(method, DCTERMS.spatial)) == {NLD}
