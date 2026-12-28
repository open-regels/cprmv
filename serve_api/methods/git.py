"""The git method module: a service model repository as a register and a publication (#113).

A service model repository is the git repository the CPSV editor publishes to, one pull
request per publish (open-regels/ttl-editor, PLAN.md 6.4). Per organisation it holds:

    {organisation}/catalogs/{SC id}/catalog.ttl      a version of the service catalog
    {organisation}/services/{service}/{PS id}/       a version of one service's description:
        service-description.ttl, catalog.ttl,          the service model package
        organisation.ttl, manifest.ttl, logo,
        rulesets/{id}.ttl (+ {id}.dmn ...), external/{id}.ttl

Every version is a folder of its own, so the head of the branch holds every version and
the history is never read. The method serves:

    /rules/SC_...                    a catalog version, whole; SC_{organisation} the one in
                                     effect today, SC_..._{date}_latest the one on a date
    /rules/SC_...,{service}          one service of it (the service's short name)
    /rules/PS_...                    a description version: its service in the catalog
                                     version it was published in, with the newer versions
    /rules/PS_...,{rule set id}      a rule set of that package, under its own id
    /raw/PS_...                      the package as a zip; /raw/PS_...,{rule set id} the
                                     rule set's original (a .dmn); /raw/SC_... the catalog

and, as a service register, /services from the catalog version in effect on the date.

The repository is read with the git program, which the API's image has: a shallow fetch
of the branch's head into a cache, kept by commit, and a check for a newer commit at most
every check-interval seconds. That works for any git host and needs no token.
"""
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import threading
import zipfile
from datetime import date
from pathlib import Path, PurePosixPath
from time import monotonic

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, RDF

from OrganisationRegister import AcknowledgedOrganisation
from PublicationMethod import PublicationMethod
from ServiceRegister import AcknowledgedService, ServiceRegister
from utils.constants import CPRMV, CPRMVSERVE, CPSV, VERSION
from utils.errors import BadRequest, NotFound, SourceFailed

GIT = Namespace(f"https://cprmv.open-regels.nl/{VERSION}/methods/git#")
CPRMVP = Namespace("https://standaarden.open-regels.nl/standards/cprmv/proposed#")
CV = Namespace("http://data.europa.eu/m8g/")
# The IRI the editor gives a rule set, a catalog version and a description version.
RULES = "https://cprmv.open-regels.nl/rules/"

CATALOG_FILE = re.compile(r"^(?P<organisation>[^/]+)/catalogs/(?P<id>SC_[^/]+)/catalog\.ttl$")
PACKAGE_FILE = re.compile(r"^(?P<organisation>[^/]+)/services/(?P<service>[^/]+)/(?P<id>PS_[^/]+)/(?P<file>.+)$")
VERSIONED = re.compile(r"^(?P<lineage>.+)_(?P<date>\d{4}-\d{2}-\d{2})_(?P<index>[^_]+)$")

# A local copy of a repository in place of its URL, from a JSON file {url: path} that
# CPRMV_GIT_MIRRORS names (a path relative to that file). For an instance without outside
# access, and for the tests, whose copy is a git bundle in test/fixtures/git.
MIRRORS_VARIABLE = "CPRMV_GIT_MIRRORS"
# Where the repositories are fetched to; by default in the temporary directory.
CACHE_VARIABLE = "CPRMV_GIT_CACHE"
GIT_TIMEOUT = 60

_repositories = {}
_repositories_lock = threading.Lock()


def clear_cache():
    with _repositories_lock:
        _repositories.clear()


def mirrors():
    name = os.environ.get(MIRRORS_VARIABLE)
    if not name:
        return {}
    listed = Path(name)
    table = json.loads(listed.read_text(encoding="utf-8"))
    return {url: str((listed.parent / path).resolve()) for url, path in table.items()}


