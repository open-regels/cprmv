from datetime import date
from rdflib import BNode, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, XSD
from utils.constants import CPRMV, CPRMVSERVE, CPSV
from SerialisationMethod import SerialisationMethod
import json

# core serialisation method that can transform a publication that is serialised as JSON (not JSON-LD) into cprmv:RuleSet
class core_json(SerialisationMethod):

    def get_json_data(self, raw):
        print(f"opening raw publication from temp file {raw}")
        json_data = None
        with open(raw) as f:
           json_data = json.load(f)
        return json_data

    # A rule set that is published, or is to be, is the output of a service, also when
    # the method knows of none: the service is then implied, as a node of its own (#99).
    def determin_output_of_object(self, g, json_data, publication):
        service = BNode()
        g.add((service, RDF.type, CPSV.PublicService))
        return service

    # The method that read the rule set: its node in the method knowledge, so that the
    # output can carry the method's id and kinds (#69, #99).
    def determin_method(self, json_data, publication):
        return self.config

    # The date the rule set is valid from: the date it was found valid on, else the
    # date in its id, else today.
    def determin_valid_from(self, publication):
        id_parts = publication[CPRMVSERVE["id_parts"]]
        for candidate in (id_parts.get('valid-on'), id_parts.get('date')):
            try:
                return date.fromisoformat(str(candidate)).isoformat()
            except ValueError:
                continue
        return date.today().isoformat()

    def get_method_label(self):
        return self.app.cprmvsettings["CPRMVMETHODS_KG"].value(self.config, CPRMV.label)

    def get_cprmv_rule_set_from_raw_publication(self, g, raw, publication):
        methodLabel = self.get_method_label()
        print(f"transforming and loading {methodLabel} resource into CPRMV RuleSet ...")
        json_data = self.get_json_data(raw)
        return self.transform_json_into_ruleset(g, json_data, publication)

    def transform_json_into_ruleset(self, g, json_data, publication):
        cprmvid = publication[CPRMVSERVE["id_parts"]]['cprmvid']
        puburl = publication['puburl']
        ruleset = BNode()
        g.add((ruleset, RDF.type, CPRMV.RuleSet))
        g.add((ruleset, CPRMV.id, Literal(cprmvid, lang="nl")))
        # Based on the published file it was read from; the RDF output types it as the
        # rule set's FRBR Item (#99).
        g.add((ruleset, CPRMV.isBasedOn, URIRef(puburl)))
        g.add((ruleset, CPRMV.validFrom, Literal(self.determin_valid_from(publication), datatype=XSD.date)))
        g.add((ruleset, CPRMV.isOutputOf, self.determin_output_of_object(g, json_data, publication)))
        g.add((ruleset, CPRMV.hasMethod, self.determin_method(json_data, publication)))
        rules = Collection(g, BNode())
        self.transform_rules(g, json_data, publication, rules)
        g.add((ruleset, CPRMV.hasPart, rules.uri))
        return

    def transform_rules(self, g, json_data, publication, rules):
        ruleset = {}
        keyprefix=''
        if isinstance(json_data, list):
            ruleset = enumerate(json_data)
            keyprefix='item_'
        if isinstance(json_data, dict):
            ruleset = json_data.items()
        for key, value in ruleset:
            rule = BNode()
            g.add((rule, RDF.type, CPRMV.Rule))
            g.add((rule, CPRMV.id, Literal(keyprefix+str(key), lang="nl")))
            if isinstance(value, list) or isinstance(value, dict):
                hasparts = Collection(g, BNode())
                self.transform_rules(g, value, publication, hasparts)
                g.add((rule, CPRMV.hasPart, hasparts.uri))
            else:
                g.add((rule, CPRMV.definition, Literal(value)))
            rules.append(rule)
        return
