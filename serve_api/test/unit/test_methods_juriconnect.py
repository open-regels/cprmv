"""juriconnect: a Juriconnect reference to a /rules path."""
import pytest

from ...src.serve import app


def transform(reference):
    return app.cprmvmethods["juriconnect"].transform_reference(reference)


def test_a_dated_reference(today):
    assert transform("jci1.31:c:BWBR0015703&artikel=20&o=a&g=2025-07-01") == (
        "/rules/BWBR0015703_2025-07-01_latest%2CArtikel%2020%2Conderdeel%20a")


def test_a_zichtdatum_is_refused(today):
    # #87: z went into the version part of the id, and the BWB repository answered it
    # with the first version of the law. Refused until the zichtdatum is supported (#85).
    with pytest.raises(Exception) as raised:
        transform("jci1.31:c:BWBR0015703&artikel=20&o=a&g=2025-07-01&z=2025-07-01")
    assert raised.value.http_status == 400
    assert "zichtdatum (z=2025-07-01) is not supported yet" in str(raised.value)


def test_without_a_date_the_version_in_force_today(today):
    assert transform("jci1.3:c:BWBR0015703&artikel=20") == "/rules/BWBR0015703_2026-12-01_latest%2CArtikel%2020"


def test_an_unknown_location_part_is_ignored(today):
    assert transform("jci1.3:c:BWBR0015703&artikel=20&kleur=rood") == (
        "/rules/BWBR0015703_2026-12-01_latest%2CArtikel%2020")


@pytest.mark.parametrize("reference", [
    "jci1.2:c:BWBR0015703&artikel=20",  # only 1.3 and 1.31
    "jci1.3:c:BWBR001570&artikel=20",  # a BWB id has 8 characters after BWB
    "jci1.3:c:BWBR0015703&artikel",  # a location part without a value
    "https://wetten.overheid.nl/BWBR0015703",  # not a Juriconnect reference
])
def test_an_unsupported_reference_is_not_transformed(today, reference):
    assert transform(reference) is None
