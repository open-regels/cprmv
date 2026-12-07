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
def dso_key():
    key = os.environ.get("DSO_API_KEY")
    if not key:
        pytest.skip("DSO_API_KEY is not set (the acceptance environment's secret)")
    return key
