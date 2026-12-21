import re
import tomllib
from pathlib import Path as FilePath
from rdflib import Namespace
from typing import Union
from fastapi import Path, Query


def read_version(pyproject: FilePath) -> str:
    """The API's version: [project] version in pyproject.toml, MAJOR.MINOR.PATCH.

    It is the one place the version is written; the namespaces, the
    /<version>/methods/ route and the image's version label follow it. In the
    image, pyproject.toml is copied next to src/.
    """
    with open(pyproject, "rb") as f:
        version = tomllib.load(f)["project"]["version"]
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError(f"{pyproject}: version {version!r} is not MAJOR.MINOR.PATCH")
    return version


VERSION = read_version(FilePath(__file__).resolve().parents[2] / "pyproject.toml")


def method_namespaces(version: str) -> tuple[Namespace, Namespace]:
    """The serve-api and methods namespaces of a version."""
    return (
        Namespace(f"https://cprmv.open-regels.nl/{version}/serve-api/"),
        Namespace(f"https://cprmv.open-regels.nl/{version}/methods/"),
    )


RULE_ID_PATH_DESCRIPTION = """
The Rule ID Path consisting of the Rule Set ID followed by a comma-separated path of rule identifiers.

**Format:** `{RuleSetId}, {RuleId1}, {RuleId2}, ...`

**Examples:**
- `BWBR0015703_2025-07-01_0, Artikel 20, onderdeel a.`
- `CVDR677883, Artikel 5`
- `CFMX483e4752e-f2e5-11e8-9982-01aa75ed71a1.0017.02_DOC_2, Artikel 1`
- `DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1` (a DMN in Operaton by its decision key, the date its version was deployed and that version; `DMN1.3_RONL_BijstandsnormBedragen` gives the latest version)
- `DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1, LiteralExpression_2021` (A date and index must be provided but are not used)
- `IOU-NORMS_BWBR0015703_2026-01-01_1` (a date and index must be provided but are not used)
- `ROO_2026-01-01_1` (Whole list of organisations. Note that this is a very heavy request which takes time to load. Pagination support will be added lateron. A date and index must be provided but are not used.)
- `ROOURIhttps%3A%2F%2Fidentifier.overheid.nl%2Ftooi%2Fid%2Fgemeente%2Fgm1926_2026-01-01_1` (use the URL encoded TOOI URI after the ROOURI prefix. A date and index must be provided but are not used)
- `ROO.organisatiecode=gm1926_2026-01-01_1` (retrieve a organisation by a known key and value. For instance organisatiecode as key. A date and index must be provided but are not used.)
- `DSO_14_2026-01-01_1` (NOTE: the methods in the dso module require Authorization by setting a x-api-key header. See the dso module documentation.)

**Rule Path Navigation:**

 - Rule identifiers are matched **case-sensitively** but **all non alphanumeric characters (including whitespace) are ignored**
 - Uses **depth-first search** for the first matching rule
 - Intermediate rule IDs can be omitted for convenience
 - Path `"Artikel 20, onderdeel a)"` finds the same result as `"Artikel 20,lid1, onderdeel a."`
 - To target specific nested rules, include all intermediate identifiers

 **URL Encoding Note:** Remember to URL-encode special characters in the path when making requests.
 """

CPRMV = Namespace(f"https://standaarden.open-regels.nl/standards/cprmv/{VERSION}#")
CPSV = Namespace("http://purl.org/vocab/cpsv#")
FRBR = Namespace("http://purl.org/vocab/frbr/core#")
CPRMVSERVE, CPRMVMETHODS = method_namespaces(VERSION)
COREAPI = Namespace(f"https://cprmv.open-regels.nl/{VERSION}/methods/core-api#")

RULE_ID_PATH: str = Path(
    min_length=10,
    max_length=500,
    description=RULE_ID_PATH_DESCRIPTION,
    examples=["BWBR0015703_2025-07-01_0, Artikel 20, onderdeel a."],
)
PATH_DELIMITER: str = Query(
    default=",",
    description="Delimiter used to separate rule identifiers in the path",
)
FORMAT: str = Query(
    default="cprmv-json",
    description="Output format for the rule data (cprmv-json, json-ld, xml, turtle, ttl, n3, turtle2)",
)
LANGUAGE: Union[str, None] = Query(
    default=None,
    description="Language for the output (currently only 'nl' is supported)",
)
PAGE: Union[int, None] = Query(
    default=None,
    description="The page of the rule's parts to answer, from 1 (#80). Without page and page_size the answer holds every part. The total number of parts is stated in every answer: as total in cprmv-json, as hydra:totalItems in the RDF formats.",
)
PAGE_SIZE: Union[int, None] = Query(
    default=None,
    description="The number of parts on a page, from 1 to 500; 100 when only page is given (#80).",
)
UNFORMAT: str = Query(
    default="",
    description="If specified will imply format=cprmv-json. Pattern for extracting specific values from rule definitions using parse syntax (e.g., '{situatie:param_value}: € {norm:param_value}')",
    examples=["{situatie:param_value}: € {norm:param_value}"],
)

# returns a version of the given uri that ignores a (CPRMV) version indication within the namespace
def anyVersionOf(ns):
    splitted = ns.split('#')
    if len(splitted) > 1:
        return splitted[1]
    return ns
