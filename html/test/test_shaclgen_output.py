"""What html/shaclgen.py generates is what is committed.

The generator runs as it does in the build, but on a temporary copy of its inputs:
in the checkout it would overwrite the committed files.

Run from the repository root: python -m pytest html/test
"""
import re
from pathlib import Path

import pytest

HTML = Path(__file__).resolve().parents[1]

MARKDOWN = ["ch03.md", "methods.md", "modules.md", "api.md"]

REGENERATE = (
    "The committed files differ from what shaclgen.py makes of rdf/. If the change is "
    "intended, run 'python shaclgen.py' in html/, delete diagrams in html/puml/ that it no "
    "longer writes, and commit the result."
)


def text(path):
    # Line endings depend on the checkout, not on the generator.
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def test_the_generator_writes_the_committed_set_of_diagrams(generated):
    committed = {p.name for p in (HTML / "puml").glob("*.puml")}
    assert {p.name for p in (generated / "puml").glob("*.puml")} == committed, REGENERATE


def test_diagrams_are_as_committed(generated):
    differing = [
        p.name
        for p in sorted((generated / "puml").glob("*.puml"))
        if text(p) != text(HTML / "puml" / p.name)
    ]
    assert differing == [], REGENERATE


@pytest.mark.parametrize("name", MARKDOWN)
def test_markdown_is_as_committed(generated, name):
    assert text(generated / name) == text(HTML / name), REGENERATE


def test_haspart_is_drawn_as_an_arrow_to_rule(generated):
    def lines(name):
        return text(generated / "puml" / name).splitlines()

    assert '    Rule --> "0..*" Rule : hasPart' in lines("class.Rule.puml")
    assert '    RuleSet --> "0..*" Rule : hasPart' in lines("class.RuleSet.puml")
    overview = lines("overview.puml")
    assert '    Rule --> "0..*" Rule : hasPart' in overview
    assert '    RuleSet --> "0..*" Rule : hasPart' in overview
    # The shapes restrict isBasedOn to its own class (Rule to Rule, RuleSet to RuleSet);
    # rdfs:range does not add arrows between the two.
    between = re.compile(r"\s*(Rule --> \S+ RuleSet|RuleSet --> \S+ Rule) : isBasedOn")
    assert not [line for line in overview if between.fullmatch(line)]
