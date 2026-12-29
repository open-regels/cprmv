from contextlib import asynccontextmanager
from contextvars import ContextVar
from fastmcp import FastMCP
from fastapi import FastAPI, Depends, HTTPException, Query, Request as FastAPIRequest
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from rdflib import Graph, BNode, URIRef
from rdflib.term import Literal
from rdflib.namespace import DCTERMS, RDF
from typing import Union
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from fastapi.responses import PlainTextResponse
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from parse import parse, search, with_pattern, Result, Match
from urllib.parse import urlsplit
import re
import ssl
import os
import json
from pathlib import Path
import sys
import importlib
import inspect
from starlette.datastructures import Headers

import locale
from .utils.constants import (
    VERSION,
    method_namespaces,
    CPRMV,
    CPRMVMETHODS,
    CPRMVSERVE,
    CPSV,
    FRBR,
    FORMAT,
    LANGUAGE,
    UNFORMAT,
    PATH_DELIMITER,
    PAGE,
    PAGE_SIZE,
    RULE_ID_PATH,
)
from .utils.method_kinds import (
    describe_method_kinds, named_method_kinds, unmatched_method_kinds,
)
from .utils.instance import mark_supported, read_overlay, supported_methods
from .utils.errors import ApiError, BadRequest, NotFound, SourceFailed, http_status_of
from .utils.method_kinds import has_method_kind
from .utils.registers import (
    catalogue_json, catalogue_rdf, read_catalogue, CV, ORGANISATION_FILTERS, SERVICE_FILTERS,
)
from .utils.paging import (
    describe_page_in_json, describe_page_in_rdf, last_page, link_header, page_links,
    page_the_parts, requested_page, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE,
)

type Definition = dict[str, Union[str, dict]]

# --- TLS trust fix -----------------------------------------------------------
# repository.officiele-overheidspublicaties.nl serves an incomplete certificate
# chain: it omits the "certSIGN Web CA" intermediate that signed its leaf
# certificate (it presents the unrelated "certSIGN Web CA G2" intermediate
# instead). OpenSSL/Python therefore cannot build a trust path and every upstream
# fetch fails with "unable to get local issuer certificate". Browsers hide this by
# downloading the missing intermediate via the leaf's AIA extension; urllib does
# not. We bundle the intermediate (certs/certsign-webca.crt) and add it to the
# default trust store here, so the fix is OS-independent and works for both local
# runs and the Docker image without any system-level certificate installation.
# See certs/README.md and SSL_FIX.md for provenance and details.
_BUNDLED_INTERMEDIATE = Path(__file__).resolve().parent.parent / "certs" / "certsign-webca.crt"

def _build_ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if _BUNDLED_INTERMEDIATE.is_file():
        ctx.load_verify_locations(cafile=str(_BUNDLED_INTERMEDIATE))
    return ctx

SSL_CONTEXT = _build_ssl_context()

try:
    locale.setlocale(
        locale.LC_ALL, "nl_NL.UTF-8"
    )  # todo, find out whether locale has effect on the parse module at all, and if so, make NL not the hard coded locale but dependent on language arguments
    print("Dutch locale (nl_NL.UTF-8) set successfully")
except locale.Error:
    try:
        locale.setlocale(locale.LC_ALL, "nl_NL")
        print("Dutch locale (nl_NL) set successfully")
    except locale.Error:
        print("Warning: Dutch locale not available, using system default")

mcp_app = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    if mcp_app is not None:
        async with mcp_app.lifespan(app):
            yield
    else:
        yield

app = FastAPI(
    title="CPRMV Rules Serve API",
    description="This API allows fetching CPRMV RuleSets from acknowledged publication methods part of the CPRMV Instruments catalog configured for this CPRMV API instance. See the CPRMV project website for more information (The link below links to the ReSpec documentation for CPRMV)",
    version=VERSION,
    lifespan=lifespan,
    contact={
        "name": "CPRMV project",
        "url": "https://cprmv.open-regels.nl/respec/",
        "email": "Bas.Kaptijn@ictu.nl",
    },
    license_info={
        "name": "EUPL",
        "url": "https://git.open-regels.nl/standards/cprmv/-/blob/main/LICENSE?ref_type=heads",
    },
)

# load knowledge about CPRMV and CPRMV Methods into memory
def set_CPRMVMETHODSKG(path, additive=True):
    print("loading cprmvmethods.ttl from path: "+path)
    if not additive:
        _cprmvMethods = Graph()
    else:
        _cprmvMethods = app.cprmvsettings["CPRMVMETHODS_KG"]
    _cprmvMethods.parse(path, format="turtle")
    app.cprmvsettings = {"CPRMVMETHODS_KG": _cprmvMethods}
    return app.cprmvsettings["CPRMVMETHODS_KG"]

# The knowledge is loaded by configure(), below, once the methods can be loaded too.

def load_frozen_methods(data_dir):
    """The method knowledge of every released version, one graph per version.

    A method IRI such as https://cprmv.open-regels.nl/0.4.3/methods/bwb is part of a
    published vocabulary, so it keeps resolving after a new version, to what its
    own version published. data/<version>/ holds that version's cprmvmethods.ttl
    and cprmv.ttl, frozen by scripts/bump-vocabulary.py when the version was
    replaced. The current version is answered from CPRMVMETHODS_KG.
    """
    frozen = {}
    for folder in sorted(Path(data_dir).iterdir()):
        if folder.is_dir() and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", folder.name) and folder.name != VERSION:
            graph = Graph()
            graph.parse(folder / "cprmvmethods.ttl", format="turtle")
            graph.parse(folder / "cprmv.ttl", format="turtle")
            frozen[folder.name] = graph
    return frozen

FROZEN_METHODS = load_frozen_methods("./data")

app.SSL_CONTEXT = SSL_CONTEXT

