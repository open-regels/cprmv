"""What html/shaclgen.py generates is what is committed.

The generator runs as it does in the build, but on a temporary copy of its inputs:
in the checkout it would overwrite the committed files.

Run from the repository root: python -m pytest html/test
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HTML = Path(__file__).resolve().parents[1]
EXPECTED = Path(__file__).resolve().parent / "expected"

MARKDOWN = ["ch03.md", "methods.md", "modules.md", "api.md"]

# Committed with a hasPart arrow that the generator does not draw. The pull request
# that builds the specification in a container fixes the generator and removes this
# set; until then these are compared with html/test/expected/.
NOT_AS_COMMITTED = {"class.Rule.puml", "class.RuleSet.puml", "overview.puml"}

# Committed, but no longer generated and not used. The same pull request deletes them.
LEFTOVERS = {
    f"class.{name}.puml"
    for name in (
        "alef-regelspraak",
        "catala",
        "core-markdown",
        "core-python",
        "core-yaml",
        "core.api",
        "core.json",
        "core.web",
        "core.xml",
        "core.yaml",
        "cprmvapi",
        "eli",
        "eucellar",
        "flint",
        "frbr-sru",
        "git",
        "iou",
        "jas",
        "norms-backend.linkeddata.open-regels.nl",
        "open-regels.nl",
        "openfisca",
        "operaton.open-regels.nl",
        "regalgo",
        "regelrecht",
        "repository.overheid.nl",
    )
}

REGENERATE = (
    "The committed files differ from what shaclgen.py makes of rdf/. If the change is "
    "intended, run 'python shaclgen.py' in html/ and commit the result."
)


def text(path):
    # Line endings depend on the checkout, not on the generator.
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


@pytest.fixture(scope="session")
def generated(tmp_path_factory):
    """The html/ folder of a copy in which the generator has run."""
    version = json.loads((HTML / "package.json").read_text(encoding="utf-8"))["version"]
    root = tmp_path_factory.mktemp("spec")
    html = root / "html"
    (html / "puml").mkdir(parents=True)
    for name in ("shaclgen.py", "package.json"):
        shutil.copy(HTML / name, html)
    shutil.copytree(HTML.parent / "rdf" / version, root / "rdf" / version)
    run = subprocess.run([sys.executable, "shaclgen.py"], cwd=html, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    return html


def test_the_generator_writes_the_committed_set_of_diagrams(generated):
    committed = {p.name for p in (HTML / "puml").glob("*.puml")}
    assert {p.name for p in (generated / "puml").glob("*.puml")} == committed - LEFTOVERS, REGENERATE


def test_diagrams_are_as_committed(generated):
    differ = []
    for diagram in sorted((generated / "puml").glob("*.puml")):
        reference = EXPECTED if diagram.name in NOT_AS_COMMITTED else HTML / "puml"
        if text(diagram) != text(reference / diagram.name):
            differ.append(diagram.name)
    assert differ == [], REGENERATE


@pytest.mark.parametrize("name", MARKDOWN)
def test_markdown_is_as_committed(generated, name):
    assert text(generated / name) == text(HTML / name), REGENERATE
