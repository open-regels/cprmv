# Soft-typed RuleMethods, Echelons as concepts — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In 0.4.4 the kinds of RuleMethod are values of `cprmv:methodKind` (SKOS concepts in `cprmv:MethodKinds`), the echelons are SKOS concepts in `cprmv:Echelons` and `cprmv:Echelon` is gone, the echelons per kind are data on the kind, and the API reads kinds from `cprmv:methodKind` while keeping its Python classes.

**Architecture:** First the vocabulary, the shapes and the method definitions, checked by hand with `pyshacl` (`rdf/0.4.4/test.sh`). Then the API: regenerated data, a small helper for kinds, the two places that read `rdf:type` for a kind, and tests. Then the specification generator and the rebuilt specification.

**Tech Stack:** Turtle, SHACL (pyshacl, by hand), Python 3.14 (FastAPI, rdflib), pytest, the ReSpec container build.

**Spec:** `docs/superpowers/specs/2026-12-07-soft-typing-design.md` · **Issue:** #69 · **Branch:** `feat/soft-typing`, on #29's `feat/test-foundation` at `4dda7f2` until #29 is merged; then rebased onto `acc` (`git rebase --onto origin/acc origin/feat/test-foundation`)

## Global Constraints

- Frozen, never edited: `rdf/0.4.0` to `rdf/0.4.3`, `html/public/0.4.*` except `0.4.4`, `serve_api/respec/0.4.*` except `0.4.4`, `serve_api/data/0.4.3/`.
- The kinds keep their IRIs (`cprmv:AnalysisMethod` …), labels and definitions; the echelons too (`cprmv:NaturalEchelon` …).
- Property names: `cprmv:methodKind`; `cprmv:refinesFrom` and `cprmv:refinesTowards` keep theirs.
- The Python class hierarchy in `serve_api/methods/` is not changed.
- No new dependency (no `pyshacl` in the API's requirements).
- Tests follow #29: unit tests in `serve_api/test/unit/`, no network (the recorded sources), the 13 strict xfails of #64 and #67 untouched.
- The pull request goes to `acc` only after #29 is merged.
- No `CHANGELOG.md` entry.
- Every commit needs the owner's approval first: stage, report, hand over the check and its expected result, and wait. No attribution lines. Never bypass a hook. No worktree; the branch in the main checkout.

**The checks** (from the repository root):

- API, as CI runs it: `cd serve_api && pytest --cov=src --cov=methods --cov-branch --cov-report=term --cov-report=json:coverage.json` (167 passed, 13 xfailed at `4dda7f2`), then from the root `python scripts/check-coverage.py serve_api/coverage.json serve_api/coverage-ratchet.json` (every file ≥ 90% branch coverage; the ratchet is empty and stays so)
- generator: `python -m pytest html/test -q` (41 passed at `4dda7f2`)
- scripts: `python -m pytest scripts/test -q`
- vocabulary, by hand: `cd rdf/0.4.4 && sh test.sh` (needs `pip install pyshacl`)
- specification: `sh scripts/build-spec.sh`, then `git status` shows only intended changes

## Review Focus

1. The echelons per kind after the move equal those in the shapes on `acc`, including the ones the registers and ReferenceMethod got through PublicationMethod. Task 1, Task 2 (table test).
2. `regelrecht` keeps both kinds. Task 1.
3. `PublicationMethod.__init__` still finds the service register for `dso` (`dso-service-register`) and the organisation register for `dso_service_register` (`roo`). Task 2.
4. `/0.4.3/methods/bwb` still answers in the subclass form; `/0.4.4/methods/bwb` with `cprmv:methodKind`. Task 2.
5. The SPARQL constraint: a method refining an echelon its kind does not allow is reported; SerialisationMethod (no echelons stated) is not limited. Task 1.
6. A method that gets its kind only through other method nodes (`repository-overheid-nl-bwb` → `frbr-sru` → `core-web`) still has it. Task 2.

---

### Task 0: The broken core-web links

**Files:**
- Modify: `rdf/0.4.4/methods/core.api/method.ttl`, `rdf/0.4.4/methods/core.rdf/method.ttl` (`a cprmv:core-web` → `a cprmv-serve:core-web`)
- Regenerate: `serve_api/data/cprmvmethods.ttl` (`cd serve_api && make methods`); `html/*.md`, `html/puml/*.puml` (`cd html && python shaclgen.py`)
- Create: `serve_api/test/unit/test_method_chain.py`

- [ ] **Step 1: The failing test**

```python
def test_no_core_method_is_named_in_the_cprmv_namespace(): ...
    # no subject or object in CPRMVMETHODS_KG starts with str(CPRMV) + "core-"
def test_core_api_and_core_rdf_are_core_web_methods(): ...
    # (CPRMVSERVE["core-api"], RDF.type, CPRMVSERVE["core-web"]) and the same for core-rdf, in CPRMVMETHODS_KG
```

- [ ] **Step 2: Correct the two files, regenerate, run the API and generator checks.** Expected: all green, 167 + 2 passed, 13 xfailed; the generator's diff shows core-api and core-rdf under core-web.

- [ ] **Step 3: Stage, hand over, commit after approval**

```
fix(methods): core-api and core-rdf are core-web methods in the cprmv-serve namespace (#69)
```

---

### Task 1: The vocabulary, the shapes and the method definitions

**Files:**
- Modify: `rdf/0.4.4/cprmv.ttl`, `rdf/0.4.4/cprmv.shacl.ttl`, `rdf/0.4.4/test.ttl`, `rdf/0.4.4/test.sh`, the stored API outputs `rdf/0.4.4/test{bwb,cvdr,dmn,fmx4}.ttl`, `rdf/0.4.4/methods/all.ttl`
- Create: `rdf/0.4.4/testinvalid.ttl`
- Modify: every `rdf/0.4.4/methods/*/method.ttl` that states a kind (by a one-off script in the scratchpad, not committed)

- [ ] **Step 1: Record the echelons per kind as they are now**

From `rdf/0.4.4/cprmv.shacl.ttl` on `acc`, write the table (kind → refinesFrom, refinesTowards), with PublicationMethod's echelons noted as inherited by OrganisationRegister, ServiceRegister and ReferenceMethod, and SerialisationMethod as "no limit". It goes into the test of Task 2 and into the pull request.

- [ ] **Step 2: `cprmv.ttl`**

- Add the schemes `cprmv:MethodKinds` and `cprmv:Echelons`, and `cprmv:methodKind` (spec, "The vocabulary").
- The eleven kinds: `a owl:Class` → `a skos:Concept ; skos:inScheme cprmv:MethodKinds`; `rdfs:subClassOf cprmv:RuleMethod` → `skos:topConceptOf cprmv:MethodKinds`; `rdfs:subClassOf cprmv:PublicationMethod` → `skos:broader cprmv:PublicationMethod`. Add `refinesFrom` / `refinesTowards` from the table of Step 1, on the kind where the shape stated them (not repeated on the registers and ReferenceMethod).
- The six echelons: `a owl:Class` → `a skos:Concept ; skos:inScheme cprmv:Echelons ; skos:topConceptOf cprmv:Echelons`; drop `rdfs:subClassOf cprmv:Echelon`.
- Remove `cprmv:Echelon`.
- `refinesFrom` / `refinesTowards`: domain `owl:unionOf (cprmv:RuleMethod skos:Concept)`, range `skos:Concept`; definitions say what they mean on a kind and on a method.
- Leave `rdfs:subClassOf` of `Rule` / `RuleSet` subclasses alone.

- [ ] **Step 3: `cprmv.shacl.ttl`**

- Remove `AnalysisMethodShape` … `PublicationMethodShape`, `ReferenceMethodShape`; `EchelonShape` targets the echelon concepts instead of the class.
- `OrganisationCatalogShape` / `ServiceCatalogShape`: `hasMethod` has the register's `cprmv:methodKind`, not its class.
- `RuleMethodShape`: `cprmv:methodKind` (`sh:minCount 1`, each value `sh:node` a shape requiring `skos:inScheme cprmv:MethodKinds`); `refinesFrom` / `refinesTowards` each value in `cprmv:Echelons`; the `sh:sparql` constraint of the spec. Sketch:

```sparql
SELECT $this ?path ?value WHERE {
  VALUES ?path { cprmv:refinesFrom cprmv:refinesTowards }
  $this ?path ?value .
  $this cprmv:methodKind/skos:broader* ?k .
  ?k ?path [] .                                  # some kind of it states echelons for ?path
  FILTER NOT EXISTS {
    $this cprmv:methodKind/skos:broader* ?k2 .
    ?k2 ?path ?value .                           # none of them allows ?value
  }
}
```

  with `sh:prefixes` declaring `cprmv` and `skos` (an `owl:Ontology` node with `sh:declare`).
- `MethodKindShape` (spec, "The shapes").

- [ ] **Step 4: Rewrite the method definitions**

A one-off Python script in the scratchpad, run from the repository root, over `rdf/0.4.4/methods/*/method.ttl`: replaces each `a cprmv:<Kind>` (Kind one of the eleven), as a whole line or within a `;`-list, by `a cprmv:RuleMethod;` plus `cprmv:methodKind cprmv:<Kind>;`, adding `a cprmv:RuleMethod` once per method. Text replacement, not re-serialisation, so formatting and comments stay. It prints a count per kind; expected 26 in `methods/*/method.ttl` (`regelrecht` two), 23 in `methods/all.ttl`.

Then `rdf/0.4.4/test.ttl` the same way, plus conforming refines examples; the invalid cases in a new `testinvalid.ttl` (spec, "Checking it"). The stored API outputs: the kinds of the method node from `rdf:type` to `cprmv:methodKind`. `test.sh`: `cprmv.ttl` as a data file too, and a run of `testinvalid.ttl`.

- [ ] **Step 5: Check**

- `git grep -nE "a cprmv:(Analysis|Formalisation|Serialisation|Codification|Execution|Explanation|Test|Publication|Reference)Method\b|a cprmv:(Organisation|Service)Register\b|cprmv:Echelon\b" -- rdf/0.4.4`: nothing.
- Every file parses: `python -c "import rdflib,glob; [rdflib.Graph().parse(f) for f in glob.glob('rdf/0.4.4/**/*.ttl', recursive=True)]"`.
- Hand over: `cd rdf/0.4.4 && sh test.sh`. Expected: `testinvalid.ttl` does not conform, each of its 4 nodes reported; the method definitions conform; the other files report exactly the old `hasPart` results (6, 1, 1, 1, 59), nothing else.

- [ ] **Step 6: Stage, hand over, commit after approval**

```
feat(vocabulary): soft-typed RuleMethods, echelons as concepts (#69)
```

---

### Task 2: The API

**Files:**
- Regenerate: `serve_api/data/cprmv.ttl`, `serve_api/data/cprmvmethods.ttl` (`cd serve_api && make methods`, after emptying the two as the Makefile appends)
- Create: `serve_api/src/utils/method_kinds.py`, `serve_api/test/unit/test_method_kinds.py`
- Modify: `serve_api/methods/PublicationMethod.py`, `serve_api/src/serve.py`
- Not touched: `serve_api/test/cprmvmethods.test.ttl` (no test reads it); #29's `test_serve_methods.py::test_one_method_of_a_frozen_version` and the e2e `/0.4.3/methods/bwb` test (frozen 0.4.3 data)

**Interfaces:**
- `method_kinds(kg: Graph, method: URIRef) -> set[URIRef]`: the `cprmv:methodKind` values of `method` and of the method nodes it is `rdf:type` of, transitively (`dso` → `core-api` → `core-web`), and every kind above them along `skos:broader`; cycle-safe.
- `has_method_kind(kg: Graph, method: URIRef, kind: URIRef) -> bool`.
- `unmatched_method_kinds(kg: Graph, methods: dict[str, object]) -> list[str]`: for each loaded Python instance whose class derives from `PublicationMethod`, `ReferenceMethod`, `SerialisationMethod`, `OrganisationRegister` or `ServiceRegister`, a message when its `config` node lacks the matching kind.

- [ ] **Step 1: Write the failing tests**

`serve_api/test/unit/test_method_kinds.py`:

```python
def test_every_rule_method_has_a_kind_in_the_scheme(): ...
    # each (m, RDF.type, CPRMV.RuleMethod) in CPRMVMETHODS_KG: >= 1 cprmv:methodKind, each skos:inScheme cprmv:MethodKinds
def test_every_method_with_a_python_class_has_a_kind(): ...
    # for every instance in app.cprmvmethods: method_kinds(kg, instance.config) is not empty
    # dso, iou-norms and norms-backend... through core-api -> core-web, corrected in Task 0
def test_no_method_is_typed_with_a_kind(): ...
    # no (s, RDF.type, k) with k in cprmv:MethodKinds
def test_the_echelons_per_kind_are_those_of_the_shapes_before(): ...
    # TABLE from Task 1 Step 1; compare refinesFrom/refinesTowards per kind, inherited ones via method_kinds
def test_every_echelon_is_in_the_scheme(): ...
    # objects of refinesFrom/refinesTowards are skos:inScheme cprmv:Echelons; cprmv:Echelon does not occur
def test_regelrecht_has_two_kinds(): ...
def test_method_kinds_follow_broader(): ...
    # roo -> {OrganisationRegister, PublicationMethod}; elinl -> {ReferenceMethod, PublicationMethod}
def test_method_kinds_follow_the_method_chain(): ...
    # repository-overheid-nl-bwb (a frbr-sru, a core-web) -> PublicationMethod; a small graph with a cycle terminates
def test_publication_methods_find_their_register(): ...
    # app.cprmvmethods["dso"].service_register == CPRMVMETHODS["dso-service-register"];
    # app.cprmvmethods["dso_service_register"].organisation_register == CPRMVMETHODS.roo
def test_the_start_up_check_is_quiet_for_the_shipped_methods(): ...
    # unmatched_method_kinds(kg, app.cprmvmethods) == []
def test_the_start_up_check_reports_a_class_without_its_kind(): ...
    # a small graph and a stub PublicationMethod instance whose config has no kind -> one message naming it
def test_a_published_rule_set_carries_the_kind_of_its_method(today): ...
    # /rules/BWBR0015703 in turtle (recorded source): its cprmv:hasMethod node has cprmv:methodKind cprmv:AnalysisMethod
def test_the_current_method_iri_shows_the_kind(): ...
    # GET /{VERSION}/methods/bwb?format=ttl contains "methodKind"
def test_a_frozen_method_iri_keeps_the_subclass_form(): ...
    # GET /0.4.3/methods/bwb?format=ttl contains "AnalysisMethod" and no "methodKind"
```

Check which methods utilise `roo` / `dso-service-register` (`cprmv-serve:utilizes` in `rdf/0.4.4/methods/*/method.ttl`) and use those ids.

Run: `cd serve_api && pytest -q test/unit/test_method_kinds.py`. Expected: fails (import error, then the data still in the subclass form).

- [ ] **Step 2: Regenerate the data and the fixture**

`make methods` (see Files). `git diff --stat serve_api/data`: only `cprmv.ttl` and `cprmvmethods.ttl`; `data/0.4.3/` untouched.

- [ ] **Step 3: The helper and `PublicationMethod.py`**

`src/utils/method_kinds.py` as in Interfaces (`SKOS` from `rdflib.namespace`). In `PublicationMethod.__init__` replace the two `(reg, RDF.type, CPRMV.…)` tests by `has_method_kind(cprmvMethods, reg, CPRMV.ServiceRegister)` and `… CPRMV.OrganisationRegister`. Import as the other modules import from `utils.constants`.

- [ ] **Step 4: `serve.py`**

- Publishing a RuleSet (`for method in set(out.objects(None, CPRMV.hasMethod))`): copy `CPRMV.methodKind` with `RDF.type` and `CPRMV.id`; update the comment (the kind is now `cprmv:methodKind`, not a subtype).
- After `app.cprmvmethods = load_methods()`: print each message of `unmatched_method_kinds(...)`. Not fatal. Map in `method_kinds.py`: `PublicationMethod` → `CPRMV.PublicationMethod`, `ReferenceMethod` → `CPRMV.ReferenceMethod`, `SerialisationMethod` → `CPRMV.SerialisationMethod`, `OrganisationRegister` → `CPRMV.OrganisationRegister`, `ServiceRegister` → `CPRMV.ServiceRegister`, matched on the names in the instance's class MRO (the method modules import their bases as top-level modules, so compare names, not class objects).
- `get_method_config` copies non-`cprmv` predicates of a method's `rdf:type` parents onto it. With the kinds no longer `rdf:type`, their `skos:` labels are no longer copied onto methods. Nothing in the API reads them (`git grep -n "skos\|prefLabel" serve_api/src serve_api/methods`); note the difference in the output of `/methods/…` in the pull request.

- [ ] **Step 5: Run the checks**

The API check of the Global Constraints. Expected: 169 (after Task 0) + the new tests passed, 13 xfailed; the coverage floor met, `method_kinds.py` included. Read the start-up log: the start-up check reports nothing.

`git grep -nE "(Analysis|Formalisation|Serialisation|Codification|Execution|Explanation|Test|Publication|Reference)Method|(Organisation|Service)Register" -- serve_api/src serve_api/methods`: every hit is a Python class name, a comment, a value-list name or a `has_method_kind` call. List any other.

**Found while doing it (7 December 2026):**
- `operaton` said `a cprmv-serve:core.web` (a dot for the hyphen): a third broken link of the kind Task 0 corrected, found by the start-up check. Corrected here; `test_method_chain.py` now checks every link to a method node.
- A published RuleSet's method gets `stated_method_kinds`: the kinds it states, or else those of its nearest method nodes. Copying all of `method_kinds` would make `bwb` (a core-xml) a SerialisationMethod too.
- `/{version}/methods/{name}` answers with a method that is `a <name>`, not with `<name>` itself (`kg.value(predicate=RDF.type, object=iri)`): `/0.4.4/methods/bwb` shows `repository-overheid-nl-bwb`. Existing behaviour, pinned by #29's tests; the route tests planned in Step 1 are dropped. `serve_api/data/0.4.3/` is unchanged, so frozen IRIs answer as before.

- [ ] **Step 6: Stage, hand over, commit after approval**

```
feat(api): read RuleMethod kinds from cprmv:methodKind (#69)
```

---

### Task 3: The specification

**Files:**
- Modify: `html/shaclgen.py`, `html/test/test_shaclgen.py`, `html/test/test_shaclgen_output.py`, `html/ch01.md`
- Regenerate: `html/ch03.md`, `html/methods.md`, `html/modules.md`, `html/api.md`, `html/puml/*.puml`, the built 0.4.4 specification (`scripts/build-spec.sh`)
- Delete: diagrams no longer written (`html/puml/class.*Echelon.puml`, `class.<Kind>.puml` and their images in `html/media/`)

- [ ] **Step 1: Write the failing tests**

In `html/test/test_shaclgen.py`, on a small graph as the existing tests do:

```python
def test_a_concept_scheme_is_rendered_with_its_concepts(): ...
    # section per scheme; a row per concept with label, definition, broader
def test_method_kinds_show_their_echelons(): ...
    # refinesFrom / refinesTowards columns
def test_a_method_is_documented_with_its_kinds(): ...
    # read_methods: parents from cprmv:methodKind, not rdf:type cprmv:<Kind>
def test_kinds_and_echelons_are_not_class_sections(): ...
```

In `html/test/test_shaclgen_output.py`: `echelons-and-methods.puml` has an arrow `AnalysisMethod --> NaturalEchelon : refinesFrom` (or as the renderer names it).

Run: `python -m pytest html/test -q`. Expected: the new tests fail.

- [ ] **Step 2: `shaclgen.py`**

- Read concept schemes (`skos:ConceptScheme`) and their concepts (`skos:inScheme`) beside the classes; render each scheme after the classes in `ch03.md`.
- `read_methods`: a method's parents are `cprmv:RuleMethod` and its `cprmv:methodKind` values; `cprmvmethods:module` and the `cprmv-serve:core-*` parents as now.
- `echelons-and-methods.puml`: kinds and echelons as objects, `skos:broader` and refinesFrom / refinesTowards as arrows. `DRAWN_ONLY_FROM` for the two properties is kept for the class diagrams.
- Update the header comment.

- [ ] **Step 3: Regenerate and read the diff**

`cd html && python shaclgen.py`; delete what it no longer writes. Read `git diff -- html/ch03.md html/methods.md`: the kinds and echelons as concept tables, `RuleMethod` with `methodKind`, methods with their kind. Run `python -m pytest html/test -q`: green.

- [ ] **Step 4: `ch01.md`**

"Echelons and Instruments": echelons are concepts in `cprmv:Echelons`; kinds of method in `cprmv:MethodKinds`, given by `cprmv:methodKind`. The figure `echelons-and-methods-explain.png` is a hand-made picture: unchanged, unless its caption says "class".

- [ ] **Step 5: Build the specification**

Hand over: `sh scripts/build-spec.sh`. Expected: exit 0; `git status` shows `html/public/0.4.4/…` and `serve_api/respec/0.4.4/…` changed, no frozen version. Commit the result with the generator change.

**Found while doing it (7 December 2026):**
- The generator writes diagrams but never deletes them: the 18 `class.*.puml` of the kinds, the echelons and `Echelon` are removed by hand; `html/build.sh` removes their images itself.
- The generated `echelons-and-methods` diagram is not shown in the specification (`ch01.md` shows the hand-made `echelons-and-methods-explain.png`); it is kept, drawn from the concepts.
- `ch01.md` did not call the echelons or the kinds classes; one paragraph after the figure says how the vocabulary records them now.
- The build's ReSpec warnings: the same 75 empty links as CI's build of `4dda7f2`; three of its warnings are gone (two missing images, the `core-web` link of Task 0). LaTeX warnings 292 → 229.

- [ ] **Step 6: Stage, hand over, commit after approval**

```
feat(spec): method kinds and echelons as concept schemes (#69)
```

---

### Task 4: The pull request

- [ ] All checks of the Global Constraints, run by the owner; `test.sh` by hand.
- [ ] Push `feat/soft-typing` to `origin` (asked first) and open a pull request against `acc`: "Closes #69", the table of Task 1 Step 1, the Review Focus, the difference in `/methods/…` output (Task 2 Step 4), no attribution.
- [ ] Never merge it; the owner does, on GitHub.

### Task 5: The review of #73

The changes and why are in the design, "Changed after review". Steps:

- [x] `cprmv.shacl.ttl`: drop the SPARQL constraint, `cprmv:shapes` and the `owl`
  prefix; drop `sh:targetNode` from `MethodKindShape`; check broader kinds through
  `[ sh:oneOrMorePath skos:broader ]` and `MethodKindConceptShape`.
- [x] `method_kinds.py`: `named_method_kinds` and `describe_method_kinds` replace
  `stated_method_kinds`; `serve.py` publishes the named kinds with their description.
- [x] The stored API outputs gain the description of the kinds they name.
- [x] `testinvalid.ttl` loses the not-allowed echelon; `test.sh` checks the counts
  (6, 5, 0, 1, 1, 1, 59).
- [x] `shaclgen.py`: the concept diagram's aliases from the IRI; a scheme without a
  definition raises.
- [x] `ch01.md`: the echelons of a kind are information, not a constraint.
- [ ] Rebuild the specification in the container; API and generator tests.
- [ ] Commit `fix: core SHACL only, self-contained API output, every kind named (#69)`
  after approval; push; answer the review comments.
