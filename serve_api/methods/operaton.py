from datetime import date, datetime, timedelta
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
import json
import re

import competent_authority
from core_web import core_web
from dmn13 import dmn13
from utils.constants import CPRMVSERVE
from utils.errors import NotFound, SourceFailed

# The deployment-based form names a DMN file by two Operaton UUIDs: {deploymentid}R{resourceid}.
UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
DEPLOYMENT_FORM = re.compile(rf"^{UUID}R{UUID}(_|$)")
# The last two parts of a key-based id: a date and a version (a number, or latest).
DATE_AND_VERSION = re.compile(r"^(?P<key>.+)_(?P<date>\d{4}-\d{2}-\d{2})_(?P<index>\d+|latest)$")
# A deployment's source that names a service: its IRI (the CPSV editor's convention).
SERVICE_IRI = re.compile(r"^https?://\S+$")
# Operaton reports and filters deployment times in this form.
OPERATON_TIME = "%Y-%m-%dT%H:%M:%S.%f%z"
# A deployment's date is its date in the Netherlands, where the DMNs are deployed.
DUTCH_TIME = ZoneInfo("Europe/Amsterdam")


class operaton(core_web, dmn13):
    """DMNs in an Operaton engine, by decision key or by deployment and resource id (#81).

    Key-based: DMN1.3_{key}_{date}_{index}, where key is the decision's key (the DMN's
    decision id), index is Operaton's version of that key and date the day that version
    was deployed. DMN1.3_{key} and DMN1.3_{key}_{date}_latest give the latest version
    deployed by today or by the end of date; the answer carries the id of the version
    found. Keys may contain _ and R.

    Deployment-based: DMN1.3_{deploymentid}R{resourceid}_{date}_{index}, a DMN file in
    one deployment. Recognised by its two UUIDs; date and index are not used.

    Only decisions deployed without a tenant are found, as the public reader sees them.
    """

    def interpret_rulesetid(self, rulesetid):
        deploymentid = ''
        resourceid = ''
        operatonids = rulesetid.split('R')
        if len(operatonids) == 2:
            deploymentid = operatonids[0]
            resourceid = operatonids[1]
        return deploymentid, resourceid

    def interpret_publication(self, publication):
        deploymentid, resourceid = self.interpret_rulesetid(publication[CPRMVSERVE['id_parts']]['rulesetid'])
        publication[CPRMVSERVE['id_parts']]['deploymentid'] = deploymentid
        publication[CPRMVSERVE['id_parts']]['resourceid'] = resourceid
        return publication

    def interpret_publication_id(self, publication_id):
        cprmvMethods = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        key_format = cprmvMethods.value(self.config, CPRMVSERVE["key-id-format"])
        engine = cprmvMethods.value(self.config, CPRMVSERVE["operaton-engine-rest-url"])
        if key_format is None or engine is None:
            return super().interpret_publication_id(publication_id)
        prefix = str(key_format).split('{', 1)[0]
        if not publication_id.startswith(prefix):
            return None
        rest = publication_id[len(prefix):]
        if rest == '' or DEPLOYMENT_FORM.match(rest):
            return super().interpret_publication_id(publication_id)
        return self.interpret_key_based_id(str(key_format), str(engine), rest)

    def interpret_key_based_id(self, key_format, engine, rest):
        parts = DATE_AND_VERSION.match(rest)
        if parts is None:
            key, on, version = rest, None, 'latest'
        else:
            key, on, version = parts['key'], parts['date'], parts['index']
        definitions = f"{engine.rstrip('/')}/decision-definition"
        if version == 'latest':
            found = self.latest_version(definitions, key, on)
        else:
            found = self.read_json(f"{definitions}?" + urlencode(
                {"key": key, "version": version, "withoutTenantId": "true"}))
            if not found:
                raise NotFound(f"Operaton has no version {version} of the decision {key}.")
            found = found[0]
        deployment = self.read_json(f"{engine.rstrip('/')}/deployment/{quote(found['deploymentId'])}")
        deployed_on = self.dutch_date(deployment['deploymentTime'])
        if on is not None and version != 'latest' and deployed_on != on:
            raise NotFound(f"Version {version} of the decision {key} was deployed on {deployed_on}, not on {on}: "
                           f"its id is {key_format.format(key=key, date=deployed_on, index=version)}.")
        resources = self.read_json(f"{engine.rstrip('/')}/deployment/{quote(found['deploymentId'])}/resources")
        resource = next((r for r in resources if r.get('name') == found.get('resource')), None)
        if resource is None:
            raise SourceFailed(f"Operaton lists no resource {found.get('resource')} in the deployment of {key}.")
        id_parts = {
            "key": key,
            "date": deployed_on,
            "index": str(found['version']),
            "deploymentid": found['deploymentId'],
            "resourceid": resource['id'],
            # The deployment's source: the IRI of the service it was deployed for, if any.
            "source": deployment.get('source'),
        }
        id_parts["rulesetid"] = key
        id_parts["cprmvid"] = key_format.format_map(id_parts)
        return {CPRMVSERVE['id_parts']: id_parts}

    # The service the DMN is an output of, when its deployment's source names one by its IRI.
    # Otherwise it stays the blank service the transformation gives: which service produced
    # it, Operaton does not tell.
    def complete_output_of(self, g, xml, publication):
        source = self.deployment_source(publication[CPRMVSERVE['id_parts']])
        if source and SERVICE_IRI.match(source):
            competent_authority.output_of_service(g, source)

    def deployment_source(self, id_parts):
        if 'source' in id_parts:
            return id_parts['source']
        cprmvMethods = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        engine = cprmvMethods.value(self.config, CPRMVSERVE["operaton-engine-rest-url"])
        deploymentid = id_parts.get('deploymentid')
        if engine is None or not deploymentid:
            return None
        try:
            deployment = self.read_json(f"{str(engine).rstrip('/')}/deployment/{quote(deploymentid)}")
        except (OSError, SourceFailed) as e:
            print(f"the deployment {deploymentid} could not be read: {e}")
            return None
        return deployment.get('source') if isinstance(deployment, dict) else None

    # The latest version of the key deployed by the end of the given date (Dutch time),
    # or of all if no date is given.
    def latest_version(self, definitions, key, on):
        query = {"key": key, "withoutTenantId": "true", "sortBy": "version", "sortOrder": "desc"}
        versions = self.read_json(f"{definitions}?" + urlencode(query))
        if not versions:
            raise NotFound(f"Operaton has no decision with the key {key}.")
        if on is None:
            return versions[0]
        end_of_day = datetime.combine(date.fromisoformat(on) + timedelta(days=1), datetime.min.time(), DUTCH_TIME)
        later = self.read_json(f"{definitions}?" + urlencode(
            {"key": key, "withoutTenantId": "true", "deployedAfter": self.operaton_time(end_of_day)}))
        later_ids = {d['id'] for d in later}
        earlier = [d for d in versions if d['id'] not in later_ids]
        if not earlier:
            raise NotFound(f"Operaton has no version of the decision {key} deployed on or before {on}.")
        return earlier[0]

    @staticmethod
    def operaton_time(moment):
        # With milliseconds, as Operaton writes them: 2026-01-16T00:00:00.000+0100
        return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}" + moment.strftime("%z")

    @staticmethod
    def dutch_date(operaton_time):
        return datetime.strptime(operaton_time, OPERATON_TIME).astimezone(DUTCH_TIME).date().isoformat()

    def read_json(self, url):
        request = Request(url, headers={"Accept": "application/json"})
        # The URL starts with the instance's operaton-engine-rest-url, from
        # data/cprmvmethods.ttl in the image; the id only fills query values and the
        # deployment id Operaton itself returned, so it cannot change the host.
        # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
        with urlopen(request, context=self.app.SSL_CONTEXT) as response:
            body = response.read()
        try:
            return json.loads(body)
        except ValueError:
            raise SourceFailed(f"Operaton answered {url} with something that is not JSON.")
