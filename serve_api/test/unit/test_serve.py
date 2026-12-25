import pytest
from fastapi.testclient import TestClient
from ...src.serve import set_CPRMVMETHODSKG
from ...src.serve import app
from ...src.serve import CPRMV
from ...src.serve import CPRMVMETHODS
from ...src.serve import CPRMVSERVE
from ...src.utils.constants import VERSION
from ...src.serve import detect_publication
from ...src.serve import load_rule_set
from ...src.serve import get_rules
from ...src.utils.errors import ApiError
from ...src.serve import detect_cprmv_serve_reference_method_and_transform
from rdflib import Literal
from urllib.parse import quote as urlquote
from datetime import datetime

client = TestClient(app)


def test_get_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"CPRMV Rules Serve API": VERSION}

HEALTH_ENV = (
    "BUILD_SHA", "BUILD_RUN", "BUILD_RELEASE", "CPRMV_IMAGE_DIGEST", "CPRMV_ENVIRONMENT",
)


def test_health_reports_build_and_digest(monkeypatch):
    monkeypatch.setenv("BUILD_SHA", "abc123")
    monkeypatch.setenv("BUILD_RUN", "42")
    monkeypatch.setenv("CPRMV_IMAGE_DIGEST", "sha256:feed")
    monkeypatch.setenv("CPRMV_ENVIRONMENT", "acceptance")
    monkeypatch.setenv("BUILD_RELEASE", "v2026.11.0")
    response = client.get("/health")
    assert response.status_code == 200
    assert list(response.json().keys()) == [
        "status", "version", "environment", "release", "build", "image",
    ]
    assert response.json() == {
        "status": "ok",
        "version": VERSION,
        "environment": "acceptance",
        "release": "v2026.11.0",
        "build": {"sha": "abc123", "run": "42"},
        "image": {"digest": "sha256:feed"},
    }


def test_health_reports_null_when_unset(monkeypatch):
    for name in HEALTH_ENV:
        monkeypatch.delenv(name, raising=False)
    body = client.get("/health").json()
    assert body["environment"] is None
    assert body["release"] is None
    assert body["build"] == {"sha": None, "run": None}
    assert body["image"] == {"digest": None}


def test_health_treats_empty_as_null(monkeypatch):
    for name in HEALTH_ENV:
        monkeypatch.setenv(name, "")
    body = client.get("/health").json()
    assert body["environment"] is None
    assert body["release"] is None
    assert body["build"] == {"sha": None, "run": None}
    assert body["image"] == {"digest": None}


def test_health_reads_the_release_per_request(monkeypatch):
    monkeypatch.setenv("BUILD_RELEASE", "v2026.11.0")
    assert client.get("/health").json()["release"] == "v2026.11.0"
    monkeypatch.setenv("BUILD_RELEASE", "v2026.12.1")
    assert client.get("/health").json()["release"] == "v2026.12.1"

def test_detect_cprmv_serve_reference_method_and_transform():
    assert detect_cprmv_serve_reference_method_and_transform('') == None
    with pytest.raises(Exception) as raised:  # #87: a zichtdatum is refused until #85
        detect_cprmv_serve_reference_method_and_transform('jci1.31:c:BWBR0015703&hoofdstuk=3&paragraaf=3.2&artikel=20&z=2025-07-01&g=2025-07-01')
    assert raised.value.http_status == 400
    assert detect_cprmv_serve_reference_method_and_transform('jci1.3:c:BWBR0015703&hoofdstuk=3&paragraaf=3.2&artikel=20&g=2025-07-01') == '/rules/BWBR0015703_2025-07-01_latest%2CHoofdstuk%203%2CParagraaf%203.2%2CArtikel%2020'

@pytest.mark.parametrize("cprmvid, module, id_parts", [
    # The deployment-based form; the key-based one is in test_methods_operaton.py (#81).
    ("DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_B_1", "operaton_open_regels_nl",
     {"rulesetid": "e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5", "date": "B", "index": "1",
      "cprmvid": "DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_B_1",
      "deploymentid": "e62cb254-0e74-11f1-a5e9-f68ed60940f5", "resourceid": "e62cb255-0e74-11f1-a5e9-f68ed60940f5"}),
    ("BWBAA_BB_0", "repository_overheid_nl_bwb",
     {"rulesetid": "AA", "date": "BB", "index": "0", "cprmvid": "BWBAA_BB_0"}),
    ("CVDAA_4", "repository_overheid_nl_cvdr",
     {"rulesetid": "AA", "date": "na", "index": "4", "cprmvid": "CVDAA_4"}),
    ("CFMX4AA_DOC_2", "eucellar_fmx4", {"rulesetid": "AA", "docid": "DOC_2", "cprmvid": "CFMX4AA_DOC_2"}),
    ("DSO_14_2026-01-01_1", "dso",
     {"rulesetid": "14", "date": "2026-01-01", "index": "1", "cprmvid": "DSO_14_2026-01-01_1"}),
])
def test_detect_publication(cprmvid, module, id_parts):
    publication = detect_publication(cprmvid)
    assert type(publication["method_module"]).__name__ == module
    assert publication[CPRMVSERVE["id_parts"]] == id_parts


@pytest.mark.parametrize("cprmvid", ["BWBR0015703_2025-07-01_2026-12-01", "BWBR0015703_2025-07-01_x", "CVDR613930_new"])
def test_detect_publication_refuses_an_unsupported_version_part(cprmvid):
    # #87: the BWB repository redirected such an id to the first version of the law.
    with pytest.raises(Exception) as raised:
        detect_publication(cprmvid)
    assert raised.value.http_status == 400
    assert "is not supported: use a number, or latest" in str(raised.value)


def test_detect_publication_unknown_identifier():
    assert detect_publication("UNKNOWN") is None


def test_detect_cprmv_serve_unknown_method():
    with pytest.raises(ApiError) as raised:
        get_rules("UNKNOWN")
    assert raised.value.http_status == 404
    assert str(raised.value) == '{"error": "No supported publication repository use identifiers with the format of the given Ruleset Id."}'
