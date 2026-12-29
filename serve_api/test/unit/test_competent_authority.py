"""The competent authority of a rule set fetched outside a service model context.

A rule set is the output of a service the API does not know: a blank cpsv:PublicService,
with the organisation its publication names as cv:hasCompetentAuthority. A DMN in Operaton
names its service instead, by its deployment's source.
"""
import json
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, SKOS

from ...src.serve import app, CPRMV

competent_authority = sys.modules["competent_authority"]
CV = Namespace("http://data.europa.eu/m8g/")
CPSV = Namespace("http://purl.org/vocab/cpsv#")
TOOI = "https://identifier.overheid.nl/tooi/id/"
CORPORATE_BODY = "http://publications.europa.eu/resource/authority/corporate-body/"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

client = TestClient(app)

BWB = "BWBR0015703_2025-07-01_0"
CVDR = "CVDR677883_1"
FMX4 = "CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2"
DEPLOYMENT = "e62cb254-0e74-11f1-a5e9-f68ed60940f5"
RESOURCE = "e62cb255-0e74-11f1-a5e9-f68ed60940f5"
DMN = f"DMN1.3_{DEPLOYMENT}R{RESOURCE}_2026-01-01_1"
ENGINE = "https://operaton.open-regels.nl/engine-rest"


def graph(ident):
    response = client.get("/rules/" + quote(ident, safe=""), params={"format": "turtle"})
    assert response.status_code == 200, response.text
    return Graph().parse(data=response.text, format="turtle")


def service_of(g):
    (service,) = set(g.objects(None, CPRMV.isOutputOf))
    assert (service, RDF.type, CPSV.PublicService) in g
    return service


def authorities(g):
    return {str(o) for o in g.objects(service_of(g), CV.hasCompetentAuthority)}


# ----------------------------------------------------------------- from the publications


def test_a_law_is_the_output_of_an_unknown_service_of_its_ministry(today):
    # The SRU record names Sociale Zaken en Werkgelegenheid (overheid:authority).
    g = graph(BWB)
    assert isinstance(service_of(g), BNode)
    assert authorities(g) == {f"{TOOI}ministerie/mnre1073"}
    assert (URIRef(f"{TOOI}ministerie/mnre1073"), RDF.type, CV.PublicOrganisation) in g
    # what was made up before: a UPL service per law, and a fixed ministry by name
    assert not list(g.objects(service_of(g), CPRMV.id))
    assert not list(g.objects(service_of(g), CPRMV.providedBy))


def test_a_regulation_is_the_output_of_an_unknown_service_of_its_maker(today):
    # dcterms:creator scheme="overheid:Gemeente" Pekela, in the publication's own metadata.
    g = graph(CVDR)
    assert isinstance(service_of(g), BNode)
    assert authorities(g) == {f"{TOOI}gemeente/gm0765"}
    assert (URIRef(f"{TOOI}gemeente/gm0765"), SKOS.prefLabel, Literal("gemeente Pekela", lang="nl")) in g


def test_an_eu_act_is_the_output_of_an_unknown_service_of_the_bodies_that_made_it(today):
    g = graph(FMX4)
    assert isinstance(service_of(g), BNode)
    assert authorities(g) == {f"{CORPORATE_BODY}CONSIL", f"{CORPORATE_BODY}EP"}


def test_a_dmn_whose_deployment_names_no_service_is_the_output_of_an_unknown_one(today):
    # The recorded deployment has no source.
    g = graph(DMN)
    service = service_of(g)
    assert isinstance(service, BNode)
    assert set(g.predicates(service)) == {RDF.type}
    assert authorities(g) == set()
    assert "flevoland" not in g.serialize(format="turtle")


def test_a_dmn_by_key_whose_deployment_names_no_service_is_the_output_of_an_unknown_one(today):
    # Deployed from the Camunda Modeler: its source names a tool, not a service.
    g = graph("DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1")
    assert isinstance(service_of(g), BNode)


def dmn_answers(answers, deployment):
    data = (FIXTURES / "operaton" / "e62cb255-data.xml").read_bytes()
    answers({
        f"{ENGINE}/deployment/{DEPLOYMENT}/resources/{RESOURCE}/data": data,
        f"{ENGINE}/deployment/{DEPLOYMENT}": deployment,
    })


