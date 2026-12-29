"""The git method: a service model repository as register and publication (#113).

The repository is open-regels/service-repository as recorded (test/fixtures/git): two
catalog versions of Provincie Flevoland and two versions of the description of its home
battery subsidy. Tests that need another repository make one in a temporary folder.
"""
import io
import subprocess
import sys
import zipfile
from datetime import date
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pyshacl import validate
from rdflib import Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, RDF

from ...src.serve import app, CPRMV, CPRMVMETHODS, CPRMVSERVE
from .test_shacl_output import SHAPES, VOCABULARY

client = TestClient(app)

URL = "https://github.com/open-regels/service-repository.git"
RULES = "https://cprmv.open-regels.nl/rules/"
CATALOG_1, CATALOG_2 = "SC_pv24_2026-03-01_1", "SC_pv24_2026-03-01_2"
DESCRIPTION_1, DESCRIPTION_2 = "PS_pv24_thuisbatterij_2026-03-01_1", "PS_pv24_thuisbatterij_2026-03-01_2"
DMN = "DMN1.3_SubsidieConstantenThuisbatterij_2026-12-16_27"
SERVICE = URIRef("https://identifier.overheid.nl/tooi/id/upl/provincie/flevoland/thuisbatterij/")
FLEVOLAND = "https://identifier.overheid.nl/tooi/id/provincie/pv24"
CPRMVP = "https://standaarden.open-regels.nl/standards/cprmv/proposed#"


def get(path, **params):
    return client.get("/" + path.split("/", 1)[0] + "/" + quote(path.split("/", 1)[1], safe=","), params=params)


def turtle(path, **params):
    response = get(path, format="turtle", **params)
    assert response.status_code == 200, response.text[:500]
    return Graph().parse(data=response.text, format="turtle")


def root_of(graph, ident):
    return graph.value(predicate=CPRMV.id, object=Literal(ident, lang="nl"))


def parts(graph, node):
    return list(Collection(graph, graph.value(node, CPRMV.hasPart)))


def method():
    return app.cprmvmethods["git_service_repository"]


# --- catalog versions

def test_a_catalog_version_whole():
    g = turtle(f"rules/{CATALOG_2}")
    root = root_of(g, CATALOG_2)
    assert (root, RDF.type, CPRMV.ServiceCatalog) in g
    assert parts(g, root) == [SERVICE]
    # read through this method; the editor that wrote it is a tool, not a method
    assert set(g.objects(root, CPRMV.hasMethod)) == {CPRMVMETHODS["git-service-repository"]}
    assert (SERVICE, DCTERMS.title, Literal("Subsidie thuisbatterij", lang="nl")) in g
    assert (SERVICE, CPRMV.id, Literal("thuisbatterij", lang="nl")) in g
    assert (root, URIRef(CPRMVP + "hasServiceDescription"), URIRef(RULES + DESCRIPTION_2)) in g


def test_the_processes_and_channels_of_a_service_are_in_the_answer():
    g = turtle(f"rules/{CATALOG_2}")
    processes = set(g.objects(SERVICE, DCTERMS.hasPart))
    assert len(processes) == 3
    assert all((p, DCTERMS.title, None) in g for p in processes)


def test_the_catalog_version_in_effect_on_a_date():
    g = turtle("rules/SC_pv24_2026-12-28_latest")
    assert root_of(g, CATALOG_2) is not None


def test_one_service_of_a_catalog_version():
    g = turtle(f"rules/{CATALOG_2},thuisbatterij")
    assert parts(g, root_of(g, CATALOG_2)) == [SERVICE]


@pytest.mark.parametrize("path", [
    f"rules/{CATALOG_2}",
    f"rules/{CATALOG_2},thuisbatterij",
    f"rules/{DESCRIPTION_1}",
    f"rules/{DESCRIPTION_2},{DMN}",
])
def test_an_answer_conforms_to_the_shapes_on_its_own(path):
    conforms, _, text = validate(turtle(path), shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]


def test_a_catalog_version_in_cprmv_json():
    body = get(f"rules/{CATALOG_2}").json()
    assert body[str(CPRMV.id)] == CATALOG_2


# --- description versions

def test_a_description_version_is_its_service_in_the_catalog_version_it_was_published_in():
    g = turtle(f"rules/{DESCRIPTION_1}")
    root = root_of(g, CATALOG_1)
    assert parts(g, root) == [SERVICE]
    description = URIRef(RULES + DESCRIPTION_1)
    assert (description, RDF.type, URIRef(CPRMVP + "ServiceDescription")) in g


