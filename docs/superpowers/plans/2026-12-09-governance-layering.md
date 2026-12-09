# Governance layering of method configuration — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every method in the catalog states where it is deemed applicable (`dct:spatial`: a country, the EU, or the world), and a CPRMV API instance can be given an RDF overlay that selects the methods it supports (by area and by name), replaces catalog settings, and adds methods of its own; the generated `serve_api/data/` is checked against `rdf/`, never edited by hand.

**Architecture:** First two broken catalog entries. Then the areas in the method definitions and the shapes, with the API terms for an instance. Then the CI check of the generated data. Then the overlay in the API: reading and replacing, selecting, loading only what is supported, and marking it. Last the specification.

**Tech Stack:** Turtle, SHACL (core only; pyshacl by hand), Python 3.14 (FastAPI, rdflib), pytest, GitHub Actions, the ReSpec container build.

**Spec:** `docs/superpowers/specs/2026-12-09-governance-layering-design.md` · **Issue:** #76 · **Branch:** `feat/governance-layering`, from `acc` at `ba31b3b`

## Global Constraints

- Frozen, never edited: `rdf/0.4.0` to `rdf/0.4.3`, `html/public/0.4.*` except `0.4.4`, `serve_api/respec/0.4.*` except `0.4.4`, `serve_api/data/0.4.3/`.
- The folder structure of `rdf/0.4.4/methods/` stays.
- `serve_api/data/` only ever changes by `make -B methods` (the target has the folder's name and is not `.PHONY`).
- Shapes: core SHACL only.
- Without `CPRMV_CONFIG_DIR` the API behaves exactly as now: the existing tests pass unchanged.
- The Python class hierarchy in `serve_api/methods/` is not changed.
- No new dependency.
- Tests follow the test foundation: unit tests in `serve_api/test/unit/`, no network, the 13 strict xfails untouched, every file ≥ 90% branch coverage.
- The deployment in `deployment/vm/` is not changed.
- No `CHANGELOG.md` entry.
- Every commit needs the owner's approval first: stage, report, hand over the check and its expected result, and wait. No attribution lines. Never bypass a hook. No worktree.

**The checks** (from the repository root):

- API, as CI runs it: `cd serve_api && pytest --cov=src --cov=methods --cov-branch --cov-report=term --cov-report=json:coverage.json` (197 passed, 13 xfailed at `ba31b3b`), then `python scripts/check-coverage.py serve_api/coverage.json serve_api/coverage-ratchet.json`
- generator and scripts: `python -m pytest html/test scripts/test -q` (421 passed, 1 skipped at `ba31b3b`)
- vocabulary, by hand: `cd rdf/0.4.4 && sh test.sh` (exits 0; needs `pip install pyshacl`)
- specification: `sh scripts/build-spec.sh`, then `git status` shows only intended changes

## Review Focus

1. The area of each method (the table in the design). Task 1.
2. An area is not inherited along the method chain: `repository-overheid-nl-bwb` has NLD only. Task 1.
3. Replacing touches only the subject and property the overlay states. Task 3.
4. With an overlay that leaves out a reference method, a publication method or a register, every request path still works or answers "unsupported", never a `KeyError`. Task 3.
5. `dso` brings `dso-service-register` and `roo` with it. Task 3.
6. Without an overlay nothing changes, `/methods` included except the `supports` statements. Task 3.

---

### Task 0: Two broken catalog entries

**Files:**
- Modify: `rdf/0.4.4/cprmvmethods.ttl` (`cprmvmethods:alef-regelspraak` → `cprmvmethods:regelspraak` in the three `acknowledged` lists)
- Create: `rdf/0.4.4/methods/regalgo/method.ttl` (`a cprmv:RuleMethod; cprmv:methodKind cprmv:FormalisationMethod; cprmv:id "RegAlgo"`, the README's description as `cprmv:comment`)
- Regenerate: `serve_api/data/` (`make -B methods`), `html/*.md`, `html/puml/*.puml`
- Modify: `serve_api/test/unit/test_method_chain.py`

- [ ] **Step 1: The failing test:** every member of every `acknowledged` list has a `cprmv:id` in `CPRMVMETHODS_KG` (fails on `alef-regelspraak` and `regalgo`).
- [ ] **Step 2: Correct, regenerate, run the API, generator and vocabulary checks.** Expected: 198 passed, 13 xfailed; `test.sh` exits 0.
**Found while doing it (9 December 2026):** the test found two more acknowledged methods without a definition, `cprmv-serve:core-markdown` and `cprmv-serve:core-python` (folders with a README only); both get a minimal definition like `core-yaml` (SerialisationMethod). `regalgo` is FormalisationMethod, as in the `formalisationmethods` list it is in. The `owl:imports` list at the top of `cprmvmethods.ttl` names folders (`alef-regelspraak`, `core.json`, …), not method nodes, and is left as it is. No Python class loads for the new definitions. API: 198 passed, 13 xfailed (more rdflib deprecation warnings, of the same kinds, as the catalog grew).

- [ ] **Step 3: Stage, hand over, commit after approval:** `fix(methods): every acknowledged method has a definition (#76)`

### Task 1: The areas

**Files:**
- Modify: every `rdf/0.4.4/methods/*/method.ttl` with a method node in `cprmvmethods` (`dct:spatial`, as in the design's table; the `dct` prefix where missing)
- Modify: `rdf/0.4.4/cprmvmethods.ttl` (the API terms `cprmv-serve:instance`, `selectsArea`, `selectsMethod`, `excludesMethod`, `supports`, each with label and definition)
- Modify: `rdf/0.4.4/cprmv.shacl.ttl` (`RuleMethodShape`: `dct:spatial`, `sh:nodeKind sh:IRI`)
- Modify: `rdf/0.4.4/test.ttl` (one method with an area), `testinvalid.ttl` (one with a literal area), `test.sh` (the new count)
- Modify: `serve_api/src/serve.py` (`get_method_config` does not copy `dct:spatial`)
- Create: `serve_api/test/unit/test_method_areas.py`
- Regenerate: `serve_api/data/`

- [ ] **Step 1: The failing tests:** every acknowledged method states `dct:spatial`, each an IRI of the three kinds in the design; the table (NLD / EUR / FRA / Earth sets) as data; `repository-overheid-nl-bwb` has NLD only after loading (the copy).
- [ ] **Step 2: Add the areas and the terms, regenerate, run all checks.** Expected: the new tests pass; `test.sh` exits 0 with testinvalid's count raised by one.
**Found while doing it (9 December 2026):**
- `repository-overheid-nl` (the module) is itself in the acknowledged `rulemethods` list; it gets NLD (added to the design's table).
- `dct:spatial` is described in `cprmv.ttl` (label, definition, `rdfs:range dct:Location`) so the specification can document it: the first property CPRMV reuses from another vocabulary. **No `rdfs:domain`**: under `test.sh`'s inference it made every node with an area a `cprmv:RuleMethod` (the module, `frbr-sru`, `git`), which then failed `RuleMethodShape` (the trap of #72).
- The generator took a range only from an `owl:ObjectProperty` with a domain. Now a property only a shape names takes its `rdfs:range` too (`add_declared_ranges`, one helper for both). Side effect: `hasMethod` of `OrganisationCatalog` and `ServiceCatalog` now shows its range `RuleMethod` and `1..*` (was empty and `1..1`), with an arrow in their diagrams: what the shapes and the vocabulary say.
- The specification is rebuilt in this commit, as in Task 0, so each commit passes the `spec` check.

- [ ] **Step 3: Stage, hand over, commit after approval:** `feat(methods): where each method is applicable, as dct:spatial (#76)`

### Task 2: The generated data is checked

**Files:**
- Create: `scripts/check-method-data.py` (uses `data_matches_vocabulary` of `scripts/bump-vocabulary.py`; names the version from `serve_api/pyproject.toml`; exits 1 with "run `make -B methods`" on a difference)
- Create: `scripts/test/test_check_method_data.py`
- Modify: `.github/workflows/ci.yml` (a step in `test`)

- [ ] **Step 1: The failing tests:** passes on the checkout; fails on a copy with one changed line in `cprmvmethods.ttl`.
- [ ] **Step 2: Write it, add the step, run the scripts tests** (and zizmor's check of the workflow, as CI runs it).
**Found while doing it (9 December 2026):** the check failed on the first run: `serve_api/data/cprmv.ttl` still had the `rdfs:domain` of `dct:spatial` that Task 1 removed from `rdf/0.4.4/cprmv.ttl` after its last `make -B methods`. Regenerated in this commit. The check also compares the XSL files (all of `built_data`), not only the two Turtle files `bump-vocabulary.py` checks. `README.md` and `METHODS.md` now say `make -B methods` and that `serve_api/data/` is not edited by hand. zizmor is not installed locally; its CI job checks the workflow.

- [ ] **Step 3: Stage, hand over, commit after approval:** `ci: check serve_api/data is what rdf/ defines (#76)`

### Task 3: The instance overlay

**Files:**
- Create: `serve_api/src/utils/instance.py`
  - `read_overlay(kg, folder)`: parses every `*.ttl` of the folder into a graph; for each (subject, property) in it removes the catalog's values; adds the overlay
  - `supported_methods(kg) -> set | None`: `None` without selection; otherwise by area and name, less exclusions, plus the instance's own methods, plus the registers the supported publication methods state (repeated until nothing is added)
- Modify: `serve_api/src/serve.py`: read `CPRMV_CONFIG_DIR` after the catalog; `load_methods` loads only supported methods; add `cprmv-serve:instance cprmv-serve:supports` per loaded method; `detect_cprmv_serve_reference_method_and_transform` skips methods not loaded
- Create: `serve_api/test/fixtures/instance/{nl-only,replace,own-method}/*.ttl`, `serve_api/test/unit/test_instance.py`

- [ ] **Step 1: The failing tests:**
  - replacing: `roo`'s `core-api:api-base-url` replaced, its other properties and other methods unchanged;
  - selecting: NLD only loads no `fmx4`/`elifmx4`; `selectsMethod fmx4` adds it; `excludesMethod` wins; no selection supports all;
  - dependencies: `selectsMethod dso` alone loads `dso-service-register` and `roo`;
  - an own method is loaded and listed;
  - with NLD only, `/ref` and `/rules` for an EU reference answer as for an unknown one, no exception;
  - `/methods` carries `supports` for exactly the loaded methods.
  The overlay is applied in the tests by a fixture that re-runs the start-up on a fresh graph (no module reload), so the other tests keep the catalog.
- [ ] **Step 2: Implement, run all checks.** Expected: existing tests unchanged, the new ones pass, coverage ≥ 90% for `instance.py` and `serve.py`.
**Found while doing it (9 December 2026):**
- Start-up is one function, `configure(config_dir)`: it loads the catalog, applies the overlay, loads the supported methods and states `supports`. The module calls it with `CPRMV_CONFIG_DIR`; the tests call it with an overlay and again without one afterwards. The two module-level loads of the catalog are gone into it (nothing between them and `load_methods` used the graph at import).
- Selecting an area dropped the API's `core-*` methods (no area); they are now always supported unless excluded by name (design updated).
- The dependency links are `cprmv-serve:utilizes` and `rdf:type` to another method: selecting NLD first dropped the worldwide `dmn13` that the Dutch `iou-operaton` and `operaton.open-regels.nl` are built on (found in review). A needed method that is excluded is still supported, with a warning; so excluding `bwb` alongside NLD keeps it, as `repository-overheid-nl-bwb` is a `bwb`.
- An unsupported method's reference or rule set id gets the answer an unknown one gets (`{"error": "not a valid or supported reference..."}`, and the rules endpoint's "No supported publication repository …"), not a 500.
- The overlays are written in `tmp_path` by the tests rather than kept as fixture files: each is one or two lines.
- `instance.py` 100% branch coverage, `serve.py` 96%. API: 216 passed (202 + 14), 13 xfailed. The tests were written after the code in this task, so they were not seen failing first.
- `README.md` has a section "Configure an instance".

- [ ] **Step 3: Stage, hand over, commit after approval:** `feat(api): an instance overlay selects and configures methods (#76)`

### Task 4: The specification

**Files:**
- Modify: `html/shaclgen.py` (a method's area: "applicable in: <label or IRI>"), `html/test/test_shaclgen.py`
- Modify: `html/ch01.md` (a paragraph on the levels: national, regional, worldwide as `dct:spatial`; local as an instance's choice)
- Regenerate: `html/`, then `sh scripts/build-spec.sh`

- [x] **Step 1: The failing generator test**, then the generator change; regenerate; build in the container.

Found while doing it:
- The area is shown with a name for the four areas in use (`AREA_NAMES` in `shaclgen.py`: the Netherlands, France, the European Union, worldwide), as a link to its IRI; another area is shown as its IRI.
- 21 of the 32 methods with an area show it: the other 11 (catala, openfisca, flint, regelspraak, regelrecht, jas, regalgo, cprmvapi, frbr-sru, git, repository-overheid-nl) are in no method module, and the specification has no section for such a method; it names them only as IRIs in the acknowledged lists. Not changed here.
- [ ] **Step 2: Stage, hand over, commit after approval:** `feat(spec): where methods are applicable (#76)`

### Task 5: The pull request

- [ ] Push the branch (ask first), open the pull request to `acc`: "Closes #76", the areas table, the review focus, how an instance uses an overlay (an example), what is not in this branch. No attribution. Never merge it.