# Holds the headers for the currently executing request
app.current_request_headers = ContextVar(
    "current_request_headers", default=Headers()
)
# Define the custom header name (as a feature for the core_api module)
header_scheme = APIKeyHeader(name="x-api-key", auto_error=False)

# Browsers may read the API (CORS): clients that run in the browser, such as the CPSV editor
# and the PRA, call it directly (#80). Everything it serves is public and read-only, so any
# origin may read it, without credentials. Only reading is allowed across origins (GET and
# HEAD), with no request headers beyond the ones a browser always sends: the x-api-key the
# DSO methods pass on stays a server-side affair.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "HEAD"],
    allow_credentials=False,
    expose_headers=["Content-Disposition"],
    max_age=86400,
)

@app.middleware("http")
async def store_request_headers(request: FastAPIRequest, call_next):
    token = app.current_request_headers.set(request.headers)
    try:
        return await call_next(request)
    finally:
        app.current_request_headers.reset(token)

@app.get("/")
def cprmv_info():
    """
    returns basic app information (title and version)
    """
    return {app.title: app.version}

@app.get("/health")
def health() -> dict:
    """
    liveness and build metadata: version (the vocabulary version), the
    environment (tier) the container runs in (CPRMV_ENVIRONMENT), the release
    number the image was built at (BUILD_RELEASE, vYYYY.MM.N), the git SHA and
    CI run the image was built from, and the image digest; all read per
    request, each null when not set or empty
    """
    return {
        "status": "ok",
        "version": app.version,
        "environment": os.environ.get("CPRMV_ENVIRONMENT") or None,
        "release": os.environ.get("BUILD_RELEASE") or None,
        "build": {
            "sha": os.environ.get("BUILD_SHA") or None,
            "run": os.environ.get("BUILD_RUN") or None,
        },
        "image": {"digest": os.environ.get("CPRMV_IMAGE_DIGEST") or None},
    }

# respec documentation on CPRMV and CPRMV Methods endpoint
app.mount("/respec", StaticFiles(directory="respec", html=True, follow_symlink=True), name="respec")

# endpoint for retrieving all information on CPRMV Methods and CPRMV itself
# which can be combined with information retrieved through the /rules endpoint
# also, a method name can be given to get only the specification of that method: what
# the knowledge says about its IRI. The name is the last part of the IRI in the
# cprmvmethods or cprmv-serve namespace (bwb, core-api) or the method's cprmv:id
# (RegelSpraak, core.api) (#64).
# /<version>/methods/<name> answers for the current version and for every
# released version in FROZEN_METHODS, each from its own definitions. Any other
# version, or a name the version neither has nor describes, is 404.
METHOD_FORMATS = ["json-ld", "xml", "turtle", "ttl", "n3", "turtle2"]

@app.get("/methods")
@app.get("/{version}/methods/{method_name}")
def methods(version: str | None = None, method_name: str | None = None, format: str = "json-ld"):
    # An unsupported format is refused before anything else, also for a version
    # that is not served (#67, #64). It answered 200 null before.
    if format not in METHOD_FORMATS:
        raise HTTPException(status_code=400, detail=f"format {format} is not supported; use one of {', '.join(METHOD_FORMATS)}")
    # /methods has no version in its path and serves the current version (#75).
    version = VERSION if version is None else version
    if version == VERSION:
        kg = app.cprmvsettings["CPRMVMETHODS_KG"]
    elif version in FROZEN_METHODS:
        kg = FROZEN_METHODS[version]
    else:
        raise HTTPException(status_code=404, detail=f"version {version} is not served")
    if method_name is not None:
        iri = find_method(kg, version, method_name)
        if iri is None:
            raise HTTPException(status_code=404, detail=f"no method {method_name} in version {version}")
        # The method's own specification: what the graph says about its IRI (#64).
        # It answered with the first node typed by the IRI before, and with nearly the
        # whole graph for a name that nothing is typed by.
        g = iterative_cbd(kg, iri)
        if len(g) == 0:
            raise HTTPException(status_code=404, detail=f"method {method_name} is named in version {version}, but not described")
    else:
        g = kg
    return PlainTextResponse(g.serialize(format=format))

# :path, so that a rule id may hold a slash, as an IRI does: the id of an organisation in
# the ROO catalogue is its TOOI URI, and the server decodes %2F before routing (#80).
@app.get("/rules/{rule_id_path:path}")
def rules(
    request: FastAPIRequest,
    rule_id_path: str = RULE_ID_PATH,
    path_delimiter: str = PATH_DELIMITER,
    format: str = FORMAT,
    _language: Union[str, None] = LANGUAGE,
    unformat: str = UNFORMAT,
    page: Union[int, None] = PAGE,
    page_size: Union[int, None] = PAGE_SIZE,
    api_key: None | str = Depends(header_scheme)
):
    """
    Returns the Rule(Set) including all Rules that are part of it and that can be found as indicated in the given Rule Id Path,
    which is the default reference method for the CPRMV API. Use the /ref endpoint for other supported references.

    With this endpoint, amongst other features, you can retrieve a selection of rules from any type of publication that can be seen as a rule set
    from various official publication repositories as upported by this CPRMV API instance (depending on its configuration).
    A ruleset from such repositories is transformed into a knowledge graph in which the retrieved publication is split into related
    and identifiable rule's at least in the tree structure that is formed by these rule's matching how the publication gets serialised.

    The ReSpec documentation of the CPRMV can be found under the /respec endpoint which contains information about all known (publication) methods
    that define what can be retrieved and how through this endpoint, also depending on the configuration of this API instance, which can be retrieved
    through the /methods endpoint.

    When supported, this API can be used to adopt the CPRMV standard for repositories that do not yet. It requires that publications at least can be linked
    to the organisation (the competent authority) that created the rules in the publication in some way such that a defined method module for this API can
    add CPRMV metadata.

    It is possible to have this API not transform the publication and select parts from it but instead just pass through the whole original publication referenced.
    In this case use the /raw endpoint.

    The parts of the rule (set) the path ends at can be fetched a page at a time, with page and page_size. Every answer
    states how many parts there are; a page also links to the first, previous, next and last page, in the answer and
    in a Link header.
    """
    pass_on_api_key(api_key)
    try:
        # The path as the client sent it, still percent-encoded, so links to other pages name the same rule.
        path = request.scope.get("raw_path", request.url.path.encode()).decode("latin-1")
        result, links = get_rules(rule_id_path, path_delimiter, format, unformat,
                                  page=page, page_size=page_size,
                                  link_base=(path, list(request.query_params.multi_items())))
    except ApiError as e:
        return PlainTextResponse(str(e), status_code=e.http_status)
    headers = {"Link": link_header(links)} if links else None
    return PlainTextResponse(result, headers=headers)

