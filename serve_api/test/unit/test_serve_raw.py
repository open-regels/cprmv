"""/raw/{rule_id_path}: the publication as the source published it."""
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from ...src.serve import app

client = TestClient(app)


def raw(path):
    return client.get(f"/raw/{quote(path, safe='')}")


@pytest.mark.parametrize("path, name, start", [
    ("BWBR0015703_2025-07-01_0, Artikel 20", "BWBR0015703_2025-07-01_0", b"<?xml"),
    ("CVDR677883", "CVDR677883", b"<?xml"),
    ("CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2", "CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2", b"<?xml"),
])
def test_a_publication_is_returned_as_a_file(today, path, name, start):
    response = raw(path)
    assert response.status_code == 200
    assert response.headers["content-disposition"] == f'attachment; filename="{name}"'
    assert response.content.startswith(start)


def test_the_file_is_what_the_source_answered(today):
    recorded = open("test/fixtures/bwb/BWBR0015703_2025-07-01_0.xml", "rb").read()
    assert raw("BWBR0015703_2025-07-01_0").content == recorded


def test_an_unknown_method_is_an_error(today):
    body = raw("UNKNOWN_ID_1234").json()
    assert body == {"error retrieving raw Rule Set publication":
                    "The reference to the Rule Set publication is not a valid reference..."}


def test_a_source_error_is_reported(today):
    body = raw("BWBR9999999_2025-07-01_0").json()
    assert "HTTP Error 301" in body["error retrieving raw Rule Set publication"]


def test_the_api_key_is_passed_on_and_not_returned(today, sources):
    value = "passed-on-not-returned"
    response = client.get(f"/raw/{quote('DSO_14_2026-01-01_1', safe='')}", headers={"x-api-key": value})
    sent = {name.lower(): v for name, v in sources.requests[-1].headers.items()}
    assert sent["x-api-key"] == value
    assert response.content.startswith(b"<?xml")
    assert value.encode() not in response.content
    assert value not in str(response.headers)


@pytest.mark.xfail(strict=True, reason="#67: every error answers 200")
@pytest.mark.parametrize("path", ["UNKNOWN_ID_1234", "BWBR9999999_2025-07-01_0"])
def test_an_error_is_not_answered_with_200(today, path):
    assert raw(path).status_code >= 400
