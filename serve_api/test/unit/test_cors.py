"""Browsers may read the API from any origin, and only read it (CORS, #80)."""
from fastapi.testclient import TestClient

from ...src.serve import app

client = TestClient(app)
ORIGIN = "https://cpsv-editor.open-regels.nl"


def test_a_read_from_another_origin_is_allowed():
    response = client.get("/", headers={"Origin": ORIGIN})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-credentials" not in response.headers


def test_an_error_is_readable_from_another_origin_too():
    response = client.get("/1.0.0/methods/bwb", headers={"Origin": ORIGIN})
    assert response.status_code == 404
    assert response.headers["access-control-allow-origin"] == "*"


def test_a_preflight_for_a_read_is_answered():
    response = client.options(
        "/rules/CVDR750157_1",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"
    assert set(response.headers["access-control-allow-methods"].split(", ")) == {"GET", "HEAD"}
    assert response.headers["access-control-max-age"] == "86400"


def test_a_preflight_for_anything_but_a_read_is_refused():
    response = client.options(
        "/rules/CVDR750157_1",
        headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 400


def test_a_preflight_with_the_api_key_header_is_refused():
    response = client.options(
        "/rules/CVDR750157_1",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-api-key",
        },
    )
    assert response.status_code == 400


def test_a_request_without_an_origin_gets_no_cors_headers():
    response = client.get("/")
    assert "access-control-allow-origin" not in response.headers