def run_git(args, allowed_protocols="https", git_dir=None):
    """The output of git with args. The arguments are a list, never a shell line."""
    env = dict(os.environ)
    if git_dir is not None:
        env["GIT_DIR"] = str(git_dir)
    env.update({
        "GIT_TERMINAL_PROMPT": "0",          # never ask for a user name or password
        "GIT_ALLOW_PROTOCOL": allowed_protocols,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "LC_ALL": "C",
    })
    try:
        # args are git's own subcommands and options, the repository URL from the method's
        # definition (or its mirror) and names from the repository's own tree; no request
        # input reaches them unchecked, and no shell runs them.
        # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit.dangerous-subprocess-use-audit
        done = subprocess.run(["git", *args], env=env, capture_output=True, timeout=GIT_TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SourceFailed(f"git {args[0]} could not run: {e}") from e
    if done.returncode != 0:
        reason = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise SourceFailed(f"git {args[0]} failed: {reason[-1] if reason else done.returncode}")
    return done.stdout


def version_key(version_id):
    """(lineage, date, index) of a version id, or None."""
    found = VERSIONED.match(version_id)
    if found is None or not found.group("index").isdigit():
        return None
    return found.group("lineage"), found.group("date"), int(found.group("index"))


def resolve_version(asked, known, kind):
    """The id of the version asked for among known: the id itself, or of a lineage (the
    version in effect today) or {lineage}_{date}_latest (in effect on the date)."""
    if asked in known:
        return asked
    found = VERSIONED.match(asked)
    if found is not None and found.group("index").isdigit():
        raise NotFound(f"The repository holds no {kind} {asked}.")
    if found is not None and found.group("index") != "latest":
        raise BadRequest(f"The version part \"{found.group('index')}\" of {asked} is not supported: use a number, or latest.")
    lineage = found.group("lineage") if found is not None else asked
    on = found.group("date") if found is not None else date.today().isoformat()
    candidates = sorted(k[1:] + (v,) for v in known for k in [version_key(v)]
                        if k is not None and k[0] == lineage and k[1] <= on)
    if not candidates:
        raise NotFound(f"The repository holds no {kind} of {lineage} in effect on {on}.")
    return candidates[-1][-1]


def id_of(iri):
    text = str(iri)
    return text[len(RULES):] if text.startswith(RULES) else None


def with_language_ids(graph):
    """cprmv:id with the language tag the API gives every id, by which a path finds them."""
    for s, o in list(graph.subject_objects(CPRMV.id)):
        if isinstance(o, Literal) and o.language is None and o.datatype is None:
            graph.remove((s, CPRMV.id, o))
            graph.add((s, CPRMV.id, Literal(str(o), lang="nl")))


def type_services(graph):
    """What a rule set is the output of is a cpsv:PublicService, as the shapes ask."""
    for service in set(graph.objects(None, CPRMV.isOutputOf)):
        if (service, RDF.type, None) not in graph:
            graph.add((service, RDF.type, CPSV.PublicService))


class Snapshot:
    """The repository at one commit: its versions, and its files on demand."""

    def __init__(self, repository, sha):
        self.repository = repository
        self.sha = sha
        listed = repository.git("ls-tree", "-r", "-z", "--name-only", sha)
        self.files = [p for p in listed.decode("utf-8").split("\0") if p]
        self.catalogs = {}       # SC id -> (organisation, path)
        self.descriptions = {}   # PS id -> (organisation, service, folder)
        for path in self.files:
            found = CATALOG_FILE.match(path)
            if found:
                self.catalogs[found.group("id")] = (found.group("organisation"), path)
            found = PACKAGE_FILE.match(path)
            if found:
                folder = f"{found.group('organisation')}/services/{found.group('service')}/{found.group('id')}"
                self.descriptions[found.group("id")] = (found.group("organisation"), found.group("service"), folder)
        self._read = {}
        self._catalog_graphs = {}

    def read(self, path):
        if path not in self._read:
            self._read[path] = self.repository.git("cat-file", "blob", f"{self.sha}:{path}")
        return self._read[path]

    def parse(self, path, graph):
        try:
            graph.parse(data=self.read(path).decode("utf-8"), format="turtle")
        except (ValueError, SyntaxError) as e:
            raise SourceFailed(f"{path} in the repository is no Turtle that can be read: {e}") from e

    def package_files(self, description_id):
        folder = self.descriptions[description_id][2] + "/"
        return [p for p in self.files if p.startswith(folder)]

    def lineages(self, versions):
        grouped = {}
        for v in versions:
            key = version_key(v)
            if key is not None:
                grouped.setdefault(key[0], []).append(v)
        return grouped


class Repository:
    """One git repository, read at the head of a branch, checked every interval seconds."""

    def __init__(self, url, branch, interval):
        self.url = url
        self.branch = branch
        self.interval = interval
        mirror = mirrors().get(url)
        self.remote = mirror or url
        self.protocols = "https:file" if mirror else "https"
        root = Path(os.environ.get(CACHE_VARIABLE) or Path(tempfile.gettempdir()) / "cprmv-git")
        self.directory = root / hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        self.lock = threading.Lock()
        self.current = None
        self.checked = None

    def git(self, *args):
        return run_git(list(args), self.protocols, git_dir=self.directory)

    def remote_head(self):
        listed = run_git(["ls-remote", self.remote, f"refs/heads/{self.branch}"], self.protocols)
        line = listed.decode("utf-8").strip().split("\n")[0]
        if not line:
            raise SourceFailed(f"The repository {self.url} has no branch {self.branch}.")
        return line.split()[0]

    def fetch(self):
        if not (self.directory / "HEAD").exists():
            self.directory.parent.mkdir(parents=True, exist_ok=True)
            run_git(["init", "--quiet", "--bare", str(self.directory)], self.protocols)
        depth = [] if self.remote != self.url else ["--depth=1"]  # a bundle cannot be fetched shallow
        ref = f"refs/remotes/origin/{self.branch}"
        self.git("fetch", "--quiet", *depth, self.remote, f"+refs/heads/{self.branch}:{ref}")
        return self.git("rev-parse", ref).decode("utf-8").strip()

    def snapshot(self):
        with self.lock:
            now = monotonic()
            if self.current is not None and now - self.checked < self.interval:
                return self.current
            try:
                head = self.remote_head()
                if self.current is None or self.current.sha != head:
                    self.current = Snapshot(self, self.fetch())
            except SourceFailed as e:
                if self.current is None:
                    raise
                print(f"Warning: {e}; serving commit {self.current.sha} until the next check")
            self.checked = now
            return self.current


class GitServiceRepository(PublicationMethod):
    """A service model repository as a publication method (#113). Not loaded itself: a
    method instance is a class of its own, named after its cprmv:id."""

    def repository(self):
        kg = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        url = str(kg.value(self.config, GIT["repository-url"]))
        branch = str(kg.value(self.config, GIT.branch) or "main")
        interval = int(kg.value(self.config, GIT["check-interval"]) or 300)
        with _repositories_lock:
            if url not in _repositories:
                _repositories[url] = Repository(url, branch, interval)
            return _repositories[url]

    def snapshot(self):
        return self.repository().snapshot()

    # --- ids

    def interpret_publication_id(self, publication_id):
        if publication_id.startswith("SC_"):
            kind, kind_name = "catalog", "catalog version"
        elif publication_id.startswith("PS_"):
            kind, kind_name = "description", "service description version"
        else:
            return None
        snap = self.snapshot()
        known = snap.catalogs if kind == "catalog" else snap.descriptions
        found = resolve_version(publication_id, known, kind_name)
        return {CPRMVSERVE["id_parts"]: {"cprmvid": found, "kind": kind}}

    @staticmethod
    def rest_of_path(publication):
        delimiter = publication.get("path_delimiter", ",")
        return [p.strip() for p in publication.get("rule_id_path", "").split(delimiter)[1:]]

    # --- graphs

    def catalog_graph(self, snap, catalog_id):
        """The catalog version with the description of each of its services, its services
        typed cprmv:Rule with their short name as id, so a path can name one."""
        if catalog_id in snap._catalog_graphs:
            return snap._catalog_graphs[catalog_id]
        g = Graph()
        snap.parse(snap.catalogs[catalog_id][1], g)
        with_language_ids(g)
        root = g.value(predicate=CPRMV.id, object=Literal(catalog_id, lang="nl"))
        if root is None:
            raise SourceFailed(f"The catalog version {catalog_id} does not name itself with cprmv:id.")
        named = {d: s for d, s in ((d, g.value(d, CPRMVP.describes)) for d in g.objects(root, CPRMVP.hasServiceDescription))}
        head = g.value(root, CPRMV.hasPart)
        services = list(Collection(g, head)) if head is not None else []
        for service in services:
            description = next((id_of(d) for d, s in named.items() if s == service), None)
            short = str(service).rstrip("/").rsplit("/", 1)[-1]
            if description in snap.descriptions:
                short = snap.descriptions[description][1]
                snap.parse(snap.descriptions[description][2] + "/service-description.ttl", g)
            g.add((service, RDF.type, CPRMV.Rule))
            g.add((service, CPRMV.id, Literal(short, lang="nl")))
        # The catalog is read through this method; the editor that wrote it is a tool,
        # not a method (cprmvtools:cpsv-editor).
        for method in list(g.objects(root, CPRMV.hasMethod)):
            g.remove((root, CPRMV.hasMethod, method))
        g.add((root, CPRMV.hasMethod, self.config))
        type_services(g)
        snap._catalog_graphs[catalog_id] = g
        return g

    def services_of(self, graph, catalog_id):
        """(service, short name) of each service of a catalog version, in its order."""
        root = graph.value(predicate=CPRMV.id, object=Literal(catalog_id, lang="nl"))
        head = graph.value(root, CPRMV.hasPart)
        return [(s, str(graph.value(s, CPRMV.id))) for s in (Collection(graph, head) if head is not None else [])]

    def catalog_of(self, snap, description_id):
        """The first catalog version that names the description version: it was published
        in it, and is valid from its date."""
        target = URIRef(RULES + description_id)
        for catalog_id in sorted(snap.catalogs, key=lambda c: version_key(c)[1:] if version_key(c) else ("", 0)):
            g = self.catalog_graph(snap, catalog_id)
            if (None, CPRMVP.hasServiceDescription, target) in g:
                return catalog_id, g
        raise NotFound(f"No catalog version of the repository holds the service description version {description_id}.")

    def get_cprmv_rule_set_from_publication(self, g, publication):
        parts = publication[CPRMVSERVE["id_parts"]]
        snap = self.snapshot()
        found = parts["cprmvid"]
        if parts["kind"] == "catalog":
            g += self.catalog_graph(snap, found)
            return
        rest = self.rest_of_path(publication)
        if rest:
            g += self.package_rule_set(snap, found, rest[0])
            return
        catalog_id, catalog = self.catalog_of(snap, found)
        g += catalog
        organisation, service, _ = snap.descriptions[found]
        parts["catalog"], parts["service"] = catalog_id, service
        # The newer versions of the description, each replacing the one before it.
        lineage = version_key(found)[0] if version_key(found) else found
        versions = sorted(snap.lineages(snap.descriptions).get(lineage, [found]), key=lambda v: version_key(v)[1:])
        newer = versions[versions.index(found):] if found in versions else [found]
        for older, newer_one in zip(newer, newer[1:]):
            g.add((URIRef(RULES + older), DCTERMS.isReplacedBy, URIRef(RULES + newer_one)))
            g.add((URIRef(RULES + newer_one), DCTERMS.identifier, Literal(newer_one)))

    def package_rule_set(self, snap, description_id, rule_set_id):
        path = f"{snap.descriptions[description_id][2]}/rulesets/{rule_set_id}.ttl"
        if path not in snap.files:
            raise NotFound(f"The service description version {description_id} holds no rule set {rule_set_id}.")
        g = Graph()
        snap.parse(path, g)
        with_language_ids(g)
        type_services(g)
        return g

    def path_in_answer(self, publication, rule_id_path):
        parts = publication[CPRMVSERVE["id_parts"]]
        if parts["kind"] == "catalog":
            return rule_id_path
        delimiter = publication.get("path_delimiter", ",")
        rest = self.rest_of_path(publication)
        if rest:
            return delimiter.join(rest)
        return f"{parts['catalog']}{delimiter}{parts['service']}"

    def complete_answer(self, graph, out, root):
        """The parts named by IRI, and what they name, as far as graph describes them: the
        services and their processes and channels, or a rule set's rules. A catalog's
        description versions only for the services the answer holds."""
        head = out.value(root, CPRMV.hasPart)
        kept = set(Collection(out, head)) if head is not None else set()
        # The methods are described from the API's own knowledge (describe_methods_of), not
        # from what a file in the repository says of them.
        methods = set(graph.objects(None, CPRMV.hasMethod))
        seen, todo = {root}, list(out.objects())
        while todo:
            node = todo.pop()
            if node in seen or node in methods or isinstance(node, Literal) or (node, None, None) not in graph:
                continue
            if (root, CPRMVP.hasServiceDescription, node) in graph and graph.value(node, CPRMVP.describes) not in kept:
                continue
            seen.add(node)
            for p, o in graph.predicate_objects(node):
                out.add((node, p, o))
                todo.append(o)
        for p, o in list(out.predicate_objects(root)):
            if p == CPRMVP.hasServiceDescription and graph.value(o, CPRMVP.describes) not in kept:
                out.remove((root, p, o))

    # --- raw

    def get_raw_publication(self, publication):
        parts = publication[CPRMVSERVE["id_parts"]]
        snap = self.snapshot()
        found = parts["cprmvid"]
        if parts["kind"] == "catalog":
            publication["raw_name"] = f"{found}.ttl"
            return self.write_temporary(snap.read(snap.catalogs[found][1]), ".ttl")
        rest = self.rest_of_path(publication)
        if rest:
            folder = f"{snap.descriptions[found][2]}/rulesets/"
            originals = sorted(p for p in snap.files if p.startswith(folder)
                               and PurePosixPath(p).stem == rest[0] and not p.endswith(".ttl"))
            if not originals:
                raise NotFound(f"The service description version {found} holds no original of the rule set {rest[0]}.")
            publication["raw_name"] = PurePosixPath(originals[0]).name
            return self.write_temporary(snap.read(originals[0]), PurePosixPath(originals[0]).suffix)
        publication["raw_name"] = f"{found}.zip"
        return self.write_temporary(self.package_zip(snap, found), ".zip")

    def package_zip(self, snap, description_id):
        """The service model package, as the editor downloads it: service-model/..."""
        folder = snap.descriptions[description_id][2] + "/"
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
            for path in sorted(snap.package_files(description_id)):
                entry = zipfile.ZipInfo("service-model/" + path[len(folder):], date_time=(1980, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                package.writestr(entry, snap.read(path))
        return buffer.getvalue()

    @staticmethod
    def write_temporary(content, suffix):
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
            f.write(content)
            return f.name


class git_service_repository(ServiceRegister, GitServiceRepository):
    """The service model repository as a service register: /services, from the catalog
    version of each organisation in effect on the date (#113)."""

    def catalogs_on(self, snap, on):
        """The catalog version of each organisation in effect on the date, by lineage."""
        chosen = []
        for lineage, versions in sorted(snap.lineages(snap.catalogs).items()):
            try:
                chosen.append(resolve_version(f"{lineage}_{on.isoformat()}_latest", versions, "catalog version"))
            except NotFound:
                continue
        return chosen

    def entries_on(self, snap, on):
        entries = []
        for catalog_id in self.catalogs_on(snap, on):
            g = self.catalog_graph(snap, catalog_id)
            for service, short in self.services_of(g, catalog_id):
                processes = [service, *g.objects(service, DCTERMS.hasPart)]
                produced = sorted({id_of(o) for p in processes for o in g.objects(p, CPSV.produces) if id_of(o)})
                titles = sorted(g.objects(service, DCTERMS.title), key=lambda t: (t.language != "nl", str(t)))
                authority = g.value(service, CV.hasCompetentAuthority)
                entries.append({
                    "id": str(service),
                    "name": str(titles[0]) if titles else None,
                    "type": None,
                    "register": self.register_id(),
                    "rules": f"/rules/{catalog_id},{short}",
                    "organisation": str(authority) if authority is not None else None,
                    "rulesets": produced,
                })
        return entries

    # The generic filters: organisation (the competent authority's IRI), q (part of the
    # service's title), id (the service's IRI) and valid_on.
    def find(self, filters, offset, limit):
        on = filters.get("valid_on") or date.today()
        q = (filters.get("q") or "").casefold()
        hits = [e for e in self.entries_on(self.snapshot(), on)
                if (not filters.get("organisation") or e["organisation"] == filters["organisation"])
                and (not filters.get("id") or e["id"] == filters["id"])
                and (not q or q in (e["name"] or "").casefold())]
        return hits[offset:offset + limit], len(hits)

    # --- the reverse lookups of the ServiceRegister interface

    def get_services_by_organisation(self, acknowledged_organisation):
        entries, _ = self.find({"organisation": acknowledged_organisation.ref}, 0, 10000)
        return [AcknowledgedService(e["id"], e["organisation"] or "") for e in entries]

    def get_rulesets_by_service(self, acknowledged_service):
        entries, _ = self.find({"id": acknowledged_service.ref}, 0, 1)
        return entries[0]["rulesets"] if entries else []

    def get_service_by_ruleset(self, rulesetid):
        if isinstance(rulesetid, dict):  # a publication, as the DSO's module passes it
            rulesetid = rulesetid[CPRMVSERVE["id_parts"]]["cprmvid"]
        for e in self.entries_on(self.snapshot(), date.today()):
            if rulesetid in e["rulesets"]:
                return AcknowledgedService(e["id"], e["organisation"] or "")
        return AcknowledgedService()

    def get_organisation_by_service(self, acknowledged_service):
        if acknowledged_service.get_organisation().ref:
            return acknowledged_service.get_organisation()
        entries, _ = self.find({"id": acknowledged_service.ref}, 0, 1)
        return AcknowledgedOrganisation(entries[0]["organisation"] or "") if entries else AcknowledgedOrganisation()
