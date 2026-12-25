from datetime import date
from time import monotonic
import json
import re

import core_web
from core_api import core_api
from sttr import sttr
from ServiceRegister import AcknowledgedService, ServiceRegister
from OrganisationRegister import AcknowledgedOrganisation
from core_json import core_json
from rdflib import Graph, URIRef, Literal, BNode
from rdflib.namespace import RDF
from utils.constants import CPSV, CPRMV, CPRMVMETHODS
from utils.errors import CannotAnswer, MissingApiKey, NotFound, SourceFailed

# The DSO's list of rule sets, which pages itself (from 1, at most 500 a page) and
# filters on an organisation's OIN and a date (#80).
DSO_LIST = ("https://service.omgevingswet.overheid.nl/publiek/toepasbare-regels/api/"
            "toepasbareregelsuitvoerengegevens/v1/toepasbareRegels")
DSO_PAGE_SIZE = 500
# The activity a rule set is about, at the end of its functioneleStructuurRef, after the
# kind of rule set (Conclusie, Maatregelen, IndieningsvereistenVergunning, ...).
ACTIVITY = re.compile(r"(nl\.imow-[^/]*\.activiteit\.[^/]+)$")
OIN = re.compile(r"^\d{20}$")
# How long one organisation's services are kept: each read costs DSO calls on the
# caller's key, and its fair-use limit (#80).
CACHE_SECONDS = 3600
_cache = {}


def clear_cache():
    _cache.clear()

class dso(core_api, sttr):

    def get_cprmv_rule_set_from_raw_publication(self, g, raw, publication):
        super().get_cprmv_rule_set_from_raw_publication(g, raw, publication)
        self.determin_output_of_object(g, publication)

    def determin_output_of_object(self, g, publication):
        # return the related knowledge for the cprmv:isOuputOf relation to g which is the service and organisation
        # as competent_authority attached to it following CPSV-AP
        cprmvMethods = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        serviceregister_method_module = None
        serviceregister_method_id = str(cprmvMethods.value(subject=self.service_register , predicate=CPRMV.id)).replace('-','_').replace('.','_')
        print(f"Accessing ServiceRegister Method: {serviceregister_method_id}")
        if serviceregister_method_id in self.app.cprmvmethods:
            serviceregister_method_module = self.app.cprmvmethods[serviceregister_method_id]
            print("ServiceRegister Method module found")
        svc = serviceregister_method_module.get_service_by_ruleset(publication)
        org = serviceregister_method_module.get_acknowledged_organisation_by_service(svc)
        svcnode = BNode()
        orgnode = BNode()
        g.add((svcnode, RDF.type, CPSV.PublicService))
        g.add((svcnode, CPSV.identifier, Literal(svc.ref)))
        g.add((orgnode, RDF.type, CPSV.PublicOrganisation))
        g.add((orgnode, CPSV.preferredLabel, Literal(org.ref)))
        g.add((svcnode, CPSV.has_competent_authority, orgnode))
        g.add((g.value(predicate=RDF.type, object=CPRMV.DecisionModel), CPRMV.isOutputOf, svcnode))