def test_a_description_version_names_the_newer_versions():
    g = turtle(f"rules/{DESCRIPTION_1}")
    assert (URIRef(RULES + DESCRIPTION_1), DCTERMS.isReplacedBy, URIRef(RULES + DESCRIPTION_2)) in g
    latest = turtle(f"rules/{DESCRIPTION_2}")
    assert (None, DCTERMS.isReplacedBy, None) not in latest


def test_the_lineage_of_a_description_is_its_latest_version():
    g = turtle("rules/PS_pv24_thuisbatterij")
    assert (URIRef(RULES + DESCRIPTION_2), RDF.type, None) in g


# --- rule sets in packages

def test_a_rule_set_of_a_package_under_its_own_id():
    g = turtle(f"rules/{DESCRIPTION_2},{DMN}", page=1, page_size=2)
    root = root_of(g, DMN)
    assert (root, CPRMV.hasMethod, CPRMVMETHODS.dmn13) in g
    rules = parts(g, root)
    assert len(rules) == 2 and all((r, CPRMV.definition, None) in g for r in rules)
    assert (SERVICE, RDF.type, URIRef("http://purl.org/vocab/cpsv#PublicService")) in g


def test_the_default_format_keeps_the_service_and_names_the_method_by_its_iri():
    # #117: the JSON view nested the service and the package file's description of the
    # method, each without its IRI.
    response = client.get(f"/rules/{DESCRIPTION_2},{DMN}", params={"page": 1, "page_size": 1})
    body = response.json()
    assert body[str(CPRMV.isOutputOf)]["@id"] == str(SERVICE)
    assert body[str(CPRMV.hasMethod)] == str(CPRMVMETHODS.dmn13)


def test_a_rule_of_a_rule_set_of_a_package():
    g = turtle(f"rules/{DESCRIPTION_2},{DMN},BehaalbareHoogteSubsidie")
    (rule,) = parts(g, root_of(g, DMN))
    assert g.value(rule, CPRMV.id) == Literal("BehaalbareHoogteSubsidie", lang="nl")


def test_the_package_of_a_description_version():
    response = get(f"raw/{DESCRIPTION_2}")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == f'attachment; filename="{DESCRIPTION_2}.zip"'
    names = zipfile.ZipFile(io.BytesIO(response.content)).namelist()
    assert "service-model/service-description.ttl" in names
    assert f"service-model/rulesets/{DMN}.dmn" in names
    assert get(f"raw/{DESCRIPTION_2}").content == response.content  # the same bytes every time


def test_the_original_of_a_rule_set_of_a_package():
    response = get(f"raw/{DESCRIPTION_2},{DMN}")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == f'attachment; filename="{DMN}.dmn"'
    assert b"definitions" in response.content[:2000]


def test_the_raw_catalog_version():
    response = get(f"raw/{CATALOG_2}")
    assert response.status_code == 200 and CATALOG_2.encode() in response.content


@pytest.mark.parametrize("path, status, says", [
    ("rules/SC_pv24_2026-03-01_9", 404, "holds no catalog version SC_pv24_2026-03-01_9"),
    ("rules/SC_pv24_2026-03-01_x", 400, "is not supported"),
    ("rules/SC_pv24_2025-01-01_latest", 404, "in effect on 2025-01-01"),
    (f"rules/{DESCRIPTION_2},nothing-like-it", 404, "holds no rule set nothing-like-it"),
    (f"raw/{DESCRIPTION_2},EXPL_thuisbatterij-nl_PLACEHOLDER_2026-03-01_1", 404, "holds no original"),
])
def test_what_the_repository_does_not_hold(path, status, says):
    response = get(path)
    assert response.status_code == status
    assert says in response.text


def test_other_ids_are_not_the_methods():
    assert method().interpret_publication_id("CVDR750157_1") is None


# --- the service register

def services(**params):
    return client.get("/services", params={"register": "git-service-repository", **params})


def test_the_services_of_the_repository():
    (entry,) = services().json()["items"]
    assert entry == {
        "id": str(SERVICE),
        "name": "Subsidie thuisbatterij",
        "type": None,
        "register": "git-service-repository",
        "rules": f"/rules/{CATALOG_2},thuisbatterij",
        "organisation": FLEVOLAND,
        "rulesets": ["DMN1.3_PLACEHOLDER_2026-03-01_1", DMN,
                     "EXPL_thuisbatterij-en_PLACEHOLDER_2026-03-01_1", "EXPL_thuisbatterij-nl_PLACEHOLDER_2026-03-01_1"],
    }


