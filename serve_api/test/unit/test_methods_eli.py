"""elifmx4: an ELI reference resolved through the EU CELLAR SPARQL endpoint."""
import json
from pathlib import Path

from ...src.serve import app

INDEX = json.loads((Path(__file__).resolve().parents[1] / "fixtures/index.json").read_text(encoding="utf-8"))
(SPARQL,) = [entry["url"] for entry in INDEX if "/webapi/rdf/sparql" in entry["url"] and "resource_legal_eli" in entry["url"]]
ELI = "http://data.europa.eu/eli/reg/2018/1805/oj"


def test_the_first_item_cellar_finds_is_the_redirect():
    url = app.cprmvmethods["elifmx4"].transform_reference(ELI)
    assert url == "http://publications.europa.eu/resource/cellar/83e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02/DOC_1"


def test_no_item_found_is_no_redirect(answers):
    answers({SPARQL: b'{"head": {"vars": ["item"]}, "results": {"bindings": []}}'})
    assert app.cprmvmethods["elifmx4"].transform_reference(ELI) is None
