"""Live tests: the deployed acceptance site, with the real sources behind it.

Run with --confcutdir=serve_api/test/live, so the unit tests' conftest.py (which
imports the API) is not loaded:

    pytest --confcutdir=serve_api/test/live serve_api/test/live

LIVE_BASE_URL defaults to https://acc.cprmv.open-regels.nl. DSO_API_KEY, when set, is
sent as x-api-key to the DSO rule sets only; without it those tests are skipped.
"""
import os

import httpx
import pytest


@pytest.fixture(scope="session")
def site():
    base_url = os.environ.get("LIVE_BASE_URL", "https://acc.cprmv.open-regels.nl")
    # The real sources answer in seconds, some of them slowly.
    with httpx.Client(base_url=base_url, timeout=120) as client:
        yield client


@pytest.fixture(scope="session")
def dso_site(site):
    """A client that sends DSO_API_KEY as x-api-key.

    The key stays inside the client and inside key_is_echoed(): no test gets it as an
    argument or compares it in an assert, because pytest prints both when a test
    fails, and e2e-live posts that output in an issue.
    """
    if not os.environ.get("DSO_API_KEY"):
        pytest.skip("DSO_API_KEY is not set (the acceptance environment's secret)")
    with httpx.Client(base_url=site.base_url, timeout=site.timeout,
                      headers={"x-api-key": os.environ["DSO_API_KEY"]}) as client:
        yield client


def key_is_echoed(response):
    """Whether DSO_API_KEY came back in the response, without showing it."""
    key = os.environ.get("DSO_API_KEY", "")
    return bool(key) and (key in response.text or any(key in v for v in response.headers.values()))