# The x-api-key of the request, for the methods that pass it on to their source (DSO).
def pass_on_api_key(api_key):
    if api_key is not None:
        headers = dict(app.current_request_headers.get())
        headers['x-api-key'] = api_key
        app.current_request_headers.set(headers)


# The register methods of a kind that this instance supports, as (id, method), in the
# order the method data acknowledges them (#80).
def registers_of_kind(kind):
    kg = app.cprmvsettings["CPRMVMETHODS_KG"]
    by_config = {m.config: m for m in app.cprmvmethods.values()}
    found = []
    for config in get_acknowledged_methods(CPRMVMETHODS.rulemethods):
        method = by_config.get(config)
        if method is not None and has_method_kind(kg, config, kind) and hasattr(method, "find"):
            found.append((method.register_id(), method))
    return found


CATALOGUE_PARAMETERS = {"register", "page", "page_size", "format"}


@app.get("/organisations")
def organisations(
    request: FastAPIRequest,
    q: Union[str, None] = Query(default=None, description="Part of the organisation's name, in any case."),
    id: Union[str, None] = Query(default=None, description="One organisation, by the IRI its register gives it."),
    valid_on: Union[str, None] = Query(default=None, description="The date the catalogue is valid on, YYYY-MM-DD; default today."),
    register: list[str] = Query(default=[], description="Read only this register method (repeatable), by its id, such as roo-catalogus. Without it, every organisation register of this instance. With exactly one, the filters it declares (see /methods/{name}) may be used as further parameters."),
    page: int = Query(default=1, description="The page, from 1."),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, description=f"Organisations on a page, from 1 to {MAX_PAGE_SIZE}."),
    format: str = FORMAT,
):
    """
    The organisations in the organisation registers this instance supports, a page at a time (#80).

    Each register is read through its own method, of kind cprmv:OrganisationRegister: the API itself knows no register.
    Without register=, the answer aggregates every such register; one that cannot answer the request is left out and
    listed under skipped. An entry gives the organisation's IRI (id), name, type, the register it comes from, and a
    /rules path to that register's own record of it (rules).

    cprmv-json gives total, page, page_size, links to the first, previous, next and last page, and the items.
    The RDF formats give a hydra:Collection of one cprmv:OrganisationCatalog per register, with the same links.
    For one organisation (id=) the RDF formats describe it as CPOV (cv:PublicOrganisation), with what its register
    knows beyond the generic fields: for ROO, its homepage, contact point and jurisdiction.
    """
    return answer_catalogue(request, CPRMV.OrganisationRegister, ORGANISATION_FILTERS, register, page, page_size,
                            format, CPRMV.OrganisationCatalog, CV.PublicOrganisation)


@app.get("/services")
def services(
    request: FastAPIRequest,
    organisation: Union[str, None] = Query(default=None, description="The organisation whose services to list: its IRI, as an organisation register gives it (see /organisations), or another identifier the service register understands, such as an OIN for the DSO."),
    q: Union[str, None] = Query(default=None, description="Part of the service's name, in any case; a register without names says what it searches instead."),
    id: Union[str, None] = Query(default=None, description="One service, by the IRI its register gives it."),
    valid_on: Union[str, None] = Query(default=None, description="The date the catalogue is valid on, YYYY-MM-DD; default today."),
    register: list[str] = Query(default=[], description="Read only this register method (repeatable), by its id, such as dso-service-register. Without it, every service register of this instance. With exactly one, the filters it declares (see /methods/{name}) may be used as further parameters."),
    page: int = Query(default=1, description="The page, from 1."),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, description=f"Services on a page, from 1 to {MAX_PAGE_SIZE}."),
    format: str = FORMAT,
    api_key: None | str = Depends(header_scheme),
):
    """
    The services in the service registers this instance supports, a page at a time (#80).

    Each register is read through its own method, of kind cprmv:ServiceRegister: the API itself knows no register.
    Without register=, the answer aggregates every such register; one that cannot answer the request, or that needs
    an x-api-key the request lacks, is left out and listed under skipped. An entry gives the service's IRI (id), name,
    type, the register it comes from, a /rules path to the register's own record (rules), the organisation that is its
    competent authority, and the ids of its rule sets.

    The DSO service register needs organisation= and an x-api-key, which it passes on to the DSO: it is for callers
    that hold a key of their own, not for the browser.

    cprmv-json gives total, page, page_size, links to the first, previous, next and last page, and the items.
    The RDF formats give a hydra:Collection of one cprmv:ServiceCatalog per register, with the same links; each service
    names its competent authority with cv:hasCompetentAuthority.
    """
    pass_on_api_key(api_key)
    return answer_catalogue(request, CPRMV.ServiceRegister, SERVICE_FILTERS, register, page, page_size,
                            format, CPRMV.ServiceCatalog, CPSV.PublicService)


