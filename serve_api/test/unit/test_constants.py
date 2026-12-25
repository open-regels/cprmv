"""src/utils/constants.py: the version and the version-free form of an IRI."""
import pytest

from ...src.utils.constants import anyVersionOf, read_version


def test_the_version_is_read_from_pyproject(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.3"\n')
    assert read_version(tmp_path / "pyproject.toml") == "1.2.3"


@pytest.mark.parametrize("version", ['"1.2"', '"v1.2.3"', "3"])
def test_a_version_that_is_not_major_minor_patch_is_refused(tmp_path, version):
    (tmp_path / "pyproject.toml").write_text(f"[project]\nversion = {version}\n")
    with pytest.raises(ValueError, match="is not MAJOR.MINOR.PATCH"):
        read_version(tmp_path / "pyproject.toml")


def test_any_version_of_an_iri_is_its_local_name():
    assert anyVersionOf("https://standaarden.open-regels.nl/standards/cprmv/0.4.1#Rule") == "Rule"
    assert anyVersionOf("https://standaarden.open-regels.nl/standards/cprmv/0.4.4#Rule") == "Rule"


def test_an_iri_without_a_fragment_is_kept_whole():
    assert anyVersionOf("http://example.org/rule") == "http://example.org/rule"
