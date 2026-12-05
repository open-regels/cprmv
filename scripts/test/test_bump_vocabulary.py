"""Tests for scripts/bump-vocabulary.py, on a small fake repository."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "bump-vocabulary.py"
spec = importlib.util.spec_from_file_location("bump_vocabulary", SCRIPT)
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

CONFIG_JS = """var respecConfig = {
  publishDate: "2026-11-06",
  publishVersion: "1.2.3",

  previousPublishVersion: "1.2.2",
  previousPublishDate: "2026-10-02",
};
"""

PACKAGE_JSON = """{
  "name": "cprmv-respec",
  "version": "1.2.3",
  "description": "Spec",
  "main": "1.2.3",
  "dependencies": {"respec": "^1.2.3"}
}
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8", newline="")


@pytest.fixture
def fake_repo(tmp_path):
    r = tmp_path
    write(r / "serve_api/pyproject.toml", '[project]\nname = "cprmv"\nversion = "1.2.3"\ndependencies = ["x==1.2.3"]\n')
    write(r / "html/package.json", PACKAGE_JSON)
    write(r / "html/js/config.js", CONFIG_JS)
    write(r / "html/js/organisation-config.js",
          '  href: "https://standaarden.open-regels.nl/standards/cprmv/1.2.3/",\n')
    write(r / "serve_api/test/cprmvmethods.test.ttl",
          '@prefix cprmv: <https://standaarden.open-regels.nl/standards/cprmv/1.2.3#> .\nx owl:versionInfo "1.2.3" .\n')
    # The previous vocabulary, which must stay as it is.
    write(r / "rdf/1.2.2/cprmv.ttl", "@prefix cprmv: <https://standaarden.open-regels.nl/standards/cprmv/1.2.2#> .\n")
    v = r / "rdf/1.2.3"
    write(v / "cprmv.ttl", '@prefix cprmv: <https://standaarden.open-regels.nl/standards/cprmv/1.2.3#> .\n'
                           'cprmv: owl:versionInfo "1.2.3" .\n')
    write(v / "cprmvmethods.ttl", "@prefix m: <https://cprmv.open-regels.nl/1.2.3/methods/> .\r\nm:a a m:b .\r\n")
    write(v / "methods/beta/method.ttl", "m:beta a m:x . # 1.2.3\n")
    write(v / "methods/alpha/method.ttl", "m:alpha a m:x .")  # no final newline: cat keeps it so
    write(v / "methods/alpha/alpha2cprmv.xsl", '<x v="1.2.3"/>\n')
    write(v / "methods/beta/README.md", "Regulation nr. 10.4.3012 and 1.2.30\n")
    write(v / "methods/.!1!.DS_Store", b"\x00\x01binary")
    write(v / "methods/logo.png", b"\x89PNG\r\n\x1a\n\x00\xff1.2.3")
    # The API's current data, as make methods made it.
    B.regenerate_data(r, "1.2.3")
    return r


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def no_generator(calls):
    def run(cmd, **kwargs):
        calls.append((cmd, kwargs))
    return run


def failing(on):
    """A run that fails on the call whose command contains on."""
    def run(cmd, **kwargs):
        if any(on in str(part) for part in cmd):
            raise B.subprocess.CalledProcessError(1, cmd)
    return run


def test_only_whole_versions_are_replaced():
    text = "1.2.3 x1.2.3 1.2.30 11.2.3 1.2.3.4 v1.2.3/ 10.2.3 nr. 101.2.3 end 1.2.3."
    assert B.replace_version(text, "1.2.3", "1.2.4") == \
        "1.2.4 x1.2.4 1.2.30 11.2.3 1.2.3.4 v1.2.4/ 10.2.3 nr. 101.2.3 end 1.2.4."


def test_the_version_in_a_regulation_number_is_left_alone():
    text = "Verordening (EU) nr. 10.4.3012 (PB L 159)"
    assert B.replace_version(text, "0.4.3", "0.4.4") == text


def test_current_versions_reads_every_place(fake_repo):
    versions = B.current_versions(fake_repo)
    assert set(versions.values()) == {"1.2.3"}
    assert len(versions) == 6


