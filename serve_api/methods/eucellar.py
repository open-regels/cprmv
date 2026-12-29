import json
import re
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request

import competent_authority
import core_web as web
from core_web import core_web
from fmx4 import fmx4
from utils.constants import CPRMVSERVE

CELLAR_SPARQL = "https://publications.europa.eu/webapi/rdf/sparql"
# A CELLAR item's rule set id starts with its work's id, a UUID: {work}.{expression}.{manifestation}.
WORK = re.compile(r"^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(\.|$)")


def authors_query(work):
    return ("PREFIX cdm: <http://publications.europa.eu/ontology/cdm#> SELECT ?agent WHERE { "
            f"<http://publications.europa.eu/resource/cellar/{work}> cdm:work_created_by_agent ?agent }}")


def authors_url(work):
    return f"{CELLAR_SPARQL}?{urlencode({'query': authors_query(work), 'format': 'application/sparql-results+json'})}"


class eucellar_fmx4(core_web, fmx4):

    # The EU bodies that made the act (cdm:work_created_by_agent), as CELLAR's corporate
    # body authority names them: the Parliament and the Council for a regulation of both.
    def complete_output_of(self, g, xml, publication):
        found = WORK.match(str(publication[CPRMVSERVE["id_parts"]].get("rulesetid", "")))
        if found is None:
            return
        try:
            # The URL is CELLAR's SPARQL endpoint, a constant above; the only input in the
            # query is a UUID that matched WORK.
            # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
            with web.urlopen(Request(authors_url(found.group(1))), context=self.app.SSL_CONTEXT) as response:
                bindings = json.load(response)["results"]["bindings"]
        except (URLError, ValueError, KeyError) as e:
            print(f"CELLAR did not say who made {found.group(1)}: {e}")
            return
        agents = [b["agent"]["value"] for b in bindings if b.get("agent", {}).get("type") == "uri"]
        competent_authority.attach(g, [(agent, None) for agent in agents])