class dso_service_register(ServiceRegister, core_api, core_json):

    def get_service_by_ruleset(self, publication):
        g = Graph()
        self.get_cprmv_rule_set_from_publication(g, publication)
        subj = g.value(predicate=CPRMV.id, object=Literal("functioneleStructuurRef", lang="nl"))
        print(f"determined subj node: {subj}")
        service = str(g.value(subject=subj, predicate=CPRMV.definition))
        print(f"determined CPSV-AP service: {service}")
        organisation = str(g.value(subject=g.value(predicate=CPRMV.id, object=Literal('oin', lang="nl")), predicate=CPRMV.definition))
        print(f"determined CPSV-AP organisation: {organisation}")
        return AcknowledgedService(service, organisation)

    def get_acknowledged_organisation_by_service(self, acknowledged_service):
        # DSO uses OIN numbers to indicate organisations while the configuration may indicate a different type of identifier that needs to be looked up
        # in the utilised organisation register using the provided OIN number. The OrganisationRegister method utilised must accept OIN numbers as the ruleset id
        # (the part of the first id in the cprmvid path exluding the method prefix and valid date and index parts)
        key = 'uri' # we always want the uri type of identifier given the oin number as this is the main type used when accessing the ROO api
        oin = acknowledged_service.get_organisation().ref
        cprmvMethods = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        organisationregister_method_module = None
        organisationregister_method_id = str(cprmvMethods.value(subject=self.organisation_register , predicate=CPRMV.id)).replace('-','_').replace('.','_')
        print(f"Accessing OrganisationRegister Method: {organisationregister_method_id}")
        if organisationregister_method_id in self.app.cprmvmethods:
            organisationregister_method_module = self.app.cprmvmethods[organisationregister_method_id]
            print("OrganisationRegister Method module found")
        publication = organisationregister_method_module.interpret_publication_id('ROO.oin='+oin)
        g = Graph()
        organisationregister_method_module.get_cprmv_rule_set_from_publication(g, publication)
        print("loaded OrganisationRegister query result")
        subj = g.value(predicate=CPRMV.id, object=Literal(key, lang="nl"))
        print(f"found subject node: "+subj)
        orgkey = str(g.value(subject=subj, predicate=CPRMV.definition))
        print(f"oin: {oin} => uri: {orgkey}")
        return AcknowledgedOrganisation(orgkey)

    # The services of an organisation: one per DSO activity that the organisation has rule
    # sets for, valid on the date, with the ids of those rule sets (#80). The DSO lists rule
    # sets, not activities, so an organisation's rule sets are read whole and grouped; a
    # list of every organisation's would be the index that #80 leaves for later.
    def services_of(self, oin, valid_on):
        key = (oin, valid_on)
        cached = _cache.get(key)
        if cached is not None and monotonic() - cached[0] < CACHE_SECONDS:
            return cached[1]
        groups, page, pages = {}, 1, 1
        while page <= pages:
            listed = self.read_list(oin, valid_on, page)
            pages = listed.get("page", {}).get("totalPages", 0)
            for ruleset in listed.get("_embedded", {}).get("toepasbareRegels", []):
                found = ACTIVITY.search(str(ruleset.get("functioneleStructuurRef", "")))
                if found:
                    groups.setdefault(found.group(1), []).append(ruleset["identifier"])
            page += 1
        services = [(activity, sorted(ids)) for activity, ids in sorted(groups.items())]
        _cache[key] = (monotonic(), services)
        return services

    def read_list(self, oin, valid_on, page):
        url = f"{DSO_LIST}?oin={oin}&datum={valid_on.strftime('%d-%m-%Y')}&pageSize={DSO_PAGE_SIZE}&page={page}"
        req = core_web.Request(url)
        self.add_headers(req)  # Accept, and the caller's x-api-key, passed on
        try:
            # url is the DSO's list, a constant above, with an OIN of 20 digits and a date.
            # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
            with core_web.urlopen(req, context=self.app.SSL_CONTEXT) as response:
                return json.load(response)
        except (OSError, ValueError) as e:
            raise SourceFailed(f"The DSO's list of rule sets could not be read: {e}") from e

    # The OIN of the organisation asked for: an OIN as it is, or an IRI that the
    # organisation register this method utilizes converts.
    def oin_of(self, organisation):
        if OIN.match(organisation):
            return organisation
        register = self.utilized_organisation_register()
        oin = register.identifier_of(organisation, "oin") if register is not None else None
        if oin is None:
            raise NotFound(f"No OIN is known for the organisation {organisation}.")
        return oin

    def utilized_organisation_register(self):
        kg = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        name = str(kg.value(self.organisation_register, CPRMV.id)).replace('-', '_').replace('.', '_')
        return self.app.cprmvmethods.get(name)

    # The generic filters: organisation (needed: the DSO answers per organisation), q (part
    # of the activity's code: the DSO gives activities no name), id (one activity) and
    # valid_on. An entry names the activity, its organisation and its rule sets.
    def find(self, filters, offset, limit):
        organisation = filters.get("organisation")
        if not organisation:
            raise CannotAnswer("The DSO lists services per organisation: give organisation=, an IRI or an OIN.")
        if "x-api-key" not in self.app.current_request_headers.get():
            raise MissingApiKey("The DSO service register needs an x-api-key header, which it passes on to the DSO.")
        valid_on = filters.get("valid_on") or date.today()
        oin = self.oin_of(organisation)
        iri = organisation if not OIN.match(organisation) else (self.organisation_iri(oin) or organisation)
        q = (filters.get("q") or "").casefold()
        hits = [(a, ids) for a, ids in self.services_of(oin, valid_on)
                if (not q or q in a.casefold()) and (not filters.get("id") or filters["id"] == a)]
        entries = [{
            "id": activity,
            "name": None,
            "type": None,
            "register": self.register_id(),
            "rules": None,
            "organisation": iri,
            "rulesets": [f"DSO_{i}_{valid_on.isoformat()}_1" for i in ids],
        } for activity, ids in hits[offset:offset + limit]]
        return entries, len(hits)

    def organisation_iri(self, oin):
        register = self.utilized_organisation_register()
        return register.organisation_with("oin", oin) if register is not None else None

    # The reverse lookups of the ServiceRegister interface (#80).
    def get_services_by_organisation(self, acknowledged_organisation):
        entries, _ = self.find({"organisation": acknowledged_organisation.ref}, 0, DSO_PAGE_SIZE * 100)
        return [AcknowledgedService(e["id"], acknowledged_organisation.ref) for e in entries]

    def get_rulesets_by_service(self, acknowledged_service):
        entries, _ = self.find({"organisation": acknowledged_service.get_organisation().ref,
                                "id": acknowledged_service.ref}, 0, 1)
        return entries[0]["rulesets"] if entries else []

    def determin_method(self, json_data, publication):
        return CPRMVMETHODS["dso-service-register"]
