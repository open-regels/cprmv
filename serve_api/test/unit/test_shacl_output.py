"""What /rules answers today, from the recorded sources, against the SHACL shapes (#72, #99).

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

from ...src.serve import app, CPRMV, VERSION

RDF_DIR = Path(__file__).resolve().parents[3] / "rdf" / VERSION
SHAPES = Graph().parse(RDF_DIR / "cprmv.shacl.ttl", format="turtle")
VOCABULARY = Graph().parse(RDF_DIR / "cprmv.ttl", format="turtle")
client = TestClient(app)


@pytest.mark.parametrize("ident", [
    "BWBR0015703_2025-07-01_0",
    "CVDR677883",
    "DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1",
    "DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1",
    "CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2",
    "IOU-NORMS_BWBR0015703_2026-01-01_1",
    "ROO.organisatiecode=gm1926_2026-01-01_1",
])
def test_a_rule_set_conforms_on_its_own(today, ident):
    response = client.get("/rules/" + quote(ident, safe=""), params={"format": "turtle"})
    assert response.status_code == 200, response.text[:300]
    conforms, _, text = validate(Graph().parse(data=response.text, format="turtle"),
                                 shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]


def test_cprmv_json_keeps_the_source_as_its_url():
    # #99: the frbr:Item type is stated in the RDF formats only; in cprmv-json the type
    # would take the place of the URL.
    response = client.get("/rules/" + quote("ROO.organisatiecode=gm1926_2026-01-01_1", safe=""))
    assert response.status_code == 200
    based_on = response.json()[str(CPRMV.isBasedOn)]
    assert based_on == "https://api-organisaties.overheid.nl/v1/overheidsorganisaties/identificatie-uitgebreid?organisatiecode=gm1926"