# One page of /organisations or /services: the registers of kind read through their
# methods, in cprmv-json or an RDF format (#80).
def answer_catalogue(request, kind, generic, register, page, page_size, format, catalog_class, member_class):
    try:
        asked = requested_page(page, page_size)
        query = {k: v for k, v in request.query_params.items() if k not in CATALOGUE_PARAMETERS}
        path = request.scope.get("raw_path", request.url.path.encode()).decode("latin-1")
        entries, total, skipped, registers, filters, links = read_catalogue(
            registers_of_kind(kind), register, query, asked,
            (path, list(request.query_params.multi_items())), generic)
        if format == "cprmv-json":
            result = json.dumps(catalogue_json(entries, total, skipped, asked, links), indent=4, ensure_ascii=False)
        elif format in RDF_FORMATS:
            result = catalogue_rdf(entries, total, asked, links, registers, filters["valid_on"],
                                   catalog_class, member_class, describe_methods_of,
                                   one="id" in filters).serialize(format=format)
        else:
            raise BadRequest(f"Unsupported format {format!r}: use cprmv-json or one of {', '.join(RDF_FORMATS)}.")
    except Exception as e:
        # The register modules raise their own copies of the error classes: the status
        # is read from the error, as for /rules (#67).
        return PlainTextResponse(json.dumps({"error": str(e)}), status_code=http_status_of(e))
    return PlainTextResponse(result, headers={"Link": link_header(links)})


@app.get("/raw/{rule_id_path}")
def rules(
    rule_id_path: str = RULE_ID_PATH,
    path_delimiter: str = PATH_DELIMITER,
    api_key: None | str = Depends(header_scheme)
):
    """
    Retrieves the raw publication that forms a Ruleset referenced in the given Rule Id Path,
    which is the default reference method for the CPRMV API. Use the /ref endpoint for other supported references.

    The ReSpec documentation of the CPRMV can be found under the /respec endpoint which contains information about all known (publication) methods
    that define what can be retrieved and how through this endpoint, also depending on the configuration of this API instance, which can be retrieved
    through the /methods endpoint.

    When supported, this API can also be used to adopt the CPRMV standard for repositories that do not yet. It requires that publications at least can be linked
    to the organisation (the competent authority) that created the rules in the publication in some way such that a defined method module for this API can
    add CPRMV metadata.

    It is possible to have this API transform the publication into a CPRMV compliant knowledge graph and amongst other features select parts from it instead of
    just pass through the whole original publication referenced.
    In this case use the /rules endpoint.

    """
    if api_key is not None:
        headers = dict(app.current_request_headers.get())
        headers['x-api-key'] = api_key
        app.current_request_headers.set(headers)
    try:
        pubfile, friendlyname = get_raw_publication(rule_id_path, path_delimiter)
    except ApiError as e:
        return PlainTextResponse(str(e), status_code=e.http_status)
    if os.path.isfile(pubfile):
        return FileResponse(
            path=pubfile,
            filename=friendlyname,
        )
    else:
        return PlainTextResponse(pubfile)

@app.get("/ref")
def ref(
    reference : str = ""
):
    """
    Supported reference methods

    - ELI to Formex4 to be found on EU CELLAR. (Work in progress)

      Currently the resonse will be from the EU CELLAR SPARQL endpoint giving a list fro multiple files that form a collection.
      See endpoint /cellar-by-eli what to do with this. This endpoint will make the language and format to default to 'NLD' and 'fmx4'
      Use for example: http://data.europa.eu/eli/reg/2018/1805/oj

    - ELI to BWB and CVDR. (Experimental, Work in progress)

      Note it just accepts a cprmv api path delimited with forward slashes after the base URI. Note that it also accepts CFMX4... references due to this

      Example: https://wetten.overheid.nl/BWBR0015703/Artikel%2020/onderdeel%20a.

    - Juriconnect:

        Supports both jci version 1.3 as 1.31. A sighting date (z, the zichtdatum) is not supported yet: a reference with one is answered with 400. Without it, the sighting date is today, which is the default in the Juriconnect standard too.

        Also, only references to single consolidations are supported. Note that what the juriconnect standard supports within the CPRMV API might not yet be supported in the BWB support implementation within the CPRMV API. For instance some types of items can not yet be referenced. Currently supported of the juriconnect standard therefor is: "artikel", "hoofdstuk", "paragraaf", "onderdeel", "lid".

        Example: jci1.31:c:BWBR0015703&artikel=20&o=a.'

    - CPRMV API:

      you can just use the /rules endpoint but you can also use the URL to such endpoint call here to make this call on this CPRMV API instance.

      Example: https://cprmv.open-regels.nl/rules/BWBR0015703/Artikel%2020/onderdeel%20a.

    """
    # The redirect carries no request headers: a client re-sends its own headers
    # (x-api-key included) to the new location, and echoing them back only exposes
    # the key in logs and tooling (issue #1).
    try:
        redirect_url = detect_cprmv_serve_reference_method_and_transform(reference)
    except Exception as e:
        # A reference method refuses what it does not support, such as a zichtdatum
        # (#87). It raises from utils.errors, which is not this module's ApiError, so
        # the status is read from the error itself.
        if getattr(e, "http_status", None) is None:
            raise
        return JSONResponse({"error": str(e)}, status_code=http_status_of(e))
    if redirect_url is not None and is_safe_redirect(redirect_url):
        # is_safe_redirect allows only a path on this API or a CELLAR URL, so the
        # reference cannot send the caller to another site.
        # nosemgrep: python.fastapi.web.tainted-redirect-fastapi.tainted-redirect-fastapi
        return RedirectResponse(url=redirect_url)
    # An unsupported reference, or one whose target is not allowed, is 404 (#67).
    return JSONResponse({"error": "not a valid or supported reference..."}, status_code=404)

