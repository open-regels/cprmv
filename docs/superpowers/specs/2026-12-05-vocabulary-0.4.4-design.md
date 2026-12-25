# CPRMV: vocabulary version 0.4.4

Status: approved 5 December 2026. Issue #59.

## Intent

0.4.3 is released and stays as it is. All new work on CPRMV is for **0.4.4**, which
has to be named everywhere 0.4.3 is named now, IRIs included. Only the folders of
earlier versions keep their own number: `rdf/0.4.0` to `rdf/0.4.3`,
`html/public/0.4.0` to `0.4.3` and `serve_api/respec/0.4.0` to `0.4.3`.

This replaces an earlier decision (4 December 2026) to correct `hasPart` in the
published 0.4.3. The correction goes into 0.4.4, with the container build (#41).

The release number (`vYYYY.MM.N`, `serve_api/RELEASE`) is unaffected: it says what
was deployed, the vocabulary version says which vocabulary. The release that takes
0.4.4 to stable is the next `/bump-release` after this work.

## Decided (5 December 2026)

- 0.4.3 is frozen; new work is 0.4.4.
- The bump is its own pull request, before the container build (#41) and the API
  tests (#29).
- In the same pull request the API takes its version from one place.
- No release before the bump.
- **Method IRIs of every released version keep resolving**, each with the
  definitions of its own version (see "Method IRIs of earlier versions").
- **`CHANGELOG.md` gets its `v0.4.4` entry at the release**, not now.

## What the bump changes

Measured on `acc` at `345cc8e`:

- **The vocabulary:** `rdf/0.4.4/`, a copy of `rdf/0.4.3/` (88 files) in which every
  `0.4.3` becomes `0.4.4`: 197 mentions in 45 files, in the IRIs, `owl:versionIRI`
  and `owl:versionInfo`. Static files, as Bas prefers. The two stray macOS files in
  `rdf/0.4.3/methods/` (`.!9350!.DS_Store`, `.!9378!.DS_Store`) are not copied.
- **The ReSpec sources:** `html/package.json` (`shaclgen.py` reads its version from
  it), `publishVersion` in `html/js/config.js`, the link in
  `html/js/organisation-config.js`, and the regenerated Markdown and diagrams.
- **The API:** the version in `serve_api/pyproject.toml`, `serve.py` (`version=` and
  the `/0.4.3/methods/{method_name}` route), the namespaces in
  `src/utils/constants.py` and in `methods/dso.py`, `frbr_sru.py` and `roo.py`, the
  image label in the Dockerfile, the `methods` target in the Makefile, the tests,
  and `serve_api/data/` (regenerated from `rdf/0.4.4/`).
- **Not rebuilt here:** the HTML and PDF of 0.4.4. The container build (#41) makes
  them, from the start for 0.4.4 only. Until then `/respec` serves 0.4.3.

## The API's version in one place

`serve_api/pyproject.toml` (`[project] version`) becomes the one place. CI already
reads it there for the image tag.

- `src/utils/constants.py` reads it with `tomllib` and defines `VERSION`; the
  namespaces are built from it, as `shaclgen.py` does with `html/package.json`.
- `serve.py` uses `VERSION` for `version=` and the route
  (`/{VERSION}/methods/{method_name}`). The three method modules import their
  namespaces from `constants.py`.
- The Dockerfile copies `pyproject.toml` into the image, and the label comes from a
  build argument that CI fills from the same file.
- The Makefile's `methods` target reads it too.
- The tests compare with `VERSION`, not with a literal.

So the API's version is written in `serve_api/pyproject.toml`, and the
specification's in `html/package.json`. A test in `scripts/test` checks that the
two, `publishVersion` in `config.js` and the latest folder in `rdf/` agree, so they
cannot drift apart.

## The bump script

`python scripts/bump-vocabulary.py 0.4.4`, from the repository root:

1. reads the current version from `serve_api/pyproject.toml`, checks that the
   other places agree, and stops if `rdf/<new>/` exists or the new version is not
   higher;
2. copies `rdf/<old>/` to `rdf/<new>/` and replaces the old version with the new
   one in every text file there. It replaces only the whole version: `0.4.3`
   followed by a digit (`0.4.30`) is left alone;
3. copies `serve_api/data/cprmvmethods.ttl` and `cprmv.ttl` to
   `serve_api/data/<old>/` (see "Method IRIs of earlier versions"), and sets the
   version in the places of the previous section;
4. regenerates `serve_api/data/` (what `make methods` does) and the Markdown and
   diagrams (`shaclgen.py`);
5. prints what is left by hand: the ReSpec build, and the `CHANGELOG.md` entry at
   the release.

Its tests, in `scripts/test/` (run by the required `requirements-review` job), work
on a small fake repository and check each step, including the refusals.

The script is the same for every later version; the README's "Changing the
vocabulary version" section points to it instead of its list and `grep`.

## Method IRIs of earlier versions

A method IRI such as `https://cprmv.open-regels.nl/0.4.3/methods/bwb` is part of a
published vocabulary, so it keeps resolving after the bump, to what 0.4.3 published.

- The route becomes `/{version}/methods/{method_name}`. For the current version it
  answers from the knowledge graph it uses now. For an earlier version it answers
  from that version's frozen copy: `serve_api/data/<version>/cprmvmethods.ttl` and
  `cprmv.ttl`, loaded at start-up, one graph per version. The method is looked up
  in that version's namespaces.
- Any other version gives 404, and so does a method the version does not have.
- The route existed from 0.4.3 on, so the frozen copies start at 0.4.3. IRIs of
  0.4.1 and earlier never resolved and still do not.
- The bump script freezes the outgoing version: before it regenerates
  `serve_api/data/`, it copies the current `cprmvmethods.ttl` and `cprmv.ttl` to
  `serve_api/data/<old>/`. About 60 kB per version.
- `/methods`, without a version, keeps answering the current version.

## Not in this change

- Building the 0.4.4 specification (#41).
- Changes to the vocabulary itself, such as `hasPart` (#41).
- A release: `acc` carries 0.4.4 in development; no release until it is done.

## Risks

- **A release in between** would publish an unfinished 0.4.4 to stable and to the
  GitLab Pages. `/bump-release` already asks whether the vocabulary version
  changed; the answer here is "yes, 0.4.4", and that release waits until the
  container build is in.
- **Something else that hard-codes 0.4.3** and is missed: the consistency test
  catches the version places; a `git grep` for `0.4.3` outside the frozen folders,
  in the pull request, shows the rest.
