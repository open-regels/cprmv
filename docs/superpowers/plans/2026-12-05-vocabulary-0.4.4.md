# Vocabulary version 0.4.4 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `acc` carries vocabulary 0.4.4 everywhere 0.4.3 was current, the API takes its version from one place, method IRIs of released versions keep resolving, and a script does the next bump.

**Architecture:** First the API is made version-independent while still at 0.4.3, with a frozen copy of 0.4.3's method definitions behind a versioned route. Then the bump script, tested on a fake repository. Then the script is run for 0.4.4, and the result checked.

**Tech Stack:** Python 3.14 (FastAPI, rdflib, `tomllib`), pytest, bats, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-05-vocabulary-0.4.4-design.md`

## Global Constraints

- Frozen, never edited: `rdf/0.4.0` to `rdf/0.4.3`, `html/public/0.4.*`, `serve_api/respec/0.4.*`, and, once made, `serve_api/data/0.4.3/`.
- The API's version: `[project] version` in `serve_api/pyproject.toml`. The specification's: `version` in `html/package.json`. Nothing else holds a current version as a literal, except the vocabulary's own files and `html/js/*.js`.
- A version is `MAJOR.MINOR.PATCH`, validated as a whole string (`^[0-9]+\.[0-9]+\.[0-9]+$`) wherever it is read.
- The script is stdlib only: the `requirements-review` job runs `scripts/test` with pytest and nothing else installed.
- No `CHANGELOG.md` entry; no ReSpec HTML or PDF build.
- `test`, `build` and `requirements-review` keep their names.
- Every commit needs the owner's approval first: stage, report, hand over the check and its expected result, and wait. No attribution lines. Never bypass a hook.

**The checks** (from the repository root):

- API: `cd serve_api && pytest -q` (26 now)
- scripts: `python -m pytest scripts/test -q`, and `bats scripts/test` in a Linux container on Windows
- generator: `python -m pytest html/test -q` (36 now)
- shellcheck on every changed `*.sh`

## Review Focus

1. `/0.4.3/methods/bwb` after the bump answers with the 0.4.3 IRI and 0.4.3 content, not with 0.4.4's. Task 3.
2. A version path that is not a version (`/respec/methods/x`, `/../methods/x`, `/0.4.3.1/methods/x`): 404, and the `/respec` pages still served. Task 1.
3. The bump script run twice, or with a lower or equal version: it stops before changing anything. Task 2.
4. A file in `rdf/0.4.3/` with `0.4.30` or `10.4.3` in it: left alone. Task 2.
5. The image built without the `VERSION` build argument (a local `docker build`): it still starts and reports the version from `pyproject.toml`. Task 1.

---

### Task 1: The API's version in one place, and versioned method IRIs

**Files:**
- Modify: `serve_api/src/utils/constants.py`, `serve_api/src/serve.py`, `serve_api/methods/dso.py`, `frbr_sru.py`, `roo.py`
- Modify: `serve_api/Dockerfile`, `serve_api/Makefile`, `.github/workflows/ci.yml` (jobs `build` and `publish`)
- Create: `scripts/read-version.sh`, `scripts/test/read-version.bats`
- Create: `serve_api/data/0.4.3/cprmvmethods.ttl`, `serve_api/data/0.4.3/cprmv.ttl` (copies of `serve_api/data/cprmvmethods.ttl` and `cprmv.ttl`)
- Create: `serve_api/test/test_versions.py`
- Modify: `serve_api/test/test_serve.py` (the literals `"0.4.3"` in the root and health tests)

**Interfaces:**
- Produces, in `src/utils/constants.py`:
  - `VERSION: str`, read with `tomllib` from `Path(__file__).resolve().parents[2] / "pyproject.toml"`, validated;
  - `method_namespaces(version: str) -> tuple[Namespace, Namespace]` (serve-api, methods);
  - `CPRMV`, `CPRMVSERVE`, `CPRMVMETHODS`, `COREAPI` built from `VERSION`.
- Produces, in `src/serve.py`:
  - `FROZEN_METHODS: dict[str, Graph]`, one graph per folder `data/<x.y.z>/`, each the two files parsed;
  - the route `/{version}/methods/{method_name}`.
- Produces: `scripts/read-version.sh` prints the validated version from `serve_api/pyproject.toml`, exit 1 with a message otherwise (modelled on `scripts/read-release.sh`).

- [ ] **Step 1: Write the failing tests**

`serve_api/test/test_versions.py`:

```python
def test_the_version_comes_from_pyproject(): ...
    # constants.VERSION == tomllib.load(pyproject)["project"]["version"]; app.version == VERSION
def test_namespaces_follow_the_version(): ...
    # str(CPRMVMETHODS) == f"https://cprmv.open-regels.nl/{VERSION}/methods/"
def test_a_current_method_iri_resolves(): ...
    # GET /{VERSION}/methods/bwb?format=ttl -> 200, body contains f"/{VERSION}/methods/bwb"
@pytest.mark.parametrize("version", ["0.4.3"])
def test_a_frozen_method_iri_resolves_with_its_own_version(version): ...
    # 200; body contains f"/{version}/methods/bwb"; no f"/{VERSION}/methods/" unless version == VERSION
def test_a_version_never_served_is_not_found(): ...
    # /0.4.1/methods/bwb -> 404
@pytest.mark.parametrize("path", ["/0.4.3.1/methods/bwb", "/x/methods/bwb", "/respec/methods/bwb"])
def test_a_path_that_is_not_a_version_is_not_found(path): ...
    # 404
def test_respec_is_still_served(): ...
    # GET /respec/ -> 200
def test_a_method_the_version_does_not_have_is_not_found(): ...
    # /{VERSION}/methods/no-such-method -> 404
def test_methods_without_a_version_is_the_current_graph(): ...
    # GET /methods?format=ttl contains f"/{VERSION}/methods/"
```

`scripts/test/read-version.bats`: a valid version is printed; `0.4`, `0.4.3\nx`, a missing file and a missing key each exit 1 with a message on stderr.

The root and health tests in `test_serve.py` compare with `VERSION`.

- [ ] **Step 2: Run the API check and the bats.** Expected: the new tests fail (unknown names, the route, 404s), the 26 existing ones pass.

- [ ] **Step 3: Implement**

- `constants.py` and `serve.py` as in the Interfaces. The route returns 404 (`fastapi.HTTPException`) for an unknown version and for a method the graph lacks. The three method modules import their namespaces from `constants`.
- The Dockerfile copies `pyproject.toml` to `/app/` and labels the image from `ARG VERSION` (no default: an empty label is acceptable for a local build; the API reads `pyproject.toml`, not the label).
- `scripts/read-version.sh` replaces the inline `python3 -c` in `publish`'s tags step, and both `build` and `publish` pass `VERSION` as a build argument from it, in a step before the build.
- The Makefile's `methods` target reads the version from `pyproject.toml` (`python3 -c` with `tomllib`) and uses `../rdf/$(VERSION)`.
- `serve_api/data/0.4.3/` is a byte copy of today's two files.

- [ ] **Step 4: Run all checks, and build the image**

Expected: API 26 + the new ones pass; bats green; shellcheck clean.
Run: `docker build serve_api` without build arguments, then `docker run` it and `curl /health` and `/0.4.3/methods/bwb`. Expected: `"version":"0.4.3"`, and 200. Stop the container afterwards (it is yours, started for this check, not a dev server).

- [ ] **Step 5: Stage, hand over, commit after approval**

```
feat(api): one version source, and method IRIs of released versions keep resolving
```

---

### Task 2: The bump script

**Files:**
- Create: `scripts/bump-vocabulary.py`, `scripts/test/test_bump_vocabulary.py`

**Interfaces:**
- Produces, in `scripts/bump-vocabulary.py` (imported in its test with `importlib`, as the other script tests do):
  - `replace_version(text: str, old: str, new: str) -> str` — whole versions only: not preceded by a digit or `.`, not followed by a digit or `.<digit>`;
  - `current_versions(repo: Path) -> dict[str, str]` — the version in each place: `serve_api/pyproject.toml`, `html/package.json`, `html/js/config.js` (`publishVersion`), `html/js/organisation-config.js` (the standards link), and the highest `rdf/<x.y.z>/`;
  - `copy_vocabulary(repo, old, new) -> list[Path]` — copies `rdf/<old>` to `rdf/<new>` without `.DS_Store` files (any name ending in it) and replaces the version in every file that decodes as UTF-8; returns the changed files;
  - `freeze_methods(repo, old) -> None` — `serve_api/data/cprmvmethods.ttl` and `cprmv.ttl` to `serve_api/data/<old>/`, refusing if that folder exists;
  - `set_versions(repo, old, new) -> None` — the four places, and `serve_api/test/cprmvmethods.test.ttl`;
  - `regenerate_data(repo, version) -> None` — what `make methods` does: `cprmv.ttl`, `cprmvmethods.ttl` followed by every `methods/*/method.ttl` in sorted folder order, and every `methods/*/*.xsl`, into `serve_api/data/`;
  - `main(argv: list[str], repo: Path, run=subprocess.run) -> int` — checks, then the steps in the design's order; `run` is called for `shaclgen.py` (with `cwd=repo/"html"`) so tests can replace it; 0 on success, 1 with a message on refusal, before anything is written.

- [ ] **Step 1: Write the failing tests**

On a fake repository in `tmp_path` with the places above at `1.2.3` and a small `rdf/1.2.3/`:

```python
def test_only_whole_versions_are_replaced(): ...
    # "1.2.3 x1.2.3 1.2.30 11.2.3 1.2.3.4 v1.2.3/" -> "1.2.4 x1.2.4 1.2.30 11.2.3 1.2.3.4 v1.2.4/"
def test_the_places_must_agree_before_a_bump(fake_repo): ...          # one place at 1.2.2 -> 1, nothing written
def test_the_new_version_must_be_higher(fake_repo): ...               # 1.2.3 and 1.2.2 -> 1
def test_an_existing_vocabulary_folder_is_not_overwritten(fake_repo): ...  # rdf/1.2.4 exists -> 1
def test_a_version_that_is_not_x_y_z_is_refused(fake_repo): ...        # "1.2" and "1.2.4\n" -> 1
def test_the_vocabulary_is_copied_and_renumbered(fake_repo): ...       # rdf/1.2.4 files; IRIs renumbered; rdf/1.2.3 unchanged
def test_macos_files_are_not_copied(fake_repo): ...                    # rdf/1.2.3/methods/.!1!.DS_Store not in rdf/1.2.4
def test_binary_files_are_copied_unchanged(fake_repo): ...
def test_the_methods_of_the_old_version_are_frozen(fake_repo): ...     # serve_api/data/1.2.3/ == the data before the bump
def test_all_places_name_the_new_version(fake_repo): ...               # current_versions(...) all "1.2.4"
def test_data_is_regenerated_as_make_methods_does(fake_repo): ...      # concatenation order, xsl copied
def test_the_generator_is_run_in_html(fake_repo): ...                  # run called once with cwd html
def test_a_second_run_changes_nothing(fake_repo): ...                  # 2nd main([... "1.2.4"]) -> 1, tree unchanged
```

- [ ] **Step 2: Run the scripts check.** Expected: the new tests fail, the existing ones pass.

- [ ] **Step 3: Implement `scripts/bump-vocabulary.py`** with the interfaces above, stdlib only, and the closing message: what was done, and "Left: the ReSpec build (`sh scripts/build-spec.sh`, once it exists), and the `CHANGELOG.md` entry at the release."

- [ ] **Step 4: Check `regenerate_data` against `make methods`**

In a scratch copy of the repository at 0.4.3, call `regenerate_data(copy, "0.4.3")`.
Expected: `serve_api/data/` unchanged (`git status` clean, line endings aside). Any difference is a finding: stop and rule.

- [ ] **Step 5: Run all checks.** Expected: green.

- [ ] **Step 6: Stage, hand over, commit after approval**

```
feat(spec): a script for the next vocabulary version
```

---

### Task 3: The bump to 0.4.4

**Files:** whatever the script writes; plus `README.md` ("Changing the vocabulary version"), and a consistency test.

- [ ] **Step 1: Write the consistency test**

`scripts/test/test_vocabulary_version.py`:

```python
def test_the_version_places_agree(): ...
    # current_versions(REPO) has one distinct value
def test_every_frozen_methods_folder_is_a_released_version(): ...
    # each serve_api/data/<v>/ has an rdf/<v>/ and v < the current version
```

It passes on 0.4.3 already: it guards, it does not drive this task. Run it. Expected: pass.

- [ ] **Step 2: Run the bump**

Run: `python scripts/bump-vocabulary.py 0.4.4`. Expected: exit 0 and the closing message.

- [ ] **Step 3: Check the result**

- `git status --short`: `rdf/0.4.4/` (86 files), `serve_api/data/0.4.3/` unchanged, `serve_api/data/*` regenerated, the four places, the test fixture, `html/*.md` and `html/puml/*.puml` regenerated.
- `git grep -n "0\.4\.3" -- . ':!rdf/0.4.[0-3]' ':!html/public/0.4.*' ':!serve_api/respec' ':!serve_api/data/0.4.3' ':!docs' ':!CHANGELOG.md' ':!scripts/test'`: only lines that speak of 0.4.3 as history (the SBOM `cprmv-api-0.4.3.cdx.json`, `/bump-release`'s explanation). List them in the ledger; anything else is a finding.
- `diff -r rdf/0.4.3 rdf/0.4.4` shows only version changes (compare after replacing back).

- [ ] **Step 4: Run all checks**

Expected: API (with `/0.4.3/methods/bwb` now a frozen version and `/0.4.4/methods/bwb` current: Review Focus 1), scripts, generator and bats green. The generator's output test compares with the regenerated files, so it passes by construction; read `git diff --stat -- html/*.md html/puml` and confirm the changes are version numbers only.

- [ ] **Step 5: The README**

"Changing the vocabulary version" becomes: run the script, then the ReSpec build, and the `CHANGELOG.md` entry at the release. The list of places and the `grep` go. The line in "Releasing" that names the version (0.4.3) says 0.4.4 or no number.

- [ ] **Step 6: Stage, hand over, commit after approval, push, and open the pull request**

```
feat: vocabulary version 0.4.4
```

The pull request into `acc`: closes #59; says that no release follows until the container build (#41) is in; lists what the consistency test and the `git grep` found.

---

### After the tasks

1. A fresh reviewer on the whole branch, with the Review Focus.
2. The parked #41 design edits and plan (`scratchpad/parked41/`) are reworked for 0.4.4: the build targets `html/public/0.4.4/`, the `hasPart` and other fixes go into `rdf/0.4.4/`, and nothing in 0.4.3 changes.