# hosts /ref may redirect to besides this API itself: EU CELLAR, where the ELI
# reference method finds the publications
SAFE_REDIRECT_HOSTS = {"publications.europa.eu"}

def is_safe_redirect(url):
    """True for a path on this API ("/rules/..." but not "//host" or "/\\host"),
    or an http(s) URL on SAFE_REDIRECT_HOSTS without user info."""
    if "\\" in url or any(ord(c) < 0x21 or ord(c) == 0x7f for c in url):
        return False
    if url.startswith("/"):
        return not url.startswith("//")
    parts = urlsplit(url)
    return (
        parts.scheme in ("http", "https")
        and parts.username is None
        and parts.password is None
        and parts.hostname in SAFE_REDIRECT_HOSTS
    )

# abstract base class for all methods
class RuleMethod:
    # the constructor is given the reference to the method definition node within the CPRMV standard
    # knowledge graph the API loads and self.config can be used in inherited methods as how it gets passed to child class instances
    def __init__(self, app, method_config):
        self.app = app
        self.config = method_config

app.acknowledged_methods = {}

def get_acknowledged_methods(category):
    cprmvMethods = app.cprmvsettings["CPRMVMETHODS_KG"]
    result = []
    if category in app.acknowledged_methods:
        return app.acknowledged_methods[category]
    methods = cprmvMethods.value(category, CPRMVMETHODS.acknowledged)
    while methods != RDF.nil:
        method = cprmvMethods.value(methods, RDF.first)
        result.append(method)
        methods = cprmvMethods.value(methods, RDF.rest)
    app.acknowledged_methods[category] = result
    return result

def get_method_config(methodid):
    cprmvMethods = app.cprmvsettings["CPRMVMETHODS_KG"]
    for method in get_acknowledged_methods(CPRMVMETHODS.rulemethods):
        # note that python class names can not contain the characters '.' and '-' for which the underscore must be used instead
        id = str(cprmvMethods.value(method, CPRMV.id)).replace('.','_').replace('-','_')
        # print(f"{id} == {methodid}?")
        if id == methodid:
            # copy config for easy access in base classes (which they rely on)
            stack = [method]
            while len(stack) > 0 and len(stack) < 10:
                for parent in cprmvMethods.objects(stack[0], RDF.type):
                    stack.append(parent)
                    for p, o in cprmvMethods.predicate_objects(parent):
                        # dct:spatial is where the method itself is applicable, not
                        # inherited from the method nodes it is `a` (#76).
                        if p != RDF.type and p != DCTERMS.spatial and not p.startswith(CPRMV):
                            #print(f"adding {method} {p} {o}")
                            cprmvMethods.add((method, p, o))
                stack.pop(0)
            return method
    #print(f"Warning: no configuration found for method with id: {methodid}")
    return None

# scans the methods directory for method implementation modules related to ackknowledged cprmv:RuleMethod's
# supported: the method nodes the instance supports, or None for all (#76).
def load_methods(supported=None):
    loaded_methods = {}
    current_dir = Path(__file__).resolve().parent
    parent_dir = current_dir.parent
    target_dir = parent_dir / "methods"
    if str(current_dir) not in sys.path:
        sys.path.append(str(current_dir))
    if str(target_dir) not in sys.path:
        sys.path.append(str(target_dir))
    for file_path in target_dir.glob("*.py"):
        if file_path.name == "__init__.py":
            continue
        module_name = file_path.stem
        # Dynamically import the module
        print(f"Loading method: {module_name}")
        # module_name is the stem of a file in the image's own methods/ directory, read
        # at start-up; no request input reaches it.
        # nosemgrep: python.lang.security.audit.non-literal-import.non-literal-import
        module = importlib.import_module(module_name)
        for name, obj in inspect.getmembers(module, inspect.isclass):
            # print(f"checking {name} member")
            # Check if the class inherits from the RuleMethod class
            if name.startswith(module_name) or name.endswith(module_name): # and issubclass(obj, RuleMethod) and obj is not RuleMethod:
                print(f"loading RDF config for {name}")
                config = get_method_config(name)
                if config is not None and supported is not None and config not in supported:
                    print(f"Not loaded: {name}, which this instance does not support")
                elif config is not None:
                    loaded_methods[name] = obj(app, config)
                    print(f"Loaded method: {module_name}.{name}")
                    #else:
                    #print(f"Could not load method: {module_name} as no configuration as an acknowledged rule method could be found.")
    return loaded_methods

def configure(config_dir=None):
    """Load the catalog, apply the instance overlay in config_dir if any, load the methods.

    Load all methods that have specific python implementations for the functionality of
    the CPRMV API and that this instance supports (#76). Note that other methods may have
    configuration within the knowledge graph loaded (app.cprmvsettings) but no python
    implementation and these will not be contained in app.cprmvmethods.
    app.cprmvmethods is a dictionary with method id's as key and instances of their
    python classes that have RuleMethod as base class (indirectly) as value.
    """
    kg = set_CPRMVMETHODSKG("./data/cprmvmethods.ttl", False)
    set_CPRMVMETHODSKG("./data/cprmv.ttl", True)
    own = set()
    if config_dir:
        print(f"loading the instance overlay from: {config_dir}")
        own = read_overlay(kg, Path(config_dir))
    app.acknowledged_methods = {}
    app.cprmvmethods = load_methods(supported_methods(kg, own))
    mark_supported(kg, app.cprmvmethods)
    # A Python class that stands for a kind of method (PublicationMethod, ...) whose
    # method lacks that kind in the knowledge graph: reported, not fatal (#69).
    for message in unmatched_method_kinds(kg, app.cprmvmethods):
        print(f"Warning: {message}")

configure(os.environ.get("CPRMV_CONFIG_DIR"))

