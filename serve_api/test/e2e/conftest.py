"""The e2e tests talk to the running stack over HTTP, never to the API in-process.

Run with --confcutdir=serve_api/test/e2e, so the unit tests' conftest.py (which
imports the API) is not loaded:

    pytest --confcutdir=serve_api/test/e2e serve_api/test/e2e

E2E_BASE_URL is Caddy's plain-HTTP site (default http://localhost); E2E_API_URL the
API's own port, published on loopback by the tier's compose file (default
http://127.0.0.1:8000).
"""
import os

import httpx
import pytest


@pytest.fixture(scope="session")
def stack():
    with httpx.Client(base_url=os.environ.get("E2E_BASE_URL", "http://localhost"), timeout=60) as client:
        yield client


@pytest.fixture(scope="session")
def api():
    with httpx.Client(base_url=os.environ.get("E2E_API_URL", "http://127.0.0.1:8000"), timeout=60) as client:
        yield client
