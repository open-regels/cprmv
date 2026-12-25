"""After each deploy of acc: a handful of requests per source, against the real sources.

These find what the recordings cannot: a source that changed its answers, its address
or its certificate. Assertions stay coarse (status, content type, an identifier that
does not change), because live content does.
"""
from urllib.parse import quote

import pytest

from conftest import key_is_echoed


def rules(site, ident, **kwargs):
    return site.get(f"/rules/{quote(ident, safe='')}", params={"format": "turtle"}, **kwargs)


def test_health(site):
    body = site.get("/health").json()
    assert body["status"] == "ok" and body["environment"] == "acceptance"


@pytest.mark.parametrize("ident, expected", [
    # BWB, a dated version: its text no longer changes.
    ("BWBR0015703_2025-07-01_0, Artikel 20, onderdeel a.", "onderdeel a."),
    # BWB, the version in force today: found through the SRU service.
    ("BWBR0015703, Artikel 20", "Artikel 20"),
    # CVDR, through its SRU service.
    ("CVDR677883, Artikel 5", "Artikel 5."),
    # EU CELLAR, Formex 4.
    ("CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2, Artikel 1", "lid 1."),
    # Operaton, a DMN deployment.
    ("DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1, "
     "LiteralExpression_2021", "LiteralExpression_2021"),
    # Operaton, a DMN by its decision key and version (#81).
    ("DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1", "DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1"),
    # The IOU norms backend.
    ("IOU-NORMS_BWBR0015703_2026-01-01_1", "IOU-NORMS_BWBR0015703_2026-01-01_1"),
    # The organisation register.
    ("ROO.organisatiecode=gm1926_2026-01-01_1", "ROO.organisatiecode=gm1926_2026-01-01_1"),
])
def test_rules_from_each_source(site, ident, expected):
    response = rules(site, ident)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert '"error"' not in response.text[:200], response.text[:300]
    assert f'"{expected}"' in response.text


def test_a_raw_publication(site):
    response = site.get(f"/raw/{quote('BWBR0015703_2025-07-01_0', safe='')}")
    assert response.status_code == 200
    assert response.content.startswith(b"<?xml")


def test_a_juriconnect_reference_redirects_to_its_rules(site):
    response = site.get("/ref", params={"reference": "jci1.31:c:BWBR0015703&artikel=20&g=2025-07-01"},
                        follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"].startswith("/rules/BWBR0015703_2025-07-01_latest")


def test_a_juriconnect_reference_with_a_zichtdatum_is_refused(site):
    # Until the zichtdatum is supported (#85); before #87 it served another version.
    response = site.get("/ref", params={"reference": "jci1.31:c:BWBR0015703&artikel=20&g=2025-07-01&z=2025-07-01"},
                        follow_redirects=False)
    assert response.status_code == 400


def test_an_eli_reference_redirects_to_cellar(site):
    response = site.get("/ref", params={"reference": "http://data.europa.eu/eli/reg/2018/1805/oj"},
                        follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"].startswith("http://publications.europa.eu/resource/cellar/")


def test_a_dso_rule_set(dso_site):
    # The key is never named here (see dso_site); a failure shows status and body only.
    response = rules(dso_site, "DSO_14_2026-01-01_1")
    if key_is_echoed(response):
        pytest.fail("The API answered with the x-api-key it was sent", pytrace=False)
    assert response.status_code == 200
    assert '"DSO_14_2026-01-01_1"' in response.text