def test_a_dmn_whose_deployment_names_its_service_is_the_output_of_that_service(today, answers):
    service = "https://identifier.overheid.nl/tooi/id/upl/oorg/directoraat-generaal-toeslagen/zorgtoeslag/"
    dmn_answers(answers, json.dumps({"id": DEPLOYMENT, "source": service}).encode())
    g = graph(DMN)
    assert service_of(g) == URIRef(service)
    assert not [o for o in g.objects(None, CPRMV.isOutputOf) if isinstance(o, BNode)]


def test_a_deployment_that_cannot_be_read_leaves_the_service_unknown(today, answers):
    dmn_answers(answers, {"error": "URLError", "reason": "connection refused"})
    assert isinstance(service_of(graph(DMN)), BNode)


def test_a_source_that_cannot_be_reached_leaves_the_authority_out(today, answers):
    bwb = (FIXTURES / "bwb" / "BWBR0015703_2025-07-01_0.xml").read_bytes()
    answers({
        "https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0015703/2025-07-01_0/xml/BWBR0015703_2025-07-01_0.xml": bwb,
        "https://zoekservice.overheid.nl/sru/Search?x-connection=BWB&operation=searchRetrieve&version=2.0&maximumRecords=1&query=dcterms.identifier=BWBR0015703%20and%20overheidbwb.geldigheidsdatum=2025-07-01":
            {"error": "URLError", "reason": "connection refused"},
    })
    g = graph(BWB)
    assert isinstance(service_of(g), BNode)
    assert authorities(g) == set()


def test_cellar_that_cannot_be_reached_leaves_the_authors_out(today, answers):
    doc = (FIXTURES / "cellar" / "83e4752e-DOC_2.xml").read_bytes()
    answers({
        "https://publications.europa.eu/resource/cellar/83e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02/DOC_2": doc,
        sys.modules["eucellar"].authors_url("83e4752e-f2e5-11e8-9982-01aa75ed71a1"):
            {"error": "URLError", "reason": "refused"},
    })
    assert authorities(graph(FMX4)) == set()


# ----------------------------------------------------------------- the BWB structure

TOESTAND = b"""<?xml version="1.0" encoding="utf-8"?>
<toestand bwb-id="BWBR0035474" inwerkingtreding="2026-12-22">
  <wetgeving soort="ministeriele-regeling"><regeling><regeling-tekst>
    <hoofdstuk label="Hoofdstuk 4"><kop><titel>Energie</titel></kop>
      <titeldeel label="Titel 4.5"><kop><titel>Isolatie</titel></kop>
        <paragraaf label="Paragraaf 4.5.1"><kop><titel>Dak</titel></kop>
          <sub-paragraaf label="Subparagraaf 4.5.1.1">
            <artikel label="Artikel 4.5.2"><al>Subsidie voor dakisolatie.</al></artikel>
          </sub-paragraaf>
        </paragraaf>
      </titeldeel>
    </hoofdstuk>
  </regeling-tekst></regeling></wetgeving>
</toestand>"""


def test_every_level_of_a_law_leads_to_its_articles(today, answers):
    answers({
        "https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0035474/2026-12-22_0/xml/BWBR0035474_2026-12-22_0.xml": TOESTAND,
        "https://zoekservice.overheid.nl/sru/Search?x-connection=BWB&operation=searchRetrieve&version=2.0&maximumRecords=1&query=dcterms.identifier=BWBR0035474%20and%20overheidbwb.geldigheidsdatum=2026-12-22":
            {"error": "URLError", "reason": "refused"},
    })
    path = "BWBR0035474_2026-12-22_0, Hoofdstuk 4, Titel 4.5, Paragraaf 4.5.1, Subparagraaf 4.5.1.1, Artikel 4.5.2"
    g = graph(path)
    assert Literal("Subsidie voor dakisolatie.", lang="nl") in set(g.objects(None, CPRMV.definition))
    # a division's title is its definition
    whole = graph("BWBR0035474_2026-12-22_0")
    assert Literal("Isolatie", lang="nl") in set(whole.objects(None, CPRMV.definition))