@pytest.mark.parametrize("params, total", [
    ({"organisation": FLEVOLAND}, 1),
    ({"organisation": "https://identifier.overheid.nl/tooi/id/gemeente/gm0344"}, 0),
    ({"q": "THUISBATTERIJ"}, 1),
    ({"q": "dakkapel"}, 0),
    ({"id": str(SERVICE)}, 1),
    ({"valid_on": "2026-01-01"}, 0),
])
def test_the_services_by_the_generic_filters(params, total):
    assert services(**params).json()["total"] == total


def test_one_service_in_rdf_conforms_to_the_shapes():
    response = services(id=str(SERVICE), format="turtle")
    assert response.status_code == 200
    conforms, _, text = validate(Graph().parse(data=response.text, format="turtle"),
                                 shacl_graph=SHAPES, ont_graph=VOCABULARY, inference="both")
    assert conforms, text[:3000]


def test_the_reverse_lookups():
    from OrganisationRegister import AcknowledgedOrganisation
    from ServiceRegister import AcknowledgedService
    m = method()
    (service,) = m.get_services_by_organisation(AcknowledgedOrganisation(FLEVOLAND))
    assert service.ref == str(SERVICE) and service.get_organisation().ref == FLEVOLAND
    assert DMN in m.get_rulesets_by_service(service)
    assert m.get_rulesets_by_service(AcknowledgedService("https://example.org/none")) == []
    assert m.get_service_by_ruleset(DMN).ref == str(SERVICE)
    assert m.get_service_by_ruleset({CPRMVSERVE["id_parts"]: {"cprmvid": DMN}}).ref == str(SERVICE)
    assert m.get_service_by_ruleset("CVDR750157_1").ref == ""
    assert m.get_organisation_by_service(service).ref == FLEVOLAND
    assert m.get_organisation_by_service(AcknowledgedService(str(SERVICE))).ref == FLEVOLAND
    assert m.get_organisation_by_service(AcknowledgedService("https://example.org/none")).ref == ""


# --- reading the repository

def commit(work, files, message="publish"):
    for path, content in files.items():
        target = work / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    subprocess.run(["git", "-C", str(work), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(work), "-c", "user.name=test", "-c", "user.email=test@example.org",
                    "commit", "-q", "-m", message], check=True)


CATALOG_TTL = """@prefix cprmv: <https://standaarden.open-regels.nl/standards/cprmv/0.4.4#> .
@prefix cprmvp: <https://standaarden.open-regels.nl/standards/cprmv/proposed#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
<https://cprmv.open-regels.nl/rules/{id}> a cprmv:ServiceCatalog ; cprmv:id "{id}" ;
    cprmv:isOutputOf <https://example.org/catalogue> ; cprmv:validFrom "2026-01-01"^^xsd:date ;
    cprmv:hasPart ( <https://example.org/service/> ) .
"""


@pytest.fixture
def own_repository(tmp_path, monkeypatch, git_repositories):
    """A repository of the test's own, in place of the recorded one."""
    work = tmp_path / "repository"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    commit(work, {"x/catalogs/SC_x1_2026-01-01_1/catalog.ttl": CATALOG_TTL.replace("{id}", "SC_x1_2026-01-01_1")})
    listed = tmp_path / "mirrors.json"
    listed.write_text('{"%s": "%s"}' % (URL, work.as_posix()), encoding="utf-8")
    monkeypatch.setenv(git_repositories.MIRRORS_VARIABLE, str(listed))
    git_repositories.clear_cache()
    return work


def test_a_newer_commit_is_read_after_the_interval(own_repository, git_repositories):
    assert get("rules/SC_x1_2026-01-01_1").status_code == 200
    commit(own_repository, {"x/catalogs/SC_x1_2026-02-01_1/catalog.ttl":
                            CATALOG_TTL.replace("{id}", "SC_x1_2026-02-01_1")})
    assert get("rules/SC_x1_2026-02-01_1").status_code == 404  # still the commit read
    method().repository().interval = 0
    assert get("rules/SC_x1_2026-02-01_1").status_code == 200


