"""frbr_sru: finding the version in force on a date through an SRU service."""
from pathlib import Path

import pytest

from ...src.serve import CPRMVSERVE, detect_publication

SRU = ("https://zoekservice.overheid.nl/sru/Search?x-connection=BWB&operation=searchRetrieve&version=2.0"
       "&maximumRecords=1&query=dcterms.identifier=BWBR0015703%20and%20overheidbwb.geldigheidsdatum=2026-12-01")
RECORDED = (Path(__file__).resolve().parents[1] / "fixtures/bwb/sru-BWBR0015703.xml").read_bytes()


def id_parts(publication):
    return publication[CPRMVSERVE["id_parts"]]


def test_the_version_in_force_is_found(today, sources):
    parts = id_parts(detect_publication("BWBR0015703"))
    assert (parts["date"], parts["index"], parts["cprmvid"]) == ("2026-07-01", "0", "BWBR0015703_2026-07-01_0")
    assert sources.requests[0].url == SRU


def test_a_date_in_the_id_is_the_date_asked_for(today, sources):
    with pytest.raises(Exception, match="no recording"):
        detect_publication("BWBR0015703_2025-01-01_latest")
    assert sources.requests[-1].url.endswith("geldigheidsdatum=2025-01-01")


def test_an_answer_without_records_finds_nothing(today, answers):
    answers({SRU: b'<searchRetrieveResponse xmlns="http://docs.oasis-open.org/ns/search-ws/sruResponse"/>'})
    parts = id_parts(detect_publication("BWBR0015703"))
    assert (parts["date"], parts["index"]) == ("unknown", "unknown")


def test_an_answer_that_is_not_xml_is_an_error(today, answers):
    answers({SRU: b"Service unavailable"})
    with pytest.raises(Exception, match="error parsing retrieved publication versioning information"):
        detect_publication("BWBR0015703")


def test_an_invalid_date_is_an_error(today, answers):
    answers({SRU: RECORDED.replace(b">2026-07-01</overheidbwb:geldigheidsperiode_startdatum",
                                   b">soon</overheidbwb:geldigheidsperiode_startdatum")})
    with pytest.raises(Exception, match="invalid publication valid-from date"):
        detect_publication("BWBR0015703")


def test_an_unexpected_location_is_an_error(today, answers):
    answers({SRU: RECORDED.replace(b"https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0015703/2026-07-01_0",
                                   b"https://elsewhere.example/BWBR0015703")})
    with pytest.raises(Exception, match="unexpected publication location url"):
        detect_publication("BWBR0015703")


def test_an_unreachable_service_is_an_error(today, answers):
    answers({SRU: {"error": "URLError", "reason": "connection refused"}})
    with pytest.raises(Exception, match="connection refused"):
        detect_publication("BWBR0015703")