# ----------------------------------------------------------------- matching a name

ON = date(2026, 12, 1)
ENTRIES = [
    {"id": "m-ez-old", "name": "ministerie van Economische Zaken", "type": competent_authority.TOOI_TYPES + "Ministerie",
     "_begin": None, "_end": date(2010, 10, 13)},
    {"id": "m-ezk", "name": "ministerie van Economische Zaken en Klimaat", "type": competent_authority.TOOI_TYPES + "Ministerie",
     "_begin": date(2010, 10, 14), "_end": None},
    {"id": "m-fin", "name": "ministerie van Financiën", "type": competent_authority.TOOI_TYPES + "Ministerie",
     "_begin": None, "_end": None},
    {"id": "g-pekela", "name": "gemeente Pekela", "type": competent_authority.TOOI_TYPES + "Gemeente",
     "_begin": None, "_end": None},
    {"id": "logius", "name": "Logius", "type": competent_authority.TOOI_TYPES + "Organisatieonderdeel",
     "_begin": None, "_end": None},
    {"id": "w-1", "name": "waterschap Rijn en IJssel", "type": competent_authority.TOOI_TYPES + "Waterschap",
     "_begin": None, "_end": None},
    {"id": "w-2", "name": "waterschap Rijn en IJssel-Oost", "type": competent_authority.TOOI_TYPES + "Waterschap",
     "_begin": None, "_end": None},
    {"id": "nameless", "name": None, "type": None, "_begin": None, "_end": None},
]


@pytest.mark.parametrize("name, kind, prefix, found", [
    ("Financiën", "Ministerie", "ministerie van", "m-fin"),
    # the older, shorter name of a ministry; the organisation of that name has ended
    ("Economische Zaken", "Ministerie", "ministerie van", "m-ezk"),
    ("Pekela", "Gemeente", "gemeente", "g-pekela"),
    # a name as it is, of any kind
    ("Logius", "Ministerie", "ministerie van", "logius"),
    ("Logius", None, None, "logius"),
    # a trailing comma and spaces, as a signature has them
    (" Financiën, ", "Ministerie", "ministerie van", "m-fin"),
    # two names start the same way: none is chosen
    ("Rijn", "Waterschap", "waterschap", None),
    ("Onbekend", "Gemeente", "gemeente", None),
    ("", None, None, None),
])
def test_a_name_is_matched_to_one_organisation(name, kind, prefix, found):
    assert competent_authority.match(ENTRIES, name, kind, prefix, ON) == found


def test_today_is_the_date_by_default():
    assert competent_authority.match(ENTRIES, "Financiën", "Ministerie", "ministerie van") == "m-fin"


class Method:
    """A method as competent_authority.find sees it."""

    def __init__(self, register=None, node=None):
        self.organisation_register = node
        kg = Graph()
        if node is not None:
            kg.add((node, CPRMV.id, Literal("roo-catalogus", lang="en")))
        self.app = type("App", (), {"cprmvsettings": {"CPRMVMETHODS_KG": kg},
                                    "cprmvmethods": {"roo_catalogus": register} if register else {}})()


class Register:
    def __init__(self, entries=None, failure=None):
        self.entries, self.failure = entries, failure

    def catalogue(self):
        if self.failure:
            raise self.failure
        return self.entries


NODE = URIRef("https://cprmv.open-regels.nl/0.4.4/methods/roo-catalogus")


def test_without_a_register_an_organisation_is_kept_by_its_name():
    assert competent_authority.find(Method(), "Financiën") == (None, "Financiën")
    # a register node the instance has no module for
    assert competent_authority.find(Method(node=NODE), "Financiën") == (None, "Financiën")


def test_a_register_that_cannot_be_read_keeps_the_name():
    failure = sys.modules["utils.errors"].SourceFailed("ROO is down")
    method = Method(Register(failure=failure), NODE)
    assert competent_authority.find(method, "Financiën") == (None, "Financiën")


def test_a_register_finds_the_organisation():
    method = Method(Register(ENTRIES), NODE)
    assert competent_authority.find(method, "Financiën", "Ministerie", "ministerie van") == (
        "m-fin", "ministerie van Financiën")


