"""core_web and core_api: downloading a publication, its HTTP method and headers."""
import json

import pytest
from rdflib import Literal

from ...src.serve import app, detect_publication
from ...src.utils.constants import COREAPI

IOU = "https://acc.backend.linkeddata.open-regels.nl/v2/norms/?rulesetid=BWBR0015703&valid-on=2026-01-01"


def test_a_publication_is_downloaded_to_a_file(sources):
    publication = detect_publication("IOU-NORMS_BWBR0015703_2026-01-01_1")
    path = publication["method_module"].get_raw_publication(publication)
    assert json.loads(open(path, "rb").read())["data"]["total"] == 34
    assert publication["puburl"] == IOU
    assert sources.requests[-1].method == "GET"


def test_a_post_sends_the_query_as_a_json_body(monkeypatch, answers):
    recorded = answers({("POST", IOU): b'{"data": {}}'})
    publication = detect_publication("IOU-NORMS_BWBR0015703_2026-01-01_1")
    monkeypatch.setattr(publication["method_module"], "get_http_method", lambda: "POST")
    publication["method_module"].get_raw_publication(publication)
    request = recorded.requests[-1]
    assert request.method == "POST"
    assert request.body == b'{"rulesetid": "BWBR0015703", "valid-on": "2026-01-01"}'


def test_an_unreachable_source_is_an_error(answers):
    answers({IOU: {"error": "URLError", "reason": "connection refused"}})
    publication = detect_publication("IOU-NORMS_BWBR0015703_2026-01-01_1")
    with pytest.raises(Exception, match="connection refused"):
        publication["method_module"].get_raw_publication(publication)


@pytest.fixture
def dso_configured_as(monkeypatch):
    """Sets the configured HTTP method of the DSO method for one test."""
    module = app.cprmvmethods["dso"]
    kg = app.cprmvsettings["CPRMVMETHODS_KG"]
    before = kg.value(module.config, COREAPI["http-method"])

    def configure(value):
        kg.set((module.config, COREAPI["http-method"], Literal(value)))
        return module

    yield configure
    kg.set((module.config, COREAPI["http-method"], before))


def test_core_api_reads_the_http_method_from_the_configuration(dso_configured_as):
    assert dso_configured_as("POST").get_http_method() == "POST"
    assert dso_configured_as("GET").get_http_method() == "GET"


def test_core_api_reads_the_headers_from_the_configuration():
    assert app.cprmvmethods["dso"].headers == {
        "Accept": "application/xml", "Content-Type": "application/xml", "x-api-key": "pass_on_from_request"}
