from datetime import date
from time import monotonic
from urllib.parse import quote, urlencode
from urllib.request import Request
import json

from OrganisationRegister import AcknowledgedOrganisation, OrganisationRegister
import core_web
from core_api import core_api
from core_json import core_json
from rdflib import URIRef, BNode
from rdflib.namespace import RDF
from utils.constants import CPSV, COREAPI, CPRMVMETHODS, CPRMVSERVE
from utils.errors import SourceFailed

class roo(OrganisationRegister, core_api, core_json):

    def get_organisation_by_ruleset(self, rulesetid):
        return AcknowledgedOrganisation()

    def determin_method(self, json_data, publication):
        return CPRMVMETHODS["roo"]

    def get_cprmv_rule_set_from_raw_publication(self, g, raw, publication):
        super().get_cprmv_rule_set_from_raw_publication(g, raw, publication)

    def determin_output_of_object(self, g, json_data, publication):
        svc = BNode() # Note this service is not (yet) in any service register
        org = URIRef('https://identifier.overheid.nl/tooi/id/ministerie/mnre1034') # BZK
        g.add((org, RDF.type, CPSV.PublicOrganisation))
        channel = BNode() # An api forms the channel (type=Other) for this service
        g.add((channel, RDF.type, CPSV.Channel))
        g.add((channel, URIRef('http://purl.org/dc/terms/type'), URIRef('http://data.europa.eu/snb/com-channel/c_8106f76d'))) # "Other" channel
        g.add((channel, COREAPI["api-base-url"], URIRef('https://api-organisaties.overheid.nl/v1/')))
        g.add((channel, CPSV["ownedBy"], URIRef('https://identifier.overheid.nl/tooi/id/oorg/oorg10117'))) # Channel owned by KOOP (part of Logius)
        g.add((svc, RDF.type, CPSV.PublicService))
        g.add((svc, CPSV["hasCompetentAuthority"] ,org))
        g.add((svc, CPSV["hasChannel"],  channel))
        return svc

    # ROO's identifiers of an organisation (oin, uri, organisatiecode, ...), by one of them.
    def identifiers_by(self, key, value):
        publication = self.interpret_publication_id(f"ROO.{key}={value}")
        if publication is None:
            return {}
        raw = self.get_raw_publication(publication)
        with open(raw) as f:
            record = json.load(f)
        return record if isinstance(record, dict) else {}

    # A TOOI URI names an organisation by its code, the last part of the URI, which ROO
    # looks up (#80).
    def identifier_of(self, organisation_iri, scheme):
        if not organisation_iri.startswith("https://identifier.overheid.nl/tooi/id/"):
            return None
        value = self.identifiers_by("organisatiecode", organisation_iri.rsplit("/", 1)[-1]).get(scheme)
        return str(value) if value else None

    def organisation_with(self, scheme, value):
        uri = self.identifiers_by(scheme, value).get("uri")
        return str(uri) if uri else None


class roo_uri(roo):
    pass

# TOOI's SPARQL endpoint, which ROO's list lacks: the dates organisations began and ended on,
# so the catalogue can be read as valid on a date (#80). One query for all of them.
TOOI_SPARQL = "https://standaarden.overheid.nl/tooi/sparql"
TOOI_DATES_QUERY = ("PREFIX tooiont: <https://identifier.overheid.nl/tooi/def/ont/> "
                    "SELECT ?org ?begin ?end WHERE { { ?org tooiont:begindatum ?begin } "
                    "UNION { ?org tooiont:einddatum ?end } }")
TOOI_DATES_URL = f"{TOOI_SPARQL}?{urlencode({'query': TOOI_DATES_QUERY})}"
TOOI_TYPES = "https://identifier.overheid.nl/tooi/def/ont/"

# How long the catalogue is kept in memory: ROO's list and TOOI's dates change rarely, and a
# search while typing must not cost a call to either.
CACHE_SECONDS = 3600
_cache = {}


def clear_cache():
    _cache.clear()


# The whole register as one rule set (ROO_{date}_{index}), and the catalogue that
# /organisations searches. Each organisation is named by its TOOI URI, in /rules as in
# /organisations, and the catalogue is sorted by it, so an entry keeps its id and its
# place across requests (#80).
class roo_catalogus(roo):

    # The rule set: one rule per organisation, with the organisation's TOOI URI as its id.
    def get_json_data(self, raw):
        return {entry["uri"]: entry for entry in sorted(super().get_json_data(raw), key=lambda e: e["uri"])}

    def fetch_json(self, url, accept):
        req = Request(url, headers={"Accept": accept})
        # url is ROO's list, from repository-publication-location-format in the method data
        # that ships in the image, or TOOI_DATES_URL above: no request input reaches it.
        # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
        with core_web.urlopen(req, context=self.app.SSL_CONTEXT) as response:
            return json.load(response)

    # Every organisation in ROO, with TOOI's dates, sorted by TOOI URI; kept for CACHE_SECONDS.
    def catalogue(self):
        cached = _cache.get(self.config)
        if cached is not None and monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
        kg = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        list_url = str(kg.value(self.config, CPRMVSERVE["repository-publication-location-format"]))
        try:
            organisations = self.fetch_json(list_url, "application/json")
            dates = self.fetch_json(TOOI_DATES_URL, "application/sparql-results+json")["results"]["bindings"]
        except (OSError, ValueError, KeyError) as e:
            raise SourceFailed(f"The organisation register could not be read: {e}") from e
        begin = {d["org"]["value"]: date.fromisoformat(d["begin"]["value"]) for d in dates if "begin" in d}
        end = {d["org"]["value"]: date.fromisoformat(d["end"]["value"]) for d in dates if "end" in d}
        roo_uri = "roo_uri" in self.app.cprmvmethods
        entries = []
        for o in sorted(organisations, key=lambda e: e["uri"]):
            entries.append({
                "id": o["uri"],
                "name": o.get("label"),
                "type": o.get("type"),
                "register": self.register_id(),
                # The organisation's own record in ROO, through roo-uri, where the instance has it.
                "rules": "/rules/" + quote("ROOURI" + quote(o["uri"], safe=""), safe="") if roo_uri else None,
                "_begin": begin.get(o["uri"]),
                "_end": end.get(o["uri"]),
            })
        _cache[self.config] = (monotonic(), entries)
        return entries

    # The generic filters (q, id, valid_on) and the two this module declares: type, a TOOI
    # class by its short name (Gemeente) or its URI, and code, an organisation code (gm0344),
    # the last part of the TOOI URI. An organisation is valid on a date from its begin date
    # up to and including its end date, as TOOI gives them.
    def find(self, filters, offset, limit):
        q = filters.get("q")
        q = q.casefold() if q else None
        kind = filters.get("type")
        if kind and "/" not in kind:
            kind = TOOI_TYPES + kind
        code = filters.get("code")
        code = code.casefold() if code else None
        valid_on = filters.get("valid_on")
        hits = []
        for e in self.catalogue():
            if q is not None and q not in (e["name"] or "").casefold():
                continue
            if filters.get("id") and e["id"] != filters["id"]:
                continue
            if kind and e["type"] != kind:
                continue
            if code is not None and e["id"].rsplit("/", 1)[-1].casefold() != code:
                continue
            if valid_on is not None and ((e["_begin"] and valid_on < e["_begin"]) or (e["_end"] and valid_on > e["_end"])):
                continue
            hits.append(e)
        page = [{k: v for k, v in e.items() if not k.startswith("_")} for e in hits[offset:offset + limit]]
        return page, len(hits)
