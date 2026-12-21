"""operaton: DMNs by decision key, or by deployment and resource id (#81).

Recorded from operaton.open-regels.nl on 21 December 2026. RONL_BijstandsnormBedragen
has five versions: 1 deployed on 2025-09-05, 2 to 5 on 2026-01-15. Its key holds both
an _ and an R, which the id parsing must not split on.
"""
import sys
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, URIRef

from ...src.serve import app, detect_publication, CPRMV, CPRMVSERVE

# The method modules are imported as top-level modules (see conftest.py).
operaton = sys.modules["operaton"].operaton
DUTCH = ZoneInfo("Europe/Amsterdam")

client = TestClient(app)
KEY = "RONL_BijstandsnormBedragen"
ENGINE = "https://operaton.open-regels.nl/engine-rest/"
LATEST = f"DMN1.3_{KEY}_2026-01-15_5"
FIRST = f"DMN1.3_{KEY}_2025-09-05_1"


def id_parts(ident):
    publication = detect_publication(ident)
    assert type(publication["method_module"]).__name__ == "operaton_open_regels_nl"
    return publication[CPRMVSERVE["id_parts"]]


def rules(path):
    return client.get("/rules/" + quote(path, safe=""), params={"format": "turtle"})


@pytest.mark.parametrize("ident, cprmvid", [
    # Without a date: the latest version today.
    (f"DMN1.3_{KEY}", LATEST),
    # The latest version deployed by the end of a date.
    (f"DMN1.3_{KEY}_2025-12-31_latest", FIRST),
    (f"DMN1.3_{KEY}_2026-01-15_latest", LATEST),
    # A version on the date it was deployed.
    (FIRST, FIRST),
])
def test_a_key_based_id_names_the_version_it_found(ident, cprmvid):
    parts = id_parts(ident)
    assert parts["cprmvid"] == cprmvid
    assert parts["key"] == KEY


def test_a_key_based_id_downloads_the_dmn_of_that_version():
    parts = id_parts(FIRST)
    assert (parts["deploymentid"], parts["resourceid"]) == (
        "4812cd4f-8a6f-11f0-ae3d-16c17641fb98", "4812f460-8a6f-11f0-ae3d-16c17641fb98")


def test_a_rule_set_by_key_has_the_id_of_the_version():
    response = rules(f"DMN1.3_{KEY}")
    assert response.status_code == 200, response.text[:300]
    graph = Graph().parse(data=response.text, format="turtle")
    assert LATEST in {str(o) for o in graph.objects(None, CPRMV.id)}


def test_a_version_on_another_date_is_404_and_names_its_id():
    response = rules(f"DMN1.3_{KEY}_2026-01-01_1")
    assert response.status_code == 404
    assert FIRST in response.text


@pytest.mark.parametrize("ident, message", [
    ("DMN1.3_NoSuchDecision_Key", "no decision with the key NoSuchDecision_Key"),
    (f"DMN1.3_{KEY}_2025-01-01_latest", "no version of the decision"),
])
def test_a_key_or_version_operaton_does_not_have_is_404(ident, message):
    response = rules(ident)
    assert response.status_code == 404
    assert message in response.text


def test_the_deployment_based_form_still_works():
    parts = id_parts("DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1")
    assert (parts["deploymentid"], parts["resourceid"]) == (
        "e62cb254-0e74-11f1-a5e9-f68ed60940f5", "e62cb255-0e74-11f1-a5e9-f68ed60940f5")
    assert "key" not in parts


def test_an_answer_that_is_not_json_is_502(answers):
    answers({f"{ENGINE}decision-definition?key=Decision_K&withoutTenantId=true&sortBy=version&sortOrder=desc": b"<html/>"})
    response = rules("DMN1.3_Decision_K")
    assert response.status_code == 502
    assert "is not JSON" in response.text


def test_a_deployment_without_the_resource_is_502(answers):
    versions = b'[{"id": "Decision_K:1:x", "key": "Decision_K", "version": 1, "resource": "k.dmn", "deploymentId": "d"}]'
    answers({
        f"{ENGINE}decision-definition?key=Decision_K&withoutTenantId=true&sortBy=version&sortOrder=desc": versions,
        f"{ENGINE}deployment/d": b'{"id": "d", "deploymentTime": "2026-03-01T10:00:00.000+0100"}',
        f"{ENGINE}deployment/d/resources": b'[{"id": "r", "name": "other.dmn"}]',
    })
    response = rules("DMN1.3_Decision_K")
    assert response.status_code == 502
    assert "no resource k.dmn" in response.text


@pytest.mark.parametrize("operaton_time, day", [
    ("2026-01-15T18:19:33.367+0100", "2026-01-15"),
    # Late in the evening in UTC is the next day in the Netherlands, summer and winter.
    ("2026-06-30T22:30:00.000+0000", "2026-07-01"),
    ("2026-12-31T23:30:00.000+0000", "2027-01-01"),
])
def test_a_deployment_date_is_the_dutch_date(operaton_time, day):
    assert operaton.dutch_date(operaton_time) == day


@pytest.mark.parametrize("moment, text", [
    (datetime(2026, 1, 16, tzinfo=DUTCH), "2026-01-16T00:00:00.000+0100"),
    (datetime(2026, 7, 1, tzinfo=DUTCH), "2026-07-01T00:00:00.000+0200"),
])
def test_a_time_is_written_as_operaton_reads_it(moment, text):
    assert operaton.operaton_time(moment) == text


def test_a_version_operaton_does_not_have_is_404(answers):
    answers({f"{ENGINE}decision-definition?key=Decision_K&version=7&withoutTenantId=true": b"[]"})
    response = rules("DMN1.3_Decision_K_2026-01-01_7")
    assert response.status_code == 404
    assert "no version 7 of the decision Decision_K" in response.text


def test_an_operaton_method_without_a_key_format_reads_only_the_deployment_form():
    # The operaton module itself names no engine; only an instance such as
    # operaton.open-regels.nl does, with the formats it inherits from iou-operaton.
    module = operaton(app, URIRef("https://example.org/an-operaton-without-configuration"))
    assert module.interpret_publication_id("DMN1.3_RONL_BijstandsnormBedragen") is None
