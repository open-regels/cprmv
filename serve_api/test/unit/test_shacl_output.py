"""What /rules answers today, from the recorded sources, against the SHACL shapes (#72).

The output must validate on its own, without cprmv.ttl in the data: it names the kinds
of its method and carries their SKOS description (#69). html/test/test_shacl.py checks
the stored examples; this checks what the code produces now.
"""
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pyshacl import validate
from rdflib import Graph

from ...src.serve import app, VERSION

RDF_DIR = Path(__file__).resolve().parents[3] / "rdf" / VERSION
SHAPES = Graph().parse(RDF_DIR / "cprmv.shacl.ttl", format="turtle")
VOCABULARY = Graph().parse(RDF_DIR / "cprmv.ttl", format="turtle")
client = TestClient(app)

KNOWN = "known, #99: the API output does not conform yet; "


@pytest.mark.parametrize("ident", [
    "BWBR0015703_2025-07-01_0",
    "CVDR677883",
    "DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1",
    "DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1",
    pytest.param("CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2", marks=pytest.mark.xfail(
        strict=True, reason=KNOWN + "fmx4cellar2cprmv.xsl names the method methods/cellarfmx4, which is not defined")),
    pytest.param("IOU-NORMS_BWBR0015703_2026-01-01_1", marks=pytest.mark.xfail(
        strict=True, reason=KNOWN + "core_json writes cprmv:method for cprmv:hasMethod, isBasedOn is a URL and "
                                    "not a RuleSet, there is no validFrom, and isOutputOf is the literal 'unknown'")),
    pytest.param("ROO.organisatiecode=gm1926_2026-01-01_1", marks=pytest.mark.xfail(
        strict=True, reason=KNOWN + "core_json writes cprmv:method for cprmv:hasMethod, isBasedOn is a URL and "
                                    "not a RuleSet, and there is no validFrom")),
])
def test_a_rule_set_conforms_on_its_own(today, ident):
    response = client.get("/rules/" + quote(ident, safe=""), params={"format": "turtle"})
    assert response.status_code == 200, response.text[:300]
    conforms, _, text = validate(Graph().parse(data=response.text, format="turtle"),
                                 shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]