# NOTE this depends on supported reference methods which are modular so this python method needs to traverse those
def detect_cprmv_serve_reference_method_and_transform(reference):
    cprmvMethods = app.cprmvsettings["CPRMVMETHODS_KG"]
    result = None
    for method in get_acknowledged_methods(CPRMVMETHODS.referencemethods):
        reference_method_id = str(cprmvMethods.value(method , CPRMV["id"]))
        if reference_method_id not in app.cprmvmethods:
            continue  # not supported by this instance (#76)
        method_module = app.cprmvmethods[reference_method_id]
        result = method_module.transform_reference(reference)
        if result is not None:
            break
    if result is None:
        print('Could not detect reference: invalid, unknown or unsupported reference type')
    return result

# NOTE isn't this more related to all publication methods combined with analysis/formalisation (or serialisation)?
# finds the first acknowledged RuleMethod of given category (AnalysisMethod (default) / FormalisationMethod uri's) supported by CPRMV Serve
# for which the given cprmvid matches the id format defined in the cprmvmethods value lists
# returns all the information on the matching method as a Dictionary in which also the unformatted cprmvid (one or more key/values)
# is added under the CPRMV.id key
def detect_publication(cprmvid):
    cprmvMethods = app.cprmvsettings["CPRMVMETHODS_KG"]
    result = None
    for method in get_acknowledged_methods(CPRMVMETHODS.publicationmethods):

        publication_method_id = str(cprmvMethods.value(method , CPRMV["id"])).replace('-','_').replace('.','_')
        print(publication_method_id)
        if publication_method_id in app.cprmvmethods:
            method_module = app.cprmvmethods[publication_method_id]
        else:
            print(app.cprmvmethods.keys())
            continue

        print(method_module.interpret_publication_id)

        result = method_module.interpret_publication_id(cprmvid)

        print(f"RESULT: {result}")

        if result is not None:
            result['method_module'] = method_module
            break
    if result is None:
        print('Could not detect publication: invalid, unknown or unsupported publication method matching given publication id')
    return result


# only fetches the whole requested raw publication from the official repository
def fetch_rule_set(publication):
    pubfile = None
    cprmvMethods = app.cprmvsettings["CPRMVMETHODS_KG"]
    try:
        pubfile = publication['method_module'].get_raw_publication(publication)
    except Exception as e:
        raise e
    return pubfile

# load the requested publication from the official repository and transform it to CPRMV and load it
def load_rule_set(publication):
    cprmvMethods = app.cprmvsettings["CPRMVMETHODS_KG"]
    g = Graph()
    try:
        publication['method_module'].get_cprmv_rule_set_from_publication(g, publication)
    except Exception as e:
        if (
            "unbound prefix" in str(e).lower()
        ):  # TODO maybe this should not be ignonred always
            print(f"Warning: ignoring unbound prefix encountered: {e}")
        else:
            raise e
    return g


# defines function within a unformat setting which simply selects the substring matched with given regular expression
@with_pattern(r".+")
def param_value(pvalue):
    return pvalue

def get_raw_publication(
    rule_id_path="",
    path_delimiter: str = ","
):
    delimindex = rule_id_path.find(path_delimiter)
    if delimindex > 0:
        rulesetid = rule_id_path[:delimindex].strip()
    else:
        rulesetid = rule_id_path.strip()
    print(f"Info: retrieving info for cprmv:RuleSet : {rulesetid}")
    try:
        publication = detect_publication(rulesetid)
        if publication is not None:
            # The whole path asked, for a method whose ids address more than a rule set
            # (git-service-repository: a rule set in a package, #113).
            publication['rule_id_path'], publication['path_delimiter'] = rule_id_path, path_delimiter
            pubfile = fetch_rule_set(publication)
            if pubfile == "":
                # A method without a raw publication of its own answered 200 with an empty body (#67).
                raise NotFound("This method has no raw publication to retrieve.")
            if pubfile is not None:
                return pubfile, publication.get('raw_name', rulesetid)
            raise SourceFailed("An error occurred, either the publication does not exist or could not be retrieved...")
        raise NotFound("The reference to the Rule Set publication is not a valid reference...")
    except Exception as e:
        # The body stays as it was; the status says what went wrong (#67).
        raise ApiError(json.dumps({"error retrieving raw Rule Set publication": str(e)}), http_status_of(e)) from e

RDF_FORMATS = ('json-ld', 'turtle', 'n3', 'xml', 'ttl', 'turtle2')