def test_a_name_the_register_does_not_know_is_kept_on_a_blank_organisation():
    g = Graph()
    ruleset, service = URIRef("urn:rs"), BNode()
    g.add((ruleset, CPRMV.isOutputOf, service))
    competent_authority.attach(g, [(None, "Raad voor de Rechtspraak"), (None, None), (None, "")])
    (organisation,) = set(g.objects(service, CV.hasCompetentAuthority))
    assert isinstance(organisation, BNode)
    assert (organisation, SKOS.prefLabel, Literal("Raad voor de Rechtspraak", lang="nl")) in g


def test_a_named_service_replaces_the_blank_one():
    g = Graph()
    ruleset, service = URIRef("urn:rs"), BNode()
    g.add((ruleset, CPRMV.isOutputOf, service))
    g.add((service, RDF.type, CPSV.PublicService))
    competent_authority.output_of_service(g, "https://example.org/service")
    assert set(g.objects(ruleset, CPRMV.isOutputOf)) == {URIRef("https://example.org/service")}
    assert not list(g.predicate_objects(service))


# ----------------------------------------------------------------- the methods' edges


def bare(module, cls, config=None, settings=None):
    """A method object without its instance's configuration: only what the edge needs."""
    method = object.__new__(getattr(sys.modules[module], cls))
    method.config = config or URIRef("urn:no-config")
    method.organisation_register = None
    method.app = type("App", (), {"cprmvsettings": {"CPRMVMETHODS_KG": settings or Graph()},
                                  "cprmvmethods": {}, "SSL_CONTEXT": None})()
    return method


def blank_ruleset():
    g = Graph()
    g.add((URIRef("urn:rs"), CPRMV.isOutputOf, BNode()))
    return g


def test_a_bwb_method_without_an_sru_service_names_no_authority():
    method = bare("repository_overheid_nl", "repository_overheid_nl_bwb")
    assert method.authorities({sys.modules["utils.constants"].CPRMVSERVE["id_parts"]: {}}) == []


def test_a_creator_without_a_name_is_left_out():
    from lxml import etree
    xml = etree.fromstring(b'<cvdr xmlns:dcterms="http://purl.org/dc/terms/"><dcterms:creator scheme="overheid:Gemeente"> </dcterms:creator>'
                           b'<dcterms:creator scheme="overheid:Onbekend">Ergens</dcterms:creator></cvdr>')
    g = blank_ruleset()
    bare("repository_overheid_nl", "repository_overheid_nl_cvdr").complete_output_of(g, xml, {})
    (organisation,) = set(g.objects(None, CV.hasCompetentAuthority))
    assert (organisation, SKOS.prefLabel, Literal("Ergens", lang="nl")) in g


def test_a_cellar_id_that_names_no_work_asks_nothing(sources):
    g = blank_ruleset()
    parts = sys.modules["utils.constants"].CPRMVSERVE["id_parts"]
    bare("eucellar", "eucellar_fmx4").complete_output_of(g, None, {parts: {"rulesetid": "not-a-uuid"}})
    assert not list(g.objects(None, CV.hasCompetentAuthority))


def test_an_sru_answer_that_is_not_xml_is_no_record(answers):
    answers({"https://zoekservice.overheid.nl/sru/x": b"Service unavailable"})
    assert bare("frbr_sru", "frbr_sru").sru_record("https://zoekservice.overheid.nl/sru/x") is None


def test_an_operaton_method_without_an_engine_reads_no_deployment():
    method = bare("operaton", "operaton")
    assert method.deployment_source({"deploymentid": "d"}) is None


# ----------------------------------------------------------------- in the default format (#117)


def test_the_default_format_names_the_competent_authority_by_its_iri(today):
    body = client.get("/rules/CVDR677883_1").json()
    (service,) = [v for k, v in body.items() if k == str(CPRMV.isOutputOf)]
    assert "@id" not in service  # the service is unknown: a blank node
    authority = service[str(CV.hasCompetentAuthority)]
    assert authority["@id"] == f"{TOOI}gemeente/gm0765"
    assert authority[str(SKOS.prefLabel)] == "gemeente Pekela"