def test_the_places_must_agree_before_a_bump(fake_repo, capsys):
    write(fake_repo / "html/js/config.js", 'var respecConfig = {\n  publishVersion: "1.2.2",\n};\n')
    before = tree(fake_repo)
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == before
    assert "html/js/config.js" in capsys.readouterr().err


def test_a_missing_place_is_a_disagreement(fake_repo, capsys):
    (fake_repo / "html/js/organisation-config.js").write_text("nothing here\n")
    before = tree(fake_repo)
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == before
    assert "organisation-config.js" in capsys.readouterr().err


@pytest.mark.parametrize("new", ["1.2.3", "1.2.2", "0.9.9"])
def test_the_new_version_must_be_higher(fake_repo, new):
    before = tree(fake_repo)
    assert B.main([new], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == before


def test_versions_compare_as_numbers(fake_repo):
    assert B.main(["1.2.10"], fake_repo, run=no_generator([])) == 0
    assert (fake_repo / "rdf/1.2.10").is_dir()


def test_an_existing_vocabulary_folder_is_not_overwritten(fake_repo):
    write(fake_repo / "rdf/1.2.4/keep.ttl", "mine\n")
    before = tree(fake_repo)
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == before


@pytest.mark.parametrize("new", ["1.2", "1.2.4\n", "v1.2.4", "1.2.4.1", "", "1.2.04", "01.2.4"])
def test_a_version_that_is_not_x_y_z_is_refused(fake_repo, new):
    before = tree(fake_repo)
    assert B.main([new], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == before


def test_usage(fake_repo):
    assert B.main([], fake_repo, run=no_generator([])) == 2
    assert B.main(["1.2.4", "1.2.5"], fake_repo, run=no_generator([])) == 2


def test_the_vocabulary_is_copied_and_renumbered(fake_repo):
    old = tree(fake_repo / "rdf/1.2.3")
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    new = tree(fake_repo / "rdf/1.2.4")
    assert tree(fake_repo / "rdf/1.2.3") == old
    assert b"cprmv/1.2.4#" in new["cprmv.ttl"] and b'"1.2.4"' in new["cprmv.ttl"]
    assert b"1.2.3" not in new["cprmv.ttl"]
    # Line endings are kept.
    assert new["cprmvmethods.ttl"] == b"@prefix m: <https://cprmv.open-regels.nl/1.2.4/methods/> .\r\nm:a a m:b .\r\n"
    assert new["methods/beta/README.md"] == b"Regulation nr. 10.4.3012 and 1.2.30\n"
    assert set(new) == set(old) - {"methods/.!1!.DS_Store"}


def test_macos_files_are_not_copied(fake_repo):
    B.main(["1.2.4"], fake_repo, run=no_generator([]))
    assert not list((fake_repo / "rdf/1.2.4").rglob("*DS_Store"))


def test_binary_files_are_copied_unchanged(fake_repo):
    B.main(["1.2.4"], fake_repo, run=no_generator([]))
    assert (fake_repo / "rdf/1.2.4/methods/logo.png").read_bytes() == b"\x89PNG\r\n\x1a\n\x00\xff1.2.3"


def test_the_methods_of_the_old_version_are_frozen(fake_repo):
    data = fake_repo / "serve_api/data"
    before = {f: (data / f).read_bytes() for f in ["cprmvmethods.ttl", "cprmv.ttl"]}
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    assert {f: (data / "1.2.3" / f).read_bytes() for f in before} == before


def test_an_existing_frozen_copy_is_kept_when_it_matches(fake_repo):
    data = fake_repo / "serve_api/data"
    (data / "1.2.3").mkdir()
    for f in ["cprmvmethods.ttl", "cprmv.ttl"]:
        # The same content with other line endings, as a Windows checkout has it.
        (data / "1.2.3" / f).write_bytes((data / f).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    kept = tree(data / "1.2.3")
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    assert tree(data / "1.2.3") == kept


def test_an_existing_frozen_copy_that_differs_is_refused(fake_repo, capsys):
    write(fake_repo / "serve_api/data/1.2.3/cprmvmethods.ttl", "something else\n")
    write(fake_repo / "serve_api/data/1.2.3/cprmv.ttl", "something else\n")
    before = tree(fake_repo)
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == before
    assert "serve_api/data/1.2.3" in capsys.readouterr().err


def test_all_places_name_the_new_version(fake_repo):
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    assert set(B.current_versions(fake_repo).values()) == {"1.2.4"}
    package = json.loads((fake_repo / "html/package.json").read_text(encoding="utf-8"))
    assert (package["version"], package["main"], package["dependencies"]["respec"]) == ("1.2.4", "1.2.4", "^1.2.3")
    assert 'x==1.2.3' in (fake_repo / "serve_api/pyproject.toml").read_text(encoding="utf-8")
    fixture = (fake_repo / "serve_api/test/cprmvmethods.test.ttl").read_text(encoding="utf-8")
    assert "1.2.3" not in fixture and "cprmv/1.2.4#" in fixture


def test_an_optional_place_is_set_when_it_exists(fake_repo):
    write(fake_repo / "html/full-package.json", PACKAGE_JSON)
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    package = json.loads((fake_repo / "html/full-package.json").read_text(encoding="utf-8"))
    assert (package["version"], package["main"]) == ("1.2.4", "1.2.4")


def test_data_is_regenerated_as_make_methods_does(fake_repo):
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    data = fake_repo / "serve_api/data"
    v = fake_repo / "rdf/1.2.4"
    assert (data / "cprmv.ttl").read_bytes() == (v / "cprmv.ttl").read_bytes()
    # cprmvmethods.ttl, then every method.ttl in folder order, concatenated as cat does.
    assert (data / "cprmvmethods.ttl").read_bytes() == (
        (v / "cprmvmethods.ttl").read_bytes()
        + (v / "methods/alpha/method.ttl").read_bytes()
        + (v / "methods/beta/method.ttl").read_bytes()
    )
    assert (data / "alpha2cprmv.xsl").read_bytes() == b'<x v="1.2.4"/>\n'


def test_the_generator_is_run_in_html(fake_repo):
    calls = []
    assert B.main(["1.2.4"], fake_repo, run=no_generator(calls)) == 0
    assert len(calls) == 2  # the check that the generator can run, then the generator
    cmd, kwargs = calls[-1]
    assert cmd[-1] == "shaclgen.py"
    assert Path(kwargs["cwd"]) == fake_repo / "html"
    assert kwargs.get("check") is True


def test_the_closing_message_names_what_is_left(fake_repo, capsys):
    B.main(["1.2.4"], fake_repo, run=no_generator([]))
    out = capsys.readouterr().out
    assert "1.2.3 -> 1.2.4" in out
    assert "CHANGELOG.md" in out and "ReSpec" in out


def test_a_second_run_changes_nothing(fake_repo):
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    after = tree(fake_repo)
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == after


def test_the_previous_publication_is_the_old_version(fake_repo):
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 0
    config = (fake_repo / "html/js/config.js").read_text(encoding="utf-8")
    assert 'publishVersion: "1.2.4"' in config
    assert 'previousPublishVersion: "1.2.3"' in config
    assert 'previousPublishDate: "2026-11-06"' in config
    # Set at publication, by hand.
    assert 'publishDate: "2026-11-06"' in config


def test_data_that_differs_from_the_vocabulary_is_refused(fake_repo, capsys):
    """The frozen copy must be what rdf/<old>/ defines, not stale data."""
    write(fake_repo / "rdf/1.2.3/methods/beta/method.ttl", "m:beta a m:changed .\n")
    before = tree(fake_repo)
    assert B.main(["1.2.4"], fake_repo, run=no_generator([])) == 1
    assert tree(fake_repo) == before
    assert "make methods" in capsys.readouterr().err


def test_without_a_working_generator_nothing_is_written(fake_repo, capsys):
    before = tree(fake_repo)
    assert B.main(["1.2.4"], fake_repo, run=failing("import rdflib")) == 1
    assert tree(fake_repo) == before
    assert "rdflib" in capsys.readouterr().err


def test_a_generator_that_fails_says_the_bump_is_incomplete(fake_repo, capsys):
    assert B.main(["1.2.4"], fake_repo, run=failing("shaclgen.py")) == 1
    err = capsys.readouterr().err
    assert "incomplete" in err
    assert "python shaclgen.py" in err and "git restore" in err and "rdf/1.2.4" in err
