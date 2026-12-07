"""Review Focus 2 at the routes: a source that fails, and what /rules and /raw answer.

Each failure is the one source request a dated BWB rule set makes. The API reports
the failure in the body; that it does so with status 200 is #67.
"""
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from ...src.serve import app

client = TestClient(app)

BWB = "BWBR0015703_2025-07-01_0"
URL = ("https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0015703/2025-07-01_0/xml/"
       "BWBR0015703_2025-07-01_0.xml")
FAILURES = {
    "500": ({"error": "HTTPError", "status": 500, "reason": "Internal Server Error"}, "HTTP Error 500"),
    "refused": ({"error": "URLError", "reason": "connection refused"}, "connection refused"),
    "timeout": ({"error": "timeout", "reason": "timed out"}, "timed out"),
}
ROUTES = {
    "rules": ("/rules/{}", "error"),
    "raw": ("/raw/{}", "error retrieving raw Rule Set publication"),
}


def get(route):
    return client.get(ROUTES[route][0].format(quote(BWB, safe="")))


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("failure", FAILURES)
def test_a_failing_source_is_reported(today, answers, route, failure):
    answer, message = FAILURES[failure]
    answers({URL: answer})
    body = get(route).json()
    assert message in body[ROUTES[route][1]]


@pytest.mark.xfail(strict=True, reason="#67: every error answers 200")
@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("failure", FAILURES)
def test_a_failing_source_is_not_answered_with_200(today, answers, route, failure):
    answers({URL: FAILURES[failure][0]})
    assert get(route).status_code >= 400
