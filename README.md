# CPRMV

[![CI](https://github.com/open-regels/cprmv/actions/workflows/ci.yml/badge.svg?branch=acc)](https://github.com/open-regels/cprmv/actions/workflows/ci.yml)
[![Supply-chain audit](https://github.com/open-regels/cprmv/actions/workflows/zizmor.yml/badge.svg?branch=acc)](https://github.com/open-regels/cprmv/actions/workflows/zizmor.yml)
[![Semgrep](https://github.com/open-regels/cprmv/actions/workflows/semgrep.yml/badge.svg?branch=acc)](https://github.com/open-regels/cprmv/actions/workflows/semgrep.yml)

The **Core Public Rule Management Vocabulary** (CPRMV) is an RDF vocabulary for
describing public rules: the rule sets that governments publish, the methods
with which those rules are written, published, referenced and serialised, and the
links between them. It is the basis of a standard for public rule management, with
[Regels Overheid NL](https://regels.overheid.nl) as the Dutch portal for related
knowledge and tooling.

This repository holds three things:

- **The vocabulary**, in Turtle, one folder per version under `rdf/`.
- **The CPRMV Rules Serve API**, a FastAPI service that fetches a rule set from
  its official publication (BWB, CVDR, EU Cellar, Operaton and others) and returns
  it as CPRMV. It also serves the specification and an MCP endpoint, so AI tools
  can call it directly.
- **The ReSpec specification**, the human-readable description of the vocabulary
  and of every acknowledged method, built from `html/`.

CPRMV is maintained by Bas Kaptijn and Peter de Ruijter (ICTU). The code is
licensed under EUPL-1.2 ([LICENSE](LICENSE)); the ReSpec specification is
CC0-1.0.

## Where it runs

| What                          | URL                                                             |
| ----------------------------- | --------------------------------------------------------------- |
| API, stable                   | https://cprmv.open-regels.nl                                    |
| API, stable (alias)           | https://cprmv.open-rules.eu                                     |
| Interactive API docs          | https://cprmv.open-regels.nl/docs                               |
| ReSpec, served by the API     | https://cprmv.open-regels.nl/respec/                            |
| MCP endpoint                  | https://cprmv.open-regels.nl/mcp                                |
| API, acceptance               | https://acc.cprmv.open-regels.nl                                |
| Published ReSpec, per version | `https://standaarden.open-regels.nl/standards/cprmv/<version>/` |

Stable runs what is on `main`; acceptance runs what is on `acc`. Both report
their state at `/health` and `/deploy-status.json`. `/health` reports, in this
order, `"status"`, `"version"` (the vocabulary version), `"environment"` (the tier:
`"acceptance"` or `"stable"`), `"release"` (the release number the image was built
at, `vYYYY.MM.N`; see [Releasing](#releasing)), `"build"` (commit and CI run) and
`"image"` (digest); a value that is not set is `null`. The stable VM also serves
`cprmv.open-rules.eu` as an alias of `cprmv.open-regels.nl`.

## Repository layout

```
rdf/<version>/      the vocabulary (cprmv.ttl), its SHACL shapes and the method definitions (methods/)
html/               ReSpec sources, the build script, and the built specification per version (public/)
serve_api/          the Rules Serve API: src/serve.py, method modules (methods/), tests, Dockerfile
scripts/            CI helper scripts and their bats tests (scripts/test/)
deployment/vm/      the acceptance and stable VMs: compose stacks, the reconciler, provisioning
.github/            workflows, the zizmor config, and the branch rulesets as JSON (rulesets/)
docs/               design specs and implementation plans
```

`CHANGELOG.md` and `ROADMAP.md` follow the vocabulary and the API together;
`METHODS.md` explains how methods work and how to add one.

## Working on it

The Python dependencies are pinned with hashes in `serve_api/requirements.txt`
and `serve_api/requirements-dev.txt`. They are compiled **for Linux** and do not
install on Windows (platform-only packages such as `colorama` are missing). On
Windows, run everything below in Docker, or use WSL. The commands are written for
Git Bash from the repository root.

### Run the API locally

```
docker build -t cprmv-api:local serve_api
docker run --rm -p 8000:8000 cprmv-api:local
```

Then open http://localhost:8000/docs. On Linux or WSL you can also run it without
Docker: `cd serve_api && make install && fastapi dev src/serve.py`.

### Run the tests

The API tests run from `serve_api/` with `pytest`, as CI runs them. In a container,
from the root of the repository:

```
MSYS_NO_PATHCONV=1 docker run --rm -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 -v "$PWD:/r" -w /r/serve_api python:3.14-bookworm sh -c "pip install -q --require-hashes -r requirements-dev.txt && pytest"
```

The whole repository is mounted, not only `serve_api/`: `test_live_suite.py` runs the
live tests from the root of the repository, and fails when it is not there.

`python:3.14-bookworm` is the image that `serve_api/Dockerfile` and `PY_IMAGE` in
`serve_api/Makefile` pin by digest; the tag is enough here, because
`--require-hashes` guards the install either way.

The two `PIP_` settings only silence pip's root-user and upgrade notices.
`MSYS_NO_PATHCONV=1` stops Git Bash rewriting the container paths; elsewhere it
does nothing.

The unit tests run offline. `serve_api/test/sources.py` answers the API's outgoing
requests from recordings in `serve_api/test/fixtures/<source>/`, and the `today`
fixture fixes the date. A request with no recording fails the test, rather than
reaching the source.

**Coverage.** CI requires 90% branch coverage of every file in `serve_api/src/`
and `serve_api/methods/`. To see the same report, run `pytest` with coverage and
check it as CI does:

```
MSYS_NO_PATHCONV=1 docker run --rm -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 -v "$PWD:/r" -w /r/serve_api python:3.14-bookworm sh -c "pip install -q --require-hashes -r requirements-dev.txt && pytest --cov=src --cov=methods --cov-branch --cov-report=term --cov-report=json:coverage.json && python ../scripts/check-coverage.py coverage.json coverage-ratchet.json"
```

A file below the floor is allowed only while it is listed in
`serve_api/coverage-ratchet.json`, at no less than its recorded figure. The list
is empty now; it can only shrink, and a listed figure can only rise.

**Re-recording a source.** The requests are listed in
`serve_api/test/fixtures/requests.json`. To record them again from the real
source, after it has changed:

```
python scripts/record-fixtures.py <source>
```

DSO needs a key: set `DSO_API_KEY` in your shell first. The key is sent, never
written to a fixture. Look at the diff of `serve_api/test/fixtures/` before you
commit it.

**End-to-end tests** (`serve_api/test/e2e/`) run the built image in its tier's
stack, with Caddy, answering from the same recordings. CI's `e2e` job does this
on every pull request; the steps that start the stack are in the job in
`.github/workflows/ci.yml`, and it needs ports 80 and 8000 free. With that stack
up, run the tests from a container with:

```
MSYS_NO_PATHCONV=1 docker run --rm -e E2E_BASE_URL=http://host.docker.internal -e E2E_API_URL=http://host.docker.internal:8000 -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 -v "$PWD:/r" -w /r python:3.14-bookworm sh -c "pip install -q --require-hashes -r serve_api/requirements-dev.txt && pytest -p no:cacheprovider --confcutdir=serve_api/test/e2e serve_api/test/e2e"
```

**Live tests** (`serve_api/test/live/`) run against
`https://acc.cprmv.open-regels.nl`, with the real sources, after each deploy of
`acc`. To run them yourself:

```
MSYS_NO_PATHCONV=1 docker run --rm -e DSO_API_KEY -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 -v "$PWD:/r" -w /r python:3.14-bookworm sh -c "pip install -q --require-hashes -r serve_api/requirements-dev.txt && pytest -p no:cacheprovider --confcutdir=serve_api/test/live serve_api/test/live"
```

Without `DSO_API_KEY` in your shell, the DSO test is skipped.

The shell scripts have [bats](https://github.com/bats-core/bats-core) tests. CI
runs `bats scripts/test deployment/vm/reconciler/test` on a runner that has `git`,
`jq`, `curl`, `flock` and `pip-audit`; on Linux or WSL with those installed, run the
same. The `bats/bats:1.14.0` image lacks `git`, `jq` and `curl`, so in Docker only
the tests that need none of them run as is, for example:

```
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/w" -w /w bats/bats:1.14.0 scripts/test/ci-tier.bats
```

### Recompile the hashed requirements

After changing the dependencies in `serve_api/pyproject.toml`, recompile both
requirements files on Linux, as CI checks them: `make deps-linux` in `serve_api/`
(add `ARGS=--upgrade` to upgrade everything). Windows has no `make`; use the Git
Bash `docker run` command in
[SECURITY-PIPELINE.md, "Recompiling the requirements"](SECURITY-PIPELINE.md#pinned).
The `audit` check recompiles and fails on any difference, so a file compiled on
Windows is rejected.

### Build the ReSpec

From the repository root, on any machine with Docker (Git Bash on Windows too):

```
sh scripts/build-spec.sh
```

It builds the image of `html/build.Dockerfile`, which holds every tool the build
needs at a pinned version (Node, Chromium for ReSpec, Java and PlantUML, pandoc and
LaTeX for the PDF, rdflib), and runs `html/build.sh` in it as your own user. That
script installs the npm packages from `html/package-lock.json`, regenerates the
Markdown and diagrams from `rdf/<version>/` (`html/shaclgen.py`), renders the HTML,
the diagrams and the PDF, and writes:

- `html/public/<version>/`, which GitLab Pages publishes as is;
- `serve_api/respec/<version>/` and the top level of `serve_api/respec/`, which the
  API serves.

`<version>` is the one in `html/package.json`. The folders of earlier versions are
never written. All of it is committed. The first run builds the image (several
minutes); after that a build takes under a minute.

The `spec` check (`.github/workflows/spec.yml`) runs the same build on every pull
request that touches the specification and fails when the result differs from what
is committed (the PDF aside, which embeds the build time). The built specification
is kept as the run's `specification` artifact for 30 days.

### Add or change a method

Methods are defined in RDF under `rdf/<version>/methods/<module>/` and implemented
as Python modules in `serve_api/methods/`. After changing the RDF, run
`make -B methods` in `serve_api/` to refresh `serve_api/data/` (`-B`: the target has
the name of the `methods/` folder). Never edit `serve_api/data/` by hand: the `test`
check fails unless it is what `rdf/<version>/` defines (`python
scripts/check-method-data.py`). The naming rules
between the two are in [METHODS.md](METHODS.md).

The specification's Markdown and diagrams are generated from the same RDF, and the
`test` check compares them. Regenerate them as described in
[html/README.md](html/README.md) ("Tests van shaclgen.py").

Every method in `cprmvmethods` states where it is deemed applicable with
`dct:spatial`: a country (`http://publications.europa.eu/resource/authority/country/NLD`),
the European Union (`…/country/EUR`) or the whole world
(`http://sws.geonames.org/6295630/`). A test checks that each acknowledged method has
one.

### Configure an instance

An API instance supports the whole catalog by default. To support part of it, or to
set something differently from the catalog, give it a folder of Turtle files in
`CPRMV_CONFIG_DIR` (mounted into the container, for example). The API reads them
after the catalog, at start-up:

```turtle
@prefix cprmv: <https://standaarden.open-regels.nl/standards/cprmv/0.4.4#> .
@prefix cprmv-serve: <https://cprmv.open-regels.nl/0.4.4/serve-api/> .
@prefix cprmvmethods: <https://cprmv.open-regels.nl/0.4.4/methods/> .
@prefix core-api: <https://cprmv.open-regels.nl/0.4.4/methods/core-api#> .

# Supported: the Dutch and worldwide methods, Formex 4, but not FLINT.
cprmv-serve:instance
    cprmv-serve:selectsArea <http://publications.europa.eu/resource/authority/country/NLD>,
                            <http://sws.geonames.org/6295630/> ;
    cprmv-serve:selectsMethod cprmvmethods:fmx4 ;
    cprmv-serve:excludesMethod cprmvmethods:flint .

# Replaces the catalog's value: for each subject and property stated here.
cprmvmethods:roo core-api:api-base-url <https://roo.test.example/v1/> .
```

- No `selectsArea` and no `selectsMethod`: every method is supported, less the
  excluded ones.
- The API's own `core-*` methods are always supported, and so is every method a
  supported one needs, whatever its area and even if excluded: the methods it is `a`
  (`iou-operaton` brings `operaton` and the worldwide `dmn13`) and the methods it
  `cprmv-serve:utilizes` (`dso` brings `dso-service-register` and `roo`).
- A subject with a `cprmv:id` the catalog lacks is a method of the instance's own; it
  is loaded if a Python class for it is in the image.
- A method not supported is not loaded, but stays in `/methods`, which states
  `cprmv-serve:instance cprmv-serve:supports` for each method the instance loaded.

## From pull request to production

Development and CI live on GitHub. Two long-lived branches each drive a tier:
`acc` is the integration branch and runs on acceptance; `main` is the stable
release. GitLab only hosts the published ReSpec.

```mermaid
flowchart TD
    A["Feature branch from acc"] --> B["Pull request into acc"]
    B --> C{"audit, scan, test, build"}
    C -->|green| D["Merge into acc"]
    D --> E["publish: image sha-commit and acc to GHCR"]
    E --> F["Acceptance VM reconciles from acc"]
    F --> G["deploy: waits for the VM to report the commit"]
    G --> H["Release pull request acc to main"]
    H --> I{"audit, scan, test, build"}
    I -->|green| J["Merge into main"]
    J --> K["publish: sha-commit, stable, version and release"]
    K --> L["Stable VM reconciles from main"]
    L --> M["deploy: waits for the VM to report the commit"]
    J -.->|at a release, by /bump-release| N["Push main to GitLab"]
    N --> O["GitLab Pages publishes the ReSpec"]
```

| Tier       | Branch | Host                       | Image tags                              | GitHub environment |
| ---------- | ------ | -------------------------- | --------------------------------------- | ------------------ |
| acceptance | `acc`  | `acc.cprmv.open-regels.nl` | `sha-<commit>`, `acc`                   | `acceptance`       |
| stable     | `main` | `cprmv.open-regels.nl`, alias `cprmv.open-rules.eu` | `sha-<commit>`, `stable`, `<version>`, `vYYYY.MM.N` | `stable`           |

The image is `ghcr.io/open-regels/cprmv-api` and is public. Each tier has its own
Azure VM, and **the VM pulls; nothing pushes to it.** Every 2 minutes it reads the
head of its branch, pulls the image for that commit by digest, starts it with
Docker Compose, checks `/health`, and rolls back to the previous release if that
fails. It reports the outcome at `/deploy-status.json`, which the `deploy` job
reads. A merge into `acc` or `main` is therefore a deploy.

### Checks

| Check     | What it does                                                   | Required     |
| --------- | -------------------------------------------------------------- | ------------ |
| `audit`   | zizmor, Renovate config, requirements in step and hashed       | yes          |
| `scan`    | Semgrep Code and Supply Chain                                  | yes          |
| `test`    | compile and import the API, `pytest` with the coverage floor, shellcheck, bats | yes (note 1) |
| `build`   | build the image and check `/health`                            | yes (note 1) |
| `requirements-review` | the Python requirements against the dependency register, PyPI's hashes and the 14-day cooldown | yes (note 1) |
| `e2e`     | the image in its tier's stack, against recorded sources        | on `acc` (note 2) |
| `publish` | push the image to GHCR and attest it; after a merge only       | no           |
| `deploy`  | wait for the tier's VM to run the commit; after a merge only   | no           |
| `e2e-live` | live tests against acceptance, after each deploy of `acc`; a failure opens an issue | no |

Note 1: required on both `acc` and `main`.
Note 2: required on `acc`; on `main` once it has reported on a release pull request (see SECURITY-PIPELINE.md).

A daily **dependency audit** runs `pip-audit` over the pinned requirements of `acc`
and `main` and keeps a tracking issue open while anything is found. **Renovate**
opens the pull requests that move pinned actions, images and packages.

For detail, read:

- [SECURITY-PIPELINE.md](SECURITY-PIPELINE.md): every pin and who moves it, the
  checks, the branch rulesets, the audit rule and accepted findings.
- [deployment/vm/README.md](deployment/vm/README.md): the VMs, provisioning, DNS,
  the reconciler, reading `deploy-status.json`, and the release flow.

### Releasing

A release has a **release number**, `vYYYY.MM.N` (CalVer: `.0` is the first
release in a month, `.1`, `.2`, ... follow in the same month, and the count
restarts each month). It sits **next to** the version, not in place of it: the
version (in `serve_api/pyproject.toml`) is the vocabulary version, which stays the same across releases
that differ in dependencies, fixes or deployment. No git tags and no GitHub
Releases.

The number lives in `serve_api/RELEASE`, one line, written only by a release.
`ci.yml` reads it with `scripts/read-release.sh`, fails the build on a malformed
value, and passes it to the image as `BUILD_RELEASE`; `/health` reports it as
`"release"` (`null` before the first release and in local builds). Acceptance
reports the last release its code is at or after; `build.sha` says exactly what
runs. On `main`, `publish` also tags the image `:vYYYY.MM.N`.

Cut a release with the Claude Code command `/bump-release`
([.claude/commands/bump-release.md](.claude/commands/bump-release.md)). It never
pushes to `acc` or `main` and never merges a pull request; a maintainer merges
both. In short:

1. Reconcile the open pull requests (Renovate's and others): the ones that belong
   in the release are merged into `acc` first.
2. Compute the next number from `serve_api/RELEASE` on `main` and today's date.
3. On a branch `release/vYYYY.MM.N` from `acc`: write `serve_api/RELEASE` and the
   release SBOM (below), and open a pull request `Release vYYYY.MM.N` into `acc`.
4. Open the pull request `Release vYYYY.MM.N` from `acc` into `main`. Merging it
   deploys stable.
5. Check that both stable hosts report the release and the merge commit at
   `/health`, that GHCR has the tag, and that the `Release SBOM` run is green.
6. Push `main` fast-forward to the GitLab remote. That starts the Pages job, which
   publishes the ReSpec at `standaarden.open-regels.nl/standards/cprmv/<version>/`.
   It is a fixed step of every release: checked with `git merge-base
   --is-ancestor` first, confirmed with `git ls-remote` after, and stopped if
   GitLab has diverged.

**The release SBOM.** Each release commits
`docs/sbom/cprmv-api-vYYYY.MM.N.cdx.json`, generated from
`serve_api/requirements.txt` in the image and with the tool CI uses. Both are
read from the repository, so the command does not go stale when Renovate moves
the image digest: the image from the `FROM` line of `serve_api/Dockerfile`, the
tool pin from `sbom.yml` (Git Bash shown):

```
PY_IMAGE=$(sed -n 's/^FROM \(python:[^ ]*\).*/\1/p' serve_api/Dockerfile | tr -d '\r')
CDX=$(grep -oE 'cyclonedx-bom==[0-9.]+' .github/workflows/sbom.yml)
MSYS_NO_PATHCONV=1 docker run --rm -e PIP_ROOT_USER_ACTION=ignore -e PIP_DISABLE_PIP_VERSION_CHECK=1 -v "$PWD:/w" -w /w "$PY_IMAGE" sh -c "pip install -q $CDX && python scripts/write-sbom.py && python scripts/write-sbom.py --check"
```

The file is named after `serve_api/RELEASE`; without it the script refuses. The
`Release SBOM` workflow fails the release pull request that adds the file if it
does not match the requirements, and a push to `main` if `serve_api/RELEASE` or
the SBOM for that release is missing. `docs/sbom/cprmv-api-0.4.3.cdx.json` is the
record of what stable ran before release numbers and stays as it is. The
container image carries its own SBOM attestation (BuildKit, `sbom: true` in
`ci.yml`) in GHCR.

**Raising the vocabulary version** is a separate, occasional change, made through
its own pull request into `acc`. A released version is frozen: everything new goes
into the next one. From the repository root:

```
python scripts/bump-vocabulary.py <new version>
```

It refuses, before writing anything, unless every place agrees on the current
version, the new one is higher, `serve_api/data/` is what `rdf/<old>/` defines (run
`make methods` first if not) and Python can import rdflib, which the generator
needs. Then it:

- copies `rdf/<old>/` to `rdf/<new>/` and renumbers it, as static files (whole
  versions only);
- freezes the old method definitions in `serve_api/data/<old>/`, so the method
  IRIs of the old version keep resolving (`/<old>/methods/<name>`);
- sets the new version in `serve_api/pyproject.toml` (the API's version, read by
  the code, the image label and tag, and the Makefile), `html/package.json` (the
  specification's, read by `shaclgen.py`), `html/js/config.js`,
  `html/js/organisation-config.js` and the API's test fixture;
- regenerates `serve_api/data/` (as `make methods` does) and the specification's
  Markdown and diagrams.

In `html/js/config.js` the old version and its `publishDate` become
`previousPublishVersion` and `previousPublishDate`. Left by hand: the new
`publishDate` and the ReSpec build (`sh scripts/build-spec.sh`, see "Build the
ReSpec"), when the new version is published, and its entry in `CHANGELOG.md`; both
are done at the release that ships it (`/bump-release` steps 2 and 3).
`scripts/test/test_vocabulary_version.py` checks that
the places agree.

## Contributing

- Branch from `acc`. Open pull requests into `acc`; only release pull requests go
  from `acc` into `main`.
- Nothing reaches `acc` or `main` except through a pull request. The branch
  rulesets require the checks above, allow merge commits only, and block force
  pushes and branch deletion.
- Commit messages follow the Conventional Commits style the history already uses:
  `feat(api): ...`, `fix(deploy): ...`, `ci: ...`, `docs: ...`,
  `build(deps): ...`.
- On Windows, keep to Docker or WSL for anything that installs the Python
  requirements or recompiles them (see [Working on it](#working-on-it)).
- Pull requests from forks cannot run `scan` yet, because GitHub passes no secrets
  to them; see [SECURITY-PIPELINE.md](SECURITY-PIPELINE.md#checks). Ask for a
  branch in this repository instead.

What changed per version is in [CHANGELOG.md](CHANGELOG.md); what is planned is in
[ROADMAP.md](ROADMAP.md).