# The rule (set) a /rules path addresses, in the chosen format, and the links to the
# other pages when a page was asked for (#80). link_base is the request's path and
# its query parameters, from which those links are made.
def get_rules(
    rule_id_path="",
    path_delimiter: str = ",",
    formatarg: str = "cprmv-json",
    unformat: str = "",
    page=None,
    page_size=None,
    link_base=("/rules", []),
):
    try:
        asked = requested_page(page, page_size)
    except ApiError as e:
        raise ApiError(json.dumps({"error": str(e)}), e.http_status) from e
    if formatarg not in ['cprmv-json', *RDF_FORMATS]:
        print('Info: using default format cprmv-json...')
        formatarg = "cprmv-json"
    try:
        delimindex = rule_id_path.find(path_delimiter)
        if delimindex > 0:
            rulesetid = rule_id_path[:delimindex].strip()
        else:
            rulesetid = rule_id_path.strip()
        print(f"Info: retrieving info for cprmv:RuleSet : {rulesetid}")
        publication = detect_publication(rulesetid)
        if publication is not None:
            publication['rule_id_path'], publication['path_delimiter'] = rule_id_path, path_delimiter  # as for /raw (#113)
            g = load_rule_set(publication)
            print(f"replacing {rulesetid} with {publication[CPRMVSERVE['id_parts']]['cprmvid']} in {rule_id_path}")
            rule_id_path = rule_id_path.replace(rulesetid, publication[CPRMVSERVE["id_parts"]]['cprmvid']) # the actual latest rulesetid might have been searched and found
            # The path to follow in the graph the method loaded: the same path, unless the
            # method's ids address something else than a rule set of their own (#113).
            rule_id_path = publication['method_module'].path_in_answer(publication, rule_id_path)
        else:
            raise NotFound(
                "No supported publication repository use identifiers with the format of the given Ruleset Id."
            )
    except Exception as e:
        # The body stays as it was; the status says what went wrong (#67).
        raise ApiError(json.dumps({"error": str(e)}), http_status_of(e)) from e
    print(f"processing starts at first rule in path {rule_id_path}")
    r, addressed = find_rule_by_id_path(g, rule_id_path, path_delimiter)
    if r is None:
        raise NotFound("No rules found for given path...")
    r2 = g.value(r, CPRMV.hasPart)
    r2 = g.value(r2, RDF.first)
    r2id = g.value(r2, CPRMV.id)
    print(f"rule found {r2id}")

    if unformat != "":
        definition = g.value(r2, CPRMV.definition)
        if definition is not None:
            string_definition = str(
                " ".join(definition.split())
            )  # transform no break spaces in regular ones
            definition: Result | Match | None = search(
                unformat, string_definition, extra_types={"param_value": param_value}
            )
            if definition is not None:
                named_definition: Definition = definition.named
                named_definition["rulesetid"] = rulesetid
                named_definition["rule_id_path"] = rule_id_path
                prefix, namespace, local_name = g.namespace_manager.compute_qname(r)
                for key in named_definition:
                    g.add((r2, URIRef(namespace+key), Literal(named_definition[key])))

    total = page_the_parts(g, addressed, asked)
    links = page_links(*link_base, asked, total) if asked is not None else {}
    if asked is not None and asked.number > last_page(total, asked.size):
        # A rule set holds at least one rule (hasPartShape), so an empty page past
        # the last is no rule set: 404, with what a client needs to find the end.
        raise ApiError(json.dumps({"error": f"There is no page {asked.number}: the last is {last_page(total, asked.size)}.",
                                   "total": total, "last": links["last"]}), 404)

    if formatarg == "cprmv-json":
        result = get_rule(
            g, r
        )  # this custom format has a more human readable pretty print layout
        describe_page_in_json(result, asked, total, links)
    else:
        # The Concise Bounded Description of the RuleSet does not include the
        # triples of the named cprmv:RuleMethod it points to (those live in the
        # separate CPRMVMETHODS_KG graph). Without them the published Turtle would
        # fail SHACL: RuleSetShape requires cprmv:hasMethod to resolve to a typed
        # cprmv:RuleMethod, and RuleMethodShape requires that method to carry a
        # cprmv:id and a cprmv:methodKind. So copy the method's type and id into the
        # output graph, assert the cprmv:RuleMethod type explicitly (a method that
        # gets its kind only from the method nodes it is `a` does not state it), and
        # name every kind it has, with the SKOS description of those kinds, so that
        # the output validates without cprmv.ttl (#69). cprmv:comment is not
        # copied: it is optional and RuleMethodShape constrains it to xsd:string,
        # which the language-tagged method comments would violate.
        out = iterative_cbd(g,r) #g.cbd(r)
        # What more of g the method counts as part of the answer, such as parts it names
        # by IRI, which the description above does not follow (#113).
        publication['method_module'].complete_answer(g, out, r)
        describe_methods_of(out)
        # A rule set based on an IRI that is not a RuleSet is based on the file it was
        # published as: its FRBR Item, as the shapes accept (#99). Stated here, in the
        # RDF formats, and not in the graph: cprmv-json would then show the type in
        # place of the IRI.
        for ruleset, source in set(out.subject_objects(CPRMV.isBasedOn)):
            if ((ruleset, RDF.type, CPRMV.RuleSet) in out and isinstance(source, URIRef)
                    and (source, RDF.type, CPRMV.RuleSet) not in g):
                out.add((source, RDF.type, FRBR.Item))
        describe_page_in_rdf(out, addressed, asked, total, links)
        result = out.serialize(format=formatarg)
    if (type(result) != str):
        result = json.dumps(result, indent=4, ensure_ascii=False)
    return result, links

# Adds to out the description of every method a rule set in it names with cprmv:hasMethod:
# its type and id, and every kind it has with the SKOS description of those kinds, so that
# the output validates on its own (#69; see get_rules).
def describe_methods_of(out):
    methods_kg = app.cprmvsettings["CPRMVMETHODS_KG"]
    for method in set(out.objects(None, CPRMV.hasMethod)):
        out.add((method, RDF.type, CPRMV.RuleMethod))
        for p, o in methods_kg.predicate_objects(method):
            if p in (RDF.type, CPRMV.id):
                out.add((method, p, o))
        kinds = named_method_kinds(methods_kg, method)
        for kind in kinds:
            out.add((method, CPRMV.methodKind, kind))
        describe_method_kinds(methods_kg, kinds, out)


# The IRI of a method in a version's knowledge, by the last part of its IRI
# (core-api, bwb, repository-overheid-nl-bwb) or by its cprmv:id (core.api,
# RegelSpraak, repository.overheid.nl-bwb). None when the version has neither (#64).
def find_method(kg, version, name):
    serve_ns, methods_ns = method_namespaces(version)
    iri = serve_ns[name] if name.startswith('core') else methods_ns[name]
    if (iri, None, None) in kg:
        return iri
    cprmv_id = URIRef(f"https://standaarden.open-regels.nl/standards/cprmv/{version}#id")
    by_id = sorted({s for s, o in kg.subject_objects(cprmv_id)
                    if str(o) == name and isinstance(s, URIRef)
                    and (str(s).startswith(str(serve_ns)) or str(s).startswith(str(methods_ns)))})
    if by_id:
        return by_id[0]
    # Only mentioned, never described: the caller answers that with 404.
    return iri if (None, None, iri) in kg else None