def test_within_the_interval_the_repository_is_not_asked(own_repository, git_repositories, monkeypatch):
    get("rules/SC_x1_2026-01-01_1")
    asked = []
    real = git_repositories.run_git
    monkeypatch.setattr(git_repositories, "run_git", lambda args, p="https", **o: asked.append(args) or real(args, p, **o))
    get("rules/SC_x1_2026-01-01_1")
    assert not any(a[0] == "ls-remote" for a in asked)


def test_a_repository_that_cannot_be_reached_keeps_the_commit_read(own_repository, git_repositories, monkeypatch, capsys):
    assert get("rules/SC_x1_2026-01-01_1").status_code == 200
    repository = method().repository()
    repository.interval = 0
    repository.remote = str(own_repository / "gone")
    assert get("rules/SC_x1_2026-01-01_1").status_code == 200
    assert "serving commit" in capsys.readouterr().out


def test_a_repository_never_read_is_a_bad_gateway(own_repository, git_repositories):
    method().repository().remote = str(own_repository / "gone")
    response = get("rules/SC_x1_2026-01-01_1")
    assert response.status_code == 502 and "ls-remote failed" in response.text


def test_a_branch_the_repository_does_not_have_is_a_bad_gateway(own_repository, git_repositories):
    method().repository().branch = "no-such-branch"
    response = get("rules/SC_x1_2026-01-01_1")
    assert response.status_code == 502 and "has no branch no-such-branch" in response.text


@pytest.mark.parametrize("error", [OSError("no git"), subprocess.TimeoutExpired("git", 60)])
def test_git_that_cannot_run_is_a_bad_gateway(own_repository, git_repositories, monkeypatch, error):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(git_repositories.subprocess, "run", fail)
    response = get("rules/SC_x1_2026-01-01_1")
    assert response.status_code == 502 and "could not run" in response.text


def test_turtle_that_cannot_be_read_is_a_bad_gateway(own_repository):
    commit(own_repository, {"x/catalogs/SC_x1_2026-03-01_1/catalog.ttl": "this is no turtle ."})
    method().repository().interval = 0
    response = get("rules/SC_x1_2026-03-01_1")
    assert response.status_code == 502 and "no Turtle that can be read" in response.text


def test_a_catalog_that_does_not_name_itself_is_a_bad_gateway(own_repository):
    commit(own_repository, {"x/catalogs/SC_x1_2026-03-01_1/catalog.ttl":
                            CATALOG_TTL.replace('cprmv:id "{id}" ;', "").replace("{id}", "SC_x1_2026-03-01_1")})
    method().repository().interval = 0
    response = get("rules/SC_x1_2026-03-01_1")
    assert response.status_code == 502 and "does not name itself" in response.text


def test_a_service_without_a_description_version_is_named_by_its_iri(own_repository):
    g = turtle("rules/SC_x1_2026-01-01_1")
    assert (URIRef("https://example.org/service/"), CPRMV.id, Literal("service", lang="nl")) in g


def test_a_description_version_in_no_catalog_version_is_not_found(own_repository):
    commit(own_repository, {"x/services/s/PS_x1_s_2026-01-01_1/service-description.ttl": "<a:b> <a:c> <a:d> ."})
    method().repository().interval = 0
    response = get("rules/PS_x1_s_2026-01-01_1")
    assert response.status_code == 404 and "No catalog version" in response.text


def test_without_mirrors_the_repository_is_its_url(monkeypatch, git_repositories):
    monkeypatch.delenv(git_repositories.MIRRORS_VARIABLE)
    assert git_repositories.mirrors() == {}
    assert git_repositories.Repository(URL, "main", 300).remote == URL


def test_a_remote_without_a_recording_is_refused(monkeypatch, git_repositories):
    monkeypatch.delenv(git_repositories.MIRRORS_VARIABLE)
    git_repositories.clear_cache()
    with pytest.raises(AssertionError, match="without a recording"):
        method().snapshot()


def test_a_version_part_that_is_no_number_has_no_version_key(git_repositories):
    assert git_repositories.version_key("SC_x_2026-01-01_latest") is None
    assert git_repositories.version_key("SC_x") is None
    assert git_repositories.id_of("https://example.org/x") is None


def test_the_lineage_of_a_catalog_alone_is_the_version_in_effect_today():
    # SC_pv24 is 7 characters: a rule id path may be as short as 6.
    g = turtle("rules/SC_pv24")
    assert root_of(g, CATALOG_2) is not None
    assert get("raw/SC_pv24").status_code == 200
