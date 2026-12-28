"""The image in its stack: Caddy in front, the API behind it, answering from recordings.

Coarse on purpose: the unit tests check what the routes answer; these check that the
built image, its data and Caddy's configuration work together.
"""
import json
import os
from pathlib import Path
from urllib.parse import quote

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import RDF

SECURITY_HEADERS = ("Strict-Transport-Security", "X-Content-Type-Options", "X-Frame-Options",
                    "X-XSS-Protection", "Permissions-Policy")


def rules(stack, ident, **params):
    return stack.get(f"/rules/{quote(ident, safe='')}", params=params)


def test_the_api_answers_from_the_recordings(stack):
    # Byte for byte the recording: the live backend stamps every answer with the time,
    # so this fails if the shim is not loaded and the API reaches the real source.
    recorded = (Path(__file__).resolve().parents[1] / "fixtures/iou/norms-BWBR0015703.body.json").read_bytes()
    assert stack.get(f"/raw/{quote('IOU-NORMS_BWBR0015703_2026-01-01_1', safe='')}").content == recorded


def test_health_reports_the_e2e_environment(stack):
    body = stack.get("/health").json()
    assert body["status"] == "ok" and body["environment"] == "e2e"


@pytest.mark.parametrize("ident, expected", [
    ("BWBR0015703_2025-07-01_0, Artikel 20, onderdeel a.", "onderdeel a."),
    ("CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2, Artikel 1", "lid 1."),
    ("DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1, "
     "LiteralExpression_2021", "LiteralExpression_2021"),
    # Operaton, a DMN by its decision key and version (#81).
    ("DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1", "DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1"),
    ("IOU-NORMS_BWBR0015703_2026-01-01_1", "IOU-NORMS_BWBR0015703_2026-01-01_1"),
])
def test_rules_from_each_kind_of_source(stack, ident, expected):
    response = rules(stack, ident, format="turtle")
    assert response.status_code == 200
    assert f'"{expected}"' in response.text


def test_organisations_through_the_register_modules(stack):
    # #80: the ROO catalogue, searched by name and paged, behind Caddy.
    response = stack.get("/organisations", params={"q": "utrecht", "valid_on": "2026-12-21", "page_size": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 13 and len(body["items"]) == 5
    assert 'rel="next"' in response.headers["link"]


def test_services_of_an_organisation_with_the_caller_s_key(stack):
    # #80: the DSO service register, through the organisation register it utilizes.
    response = stack.get("/services", headers={"x-api-key": "e2e-key"}, params={
        "organisation": "https://identifier.overheid.nl/tooi/id/gemeente/gm0344", "valid_on": "2026-12-21", "q": "dakkapel"})
    assert response.status_code == 200
    (service,) = response.json()["items"]
    assert service["rulesets"] == ["DSO_40346_2026-12-21_1"]


def test_the_service_model_repository_through_git(stack):
    # #113: the image's git reads the recorded repository (a bundle) into its cache.
    response = rules(stack, "SC_pv24_2026-03-01_2,thuisbatterij", format="turtle")
    assert response.status_code == 200 and '"thuisbatterij"@nl' in response.text
    package = stack.get(f"/raw/{quote('PS_pv24_thuisbatterij_2026-03-01_2', safe='')}")
    assert package.status_code == 200 and package.content.startswith(b"PK")


def test_a_rule_set_is_paged(stack):
    response = rules(stack, "BWBR0015703_2025-07-01_0", page=2, page_size=3)
    assert response.status_code == 200
    assert response.json()["total"] == 11 and 'rel="prev"' in response.headers["link"]


def test_a_raw_publication(stack):
    response = stack.get(f"/raw/{quote('BWBR0015703_2025-07-01_0', safe='')}")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == 'attachment; filename="BWBR0015703_2025-07-01_0"'
    assert response.content.startswith(b"<?xml")


def test_the_methods_of_the_current_version(stack):
    assert stack.get("/methods", params={"format": "turtle"}).status_code == 200


def test_a_frozen_version_is_served_from_the_image(stack):
    response = stack.get("/0.4.3/methods/bwb", params={"format": "turtle"})
    assert response.status_code == 200
    # The answer describes the 0.4.3 bwb method itself (#64), so Turtle writes its
    # IRI with a prefix: check the statement, not the text.
    frozen = "https://cprmv.open-regels.nl/0.4.3/methods/"
    graph = Graph().parse(data=response.text, format="turtle")
    assert (URIRef(frozen + "bwb"), RDF.type, URIRef(frozen + "module")) in graph


def test_the_specification_is_served(stack):
    response = stack.get("/respec/")
    assert response.status_code == 200 and "<html" in response.text.lower()


def test_caddy_adds_the_security_headers(stack):
    headers = stack.get("/health").headers
    assert [name for name in SECURITY_HEADERS if name not in headers] == []
    assert headers["X-Frame-Options"] == "DENY"


def test_mcp_answers(stack):
    response = stack.post("/mcp/", json={}, headers={"Accept": "application/json, text/event-stream"})
    assert response.status_code != 404


def test_the_deploy_status_is_served_by_caddy_not_by_the_api(stack, api):
    response = stack.get("/deploy-status.json")
    assert response.status_code == 200
    assert response.json() == json.loads(os.environ.get("E2E_DEPLOY_STATUS", '{"sha": "e2e"}'))
    assert response.headers["Cache-Control"] == "no-store"
    assert api.get("/deploy-status.json").status_code == 404


def test_the_api_key_is_in_no_response(stack):
    value = "e2e-passed-on-not-returned"
    response = stack.get(f"/rules/{quote('DSO_14_2026-01-01_1', safe='')}", headers={"x-api-key": value})
    assert response.status_code == 200 and "DSO_14_2026-01-01_1" in response.text
    assert value not in response.text
    assert value not in str(response.headers)