def iterative_cbd(graph, target_node):
    cbd_graph = Graph()
    to_visit = {target_node}
    visited = set()

    while to_visit:
        node = to_visit.pop()
        if node in visited:
            continue
        visited.add(node)

        # Retrieve all direct properties
        for s, p, o in graph.triples((node, None, None)):
            cbd_graph.add((s, p, o))
            # Only recursively explore if the object is a blank node
            if isinstance(o, BNode):
                to_visit.add(o)

    return cbd_graph

# depth first search in the given graph g for the first rule matching the given path (the path splitted as a list) from the given rootrule
# the found (sub)Rule will be nested as such within the root item which is always a RuleSet.
# Returns that root and the rule the path ends at (the root itself for a path of only a rule set id),
# or (None, None) when the path names no rule.
def find_rule_by_id_path(g, path, path_delimiter: str = ","):
    pathsplit = path.split(path_delimiter)
    firstid = pathsplit.pop(0).strip()
    firstroot = None
    for rootrule in g.subjects(CPRMV.id, Literal(firstid, lang="nl")):
        if firstroot is None:
            firstroot = rootrule
        rule = get_first_rule_by_Id_path_split_from_rule_as_root(g, rootrule, pathsplit)
        if rule is not None:
            if rule != firstroot:
                subrules = g.value(firstroot, CPRMV.hasPart)
                g.remove((firstroot, CPRMV.hasPart, subrules))
                subrules = BNode()
                g.add((subrules, RDF.first, rule))
                g.add((subrules, RDF.rest, RDF.nil))
                g.add((firstroot, CPRMV.hasPart, subrules))
                return firstroot, rule
            else:
                return rule, rule
    return None, None


# recursive depth first search in the given graph g for the first rule matching the path (the path splitted as a list) from the given rootrule
def get_first_rule_by_Id_path_split_from_rule_as_root(g, rootrule, pathsplit):
    if len(pathsplit) == 0:
        return rootrule
    rulelist = g.value(rootrule, CPRMV.hasPart)
    if rulelist is None:
        return None
    while rulelist != RDF.nil:
        rule = g.value(rulelist, RDF.first)
        ruleid = g.value(rule, CPRMV.id)
        if ruleid is not None:
            ruleid = ruleid.toPython()
            ruleid = "".join(
                c for c in ruleid if c.isalnum()
            )  # look only at alphanumeric characters
        id = pathsplit.pop(0)
        id = "".join(
            c for c in id if c.isalnum()
        )  # look only at alphanumeric characters
        subrule = None
        if ruleid == id:
            subrule = get_first_rule_by_Id_path_split_from_rule_as_root(
                g, rule, pathsplit
            )
            pathsplit.insert(0, id)
        else:
            pathsplit.insert(0, id)
            subrule = get_first_rule_by_Id_path_split_from_rule_as_root(
                g, rule, pathsplit
            )
        if subrule is not None:
            return subrule
        rulelist = g.value(rulelist, RDF.rest)
    return None


# retrieves all info of the given rule (and all its subrules from the given graph by default. Use includeSubRules=False when no subrules need to be returned instead).
# Note that rule structures over CPRMV.hasPart relations should be trees, so no cyclic graphs, otherwise this method will not stop.
def get_rule(g, rule, includeSubRules=True):
    r = {}
    for p, o in g.predicate_objects(rule):
        if includeSubRules and p == CPRMV.hasPart:
            r[p] = {}
            item = o
            while item != RDF.nil:
                firstitem = g.value(item, RDF.first)
                subid = g.value(firstitem, CPRMV.id)
                r[p][subid] = get_rule(g, firstitem)
                item = g.value(item, RDF.rest)
        elif p == CPRMV.hasMethod:
            # The method by its IRI, as an answer whose graph does not describe it gives it:
            # a description next to the rule set, such as a package's file, is the file's
            # view of the method and not the API's; /methods/{name} gives that (#117).
            add_value(r, p, o)
        else:
            add_value(r, p, cbd_cprmv_json(g, o))
    return r


def add_value(r, p, value):
    """A property's value in cprmv-json: one value as it is, several as a list, as compacted
    JSON-LD has them. Before, each value replaced the one before, so a method with two kinds
    named one of them (#117). Values that read the same, such as a text in two languages, are
    one value: cprmv-json drops the language tag."""
    if p not in r:
        r[p] = value
        return
    values = r[p] if isinstance(r[p], list) else [r[p]]
    if all(json_key(value) != json_key(v) for v in values):
        values.append(value)
        values.sort(key=json_key)  # in a fixed order: the graph's order is not
    r[p] = values if len(values) > 1 else values[0]


def json_key(value):
    return json.dumps(value, sort_keys=True, default=str)


def cbd_cprmv_json(graph, node, visited=None):
    # visited is per answer: as a default argument it was one set for every request, so
    # a node described in an earlier answer came back as its bare IRI in a later one.
    visited = set() if visited is None else visited
    r = {}
    for s, p, o in graph.triples((node, None, None)):
        if o not in visited:
            visited.add(o)
            add_value(r, p, cbd_cprmv_json(graph, o, visited))
        else:
            add_value(r, p, o)
    if not r:
        return node
    # A named node the answer describes keeps its IRI, such as the TOOI IRI of a rule
    # set's competent authority (#119) or the service a rule set is the output of (#117);
    # a blank node has none to keep.
    if isinstance(node, URIRef):
        r["@id"] = node
    return r

# This block must stay at the end of the module
mcp = FastMCP.from_fastapi(app=app, name="CPRMV")
mcp_app = mcp.http_app(path="/")
app.mount("/mcp", mcp_app)
