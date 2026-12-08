# CPRMV 0.4.4: soft-typed RuleMethods, Echelons as concepts

Status: draft for review, with the decisions of 7 December 2026. Issue #69.

## Intent

From `ROADMAP.md`, 0.4.4:

- CPRMV: "To simplify the vocabulary and make it more flexible, the Echelons and
  RuleMethods will become soft typed using a type property."
- CPRMV API: "While the CPRMV-API will soft type RuleMethods, in the CPRMV API
  different types of RuleMethods will keep their own class implementation."

So the kinds of RuleMethod stop being OWL subclasses and become values of a
property, `cprmv:methodKind`. The kinds of Echelon stop being classes too: they
become SKOS concepts, and the `cprmv:Echelon` class goes. What each kind of method
refines from and towards is kept. The API keeps its Python class per kind; only how
it reads the RDF changes. Everything here is in `rdf/0.4.4/`; 0.4.3 and earlier stay
as published.

## Decided (7 December 2026)

- **Method kinds are SKOS concepts with the IRIs they have now.**
  `cprmv:AnalysisMethod` stays `cprmv:AnalysisMethod`, but is a `skos:Concept` in
  the scheme `cprmv:MethodKinds` instead of an `owl:Class`. The hierarchy of kinds
  is `skos:broader`.
- **The property is `cprmv:methodKind`**, after an earlier suggestion by Marco
  Brattinga: the kinds in the `cprmv` namespace are general, the methods in the
  `cprmvmethods` namespace are the concrete ones.
- **Echelons are only concepts.** `cprmv:NaturalEchelon` etc. become `skos:Concept`s
  in the scheme `cprmv:Echelons`. `cprmv:Echelon` (the class) and its shape go, so
  there is no type property for echelons. The scheme is the control over which
  echelons may be referred to: `refinesFrom` / `refinesTowards` only accept
  concepts in it. Which echelons there are is expected to change; adding one is
  adding a concept to the scheme.
- **refinesFrom and refinesTowards are stated on the method kind**, as data, and
  one SHACL shape checks a method against its kind.
- **The two broken links are corrected here.** Every `core-*` method belongs to
  the `cprmv-serve` namespace, so `cprmv-serve:core-api` and `cprmv-serve:core-rdf`
  become `a cprmv-serve:core-web` (they said `a cprmv:core-web`). Through the chain
  the API then copies core-web's one non-`cprmv` property, its
  `cprmvmethods:hasMethods` list, onto `core-api`, `dso`, `roo`, `iou-norms` and
  `norms-backend…`, and they reach the PublicationMethod kind. A test pins that no
  `core-*` name is used in the `cprmv` namespace.
- **No compatibility with the subclass form under 0.4.4 IRIs.** 0.4.4 is
  unreleased, so no published data uses it.

## Now (measured on `acc` at `61817f0`; the tests on #29's `feat/test-foundation` at `4dda7f2`)

- `rdf/0.4.4/cprmv.ttl`: eleven subclasses of `cprmv:RuleMethod`: AnalysisMethod,
  FormalisationMethod, SerialisationMethod, CodificationMethod, ExecutionMethod,
  ExplanationMethod, TestMethod, PublicationMethod; under PublicationMethod
  OrganisationRegister, ServiceRegister and ReferenceMethod. Six subclasses of
  `cprmv:Echelon`: Natural, Semantic, Ontologic, Logic, Operable, Support.
  `cprmv:refinesFrom` and `cprmv:refinesTowards` have domain `cprmv:RuleMethod` and
  range `cprmv:Echelon`.
- `rdf/0.4.4/cprmv.shacl.ttl`: one shape per kind of method
  (`sh:targetClass cprmv:AnalysisMethod`, …) holding the echelons the kind may
  refine from and towards. **This is the only place that information exists.**
  No method definition states `refinesFrom` or `refinesTowards`.
  SerialisationMethod, OrganisationRegister, ServiceRegister and ReferenceMethod
  have no echelons of their own: the registers and ReferenceMethod get
  PublicationMethod's through `rdfs:subClassOf` (`pyshacl -i both`),
  SerialisationMethod is limited only to `cprmv:Echelon`.
- `rdf/0.4.4/methods/*/method.ttl`: 26 statements of a kind, as
  `a cprmv:AnalysisMethod` etc. (5 Analysis, 6 Formalisation, 4 Serialisation,
  2 Execution, 1 Publication, 4 Reference, 3 OrganisationRegister,
  1 ServiceRegister). One method has two kinds: `regelrecht` is both
  FormalisationMethod and ExecutionMethod. `rdf/0.4.4/methods/all.ttl`, an older
  concatenation of method definitions, has 23 more; nothing reads it and it does
  not parse (a missing prefix), before and after this change.
- `rdf/0.4.4/test.sh` passes `cprmv.ttl` only as the ontology (`-e`). pyshacl
  mixes in its axioms, not its other triples. It already reports results that are
  not about kinds: `cprmv:id` checked on the list node of `hasPart` (6 in
  `test.ttl`, 1 each in `testbwb`, `testcvdr`, `testdmn`, 59 in `testfmx4`).
- `testbwb.ttl`, `testcvdr.ttl`, `testdmn.ttl`, `testfmx4.ttl` are stored API
  outputs; their method node has the kinds as `rdf:type`.
- `OrganisationCatalogShape` and `ServiceCatalogShape` require the catalog's
  `hasMethod` to have class `cprmv:OrganisationRegister` / `ServiceRegister`.
- **A method also gets its kind from other method nodes.** Besides a kind, a
  method node can be `a` another method node (`cprmvmethods:dso a
  cprmv-serve:core-api`, `cprmv-serve:core-api a … core-web`,
  `cprmv-serve:core-web a cprmv:PublicationMethod`). `get_method_config` in
  `serve.py` walks this chain to copy configuration; it also makes `dso` a
  PublicationMethod. Eleven method nodes state no kind of their own and depend on
  this chain: `dso`, `frbr-sru`, `git`, `iou-norms`, `iou-operaton`,
  `operaton.open-regels.nl`, `norms-backend.linkeddata.open-regels.nl`,
  `repository-overheid-nl-bwb`, `repository-overheid-nl-cvdr`, `core-sparql`,
  `core-rdf`.
- **Two links of that chain are broken.** `cprmv-serve:core-api a cprmv:core-web`
  and `cprmv-serve:core-rdf a cprmv:core-web` name `core-web` in the `cprmv`
  namespace, where it does not exist; it is `cprmv-serve:core-web`. So `dso`,
  `iou-norms` and `norms-backend…` reach no kind today, and core-web's
  configuration is not copied onto them.
- `rdf/0.4.4/test.ttl`: an example per kind (`ex:myAnalysisMethod a
  cprmv:AnalysisMethod`, …). `rdf/0.4.4/test.sh` validates the examples and the
  method definitions with `pyshacl`, by hand; CI does not run it.
- `html/shaclgen.py` builds `html/ch03.md`, `methods.md`, `modules.md`, `api.md`
  and the diagrams from `cprmv.ttl`, `cprmv.shacl.ttl` and the method definitions:
  classes by `rdfs:subClassOf`, properties by `sh:targetClass`, a method's parents
  by its `rdf:type`. `echelons-and-methods.puml` draws `*Echelon` and `*Method`.
  `html/test/` checks that the committed output is what the generator makes.
- The API (`serve_api`):
  - loads `cprmv.ttl`, `cprmvmethods.ttl` and every `method.ttl` into
    `CPRMVMETHODS_KG` (`make methods`);
  - finds Python classes by method **id** (`load_methods`, `get_method_config`)
    and categories through the value lists in `cprmvmethods.ttl`
    (`cprmvmethods:publicationmethods`, …), not by OWL class: unaffected;
  - `methods/PublicationMethod.py` decides between service and organisation
    register with `(reg, RDF.type, CPRMV.ServiceRegister)` and
    `CPRMV.OrganisationRegister`: **affected**;
  - `serve.py` (`format != cprmv-json`) copies a method's `rdf:type` and `cprmv:id`
    into a published RuleSet and adds `a cprmv:RuleMethod`: **affected**.
  - `serve_api/test/cprmvmethods.test.ttl` uses the subclass form: **affected**.

## The vocabulary (`rdf/0.4.4/cprmv.ttl`)

```turtle
cprmv:MethodKinds a skos:ConceptScheme ;
    skos:prefLabel "Method kinds"@en ;
    skos:definition "The general kinds of cprmv:RuleMethod."@en .

cprmv:Echelons a skos:ConceptScheme ;
    skos:prefLabel "Echelons"@en ;
    skos:definition "The echelons a cprmv:RuleMethod may refine RuleSets from and towards."@en .

cprmv:methodKind a owl:ObjectProperty ;
    skos:prefLabel "methodKind"@en ;
    skos:definition "Denotes a general kind of a cprmv:RuleMethod, a concept in cprmv:MethodKinds."@en ;
    rdfs:domain cprmv:RuleMethod ;
    rdfs:range skos:Concept .

cprmv:AnalysisMethod a skos:Concept ;
    skos:inScheme cprmv:MethodKinds ;
    skos:topConceptOf cprmv:MethodKinds ;
    skos:prefLabel "AnalysisMethod"@en ;
    skos:definition "…unchanged…"@en ;
    cprmv:refinesFrom cprmv:NaturalEchelon, cprmv:SemanticEchelon, cprmv:OntologicEchelon ;
    cprmv:refinesTowards cprmv:NaturalEchelon, cprmv:SemanticEchelon, cprmv:OntologicEchelon .

cprmv:ReferenceMethod a skos:Concept ;
    skos:inScheme cprmv:MethodKinds ;
    skos:broader cprmv:PublicationMethod ;
    … .

cprmv:NaturalEchelon a skos:Concept ;
    skos:inScheme cprmv:Echelons ;
    skos:topConceptOf cprmv:Echelons ;
    skos:prefLabel "NaturalEchelon"@en ;
    skos:definition "…unchanged…"@en .
```

- `cprmv:RuleMethod` stays an `owl:Class`. `cprmv:Echelon` is removed.
- Every kind and every echelon keeps its IRI, `skos:prefLabel` and
  `skos:definition`. For the method kinds `rdfs:subClassOf` becomes `skos:broader`,
  or `skos:topConceptOf` where the parent was `cprmv:RuleMethod`.
- `refinesFrom` / `refinesTowards`:
  - the values per kind are taken over exactly from the shapes in
    `cprmv.shacl.ttl`;
  - domain `owl:unionOf (cprmv:RuleMethod skos:Concept)`: stated on a kind they say
    which echelons methods of that kind may refine from and towards; stated on a
    single method, which it does;
  - range `skos:Concept` (a concept in `cprmv:Echelons`);
  - the names stay as they are.
- A method's kinds are its own `cprmv:methodKind` values plus those of the method
  nodes it is `a` (the chain above), each with the kinds above it along
  `skos:broader`. The chain itself is not changed.
- A kind inherits the echelons of its broader kinds: a ReferenceMethod may refine
  what a PublicationMethod may. A kind that states none, here or above
  (SerialisationMethod), puts no limit beyond the scheme, as now.

## The shapes (`rdf/0.4.4/cprmv.shacl.ttl`)

- The eight per-kind shapes (`AnalysisMethodShape` … `PublicationMethodShape`,
  `ReferenceMethodShape`) go. `EchelonShape` stays, for echelon concepts: it
  targets the objects of `refinesFrom` / `refinesTowards` and requires
  `skos:inScheme cprmv:Echelons`.
- `OrganisationCatalogShape` / `ServiceCatalogShape`: the catalog's `hasMethod`
  has `cprmv:methodKind cprmv:OrganisationRegister` / `ServiceRegister`.
- The SPARQL constraint declares its prefixes on a node `cprmv:shapes`
  (`sh:declare`).
- **The kinds and echelons are data**, so a graph is validated together with
  `cprmv.ttl`: `test.sh` passes it as a data file as well as with `-e`.
- `RuleMethodShape`:
  - `cprmv:methodKind`: `sh:minCount 1` (no maximum: `regelrecht` has two kinds),
    each value `skos:inScheme cprmv:MethodKinds`;
  - `refinesFrom` / `refinesTowards`: each value `skos:inScheme cprmv:Echelons`;
  - a SPARQL constraint (`sh:sparql`): a value of `refinesFrom` / `refinesTowards`
    on a method must be stated, for the same property, on one of its kinds or a
    kind above it (`skos:broader*`), unless none of those states any.
- `MethodKindShape`, targeting `sh:targetObjectsOf cprmv:methodKind` and, by
  `sh:targetNode`, the eleven kinds: `skos:inScheme cprmv:MethodKinds`,
  `skos:prefLabel` and `skos:definition` present, `refinesFrom` / `refinesTowards`
  values in `cprmv:Echelons`.
- Shapes for subclasses of `RuleSet` / `Rule` (TestSet, Case, …) are untouched.

## The method definitions

In every `rdf/0.4.4/methods/*/method.ttl`, in `methods/all.ttl` and in
`rdf/0.4.4/test.ttl`; in the stored API outputs (`test<method>.ttl`) the kinds move
from `rdf:type` to `cprmv:methodKind` in the same way:

```turtle
cprmvmethods:bwb a cprmvmethods:module ;
    a cprmv:RuleMethod ;
    cprmv:methodKind cprmv:AnalysisMethod ;
    a cprmv-serve:core-xml ;
    …
```

`a cprmv:X` (X a kind) becomes `a cprmv:RuleMethod ; cprmv:methodKind cprmv:X`. A
method with several kinds keeps them all (`regelrecht`: Formalisation and
Execution). Done with a small one-off script, checked by a test that every method
has at least one kind and none has `a cprmv:<kind>` left.

## The API

- **The Python classes stay.** `RuleMethod.py`, `PublicationMethod.py`,
  `ReferenceMethod.py`, `SerialisationMethod.py`, `OrganisationRegister.py`,
  `ServiceRegister.py` and every method module keep their class hierarchy.
  Method lookup by id and by value list is unchanged.
- **A helper**, `src/utils/method_kinds.py`:
  - `method_kinds(kg, method) -> set[URIRef]`: the `cprmv:methodKind` values of
    the method and of the method nodes it is `a`, transitively, and every kind
    above them along `skos:broader` (cycle-safe);
  - `has_method_kind(kg, method, kind) -> bool`.
- `PublicationMethod.py` uses `has_method_kind(kg, reg, CPRMV.ServiceRegister)` and
  `… CPRMV.OrganisationRegister` instead of the `RDF.type` tests.
- `serve.py`, publishing a RuleSet: adds the method's kinds along with `rdf:type`
  and `cprmv:id`, so the published Turtle passes the new `RuleMethodShape`: the
  kinds it states, or if it states none, those of its nearest method nodes
  (`stated_method_kinds`). The
  explicit `a cprmv:RuleMethod` stays; the comment above it is updated.
- **A start-up check** (logged, not fatal): `unmatched_method_kinds(kg,
  methods) -> list[str]` in `method_kinds.py`, called after `load_methods()`.
  For each loaded Python class whose base is `PublicationMethod`,
  `ReferenceMethod`, `SerialisationMethod`, `OrganisationRegister` or
  `ServiceRegister`, it reports the ones whose RDF lacks the matching kind. That
  makes the link between the Python classes and the soft types visible instead of
  implicit. A function, so both outcomes can be tested.
- `serve_api/data/` is regenerated (`make methods`). The frozen
  `serve_api/data/0.4.3/` is not touched; `/0.4.3/methods/…` keeps answering with
  the subclass form, as 0.4.3 published it.

## Checking it

- **No new dependency.** `pyshacl` is not in the API's requirements, and adding it
  goes through the dependency register gate. The tests check with `rdflib` what
  the shapes check; `rdf/0.4.4/test.sh` (pyshacl) is run by hand before the pull
  request, as now.
- **The test foundation of #29 applies.** Unit tests in `serve_api/test/unit/`,
  run behind the recorded sources; 90% branch coverage per file of `src/` and
  `methods/` (`scripts/check-coverage.py`, the ratchet is empty), so the new
  helper and every changed line are covered, the start-up check's "missing"
  branch included.
- #29's tests that touch kinds: none assert the subclass form for 0.4.4.
  `test_serve_methods.py::test_one_method_of_a_frozen_version` and the e2e test of
  `/0.4.3/methods/bwb` read the frozen 0.4.3 data and stay as they are.
  `serve_api/test/cprmvmethods.test.ttl` is read by no test; it is left alone.
- `serve_api/test/unit/test_method_kinds.py`:
  - every method in `serve_api/data/cprmvmethods.ttl` that is `a cprmv:RuleMethod`
    has a kind of its own, every method with a Python class has a kind through
    `method_kinds`, every kind is in `cprmv:MethodKinds`, and no method is `a` a
    kind;
  - the echelons per kind equal a table taken from the 0.4.4 shapes on `acc`
    (`61817f0`);
  - every echelon referred to is in `cprmv:Echelons`; `cprmv:Echelon` does not
    occur;
  - `method_kinds` / `has_method_kind`, including inheritance along `broader`;
  - `dso` gets a service register, `roo` an organisation register (the
    `PublicationMethod` change);
  - a published RuleSet carries `cprmv:methodKind` of its method.
- `rdf/0.4.4/test.ttl` gains methods refining echelons that their kind allows,
  that a broader kind allows, that a kind without echelons allows, and that one
  of two kinds allows; they conform. A new `rdf/0.4.4/testinvalid.ttl` has a
  method without a kind, with an unknown kind, refining an echelon its kind does
  not allow, and refining an unknown echelon; `test.sh` must report each.
- `test.sh` must otherwise report exactly what it did before (the `hasPart`
  results above).

## The specification

- `html/shaclgen.py`:
  - renders the two concept schemes, each a section with a table of its concepts
    (label, definition, broader; for method kinds also refinesFrom /
    refinesTowards). The class sections for the kinds and the echelons disappear
    from `ch03.md`; `RuleMethod` gains `methodKind`;
  - documents a method's kinds from `cprmv:methodKind`, not from `rdf:type`
    (`read_methods`);
  - `echelons-and-methods.puml` draws the kinds and the echelons as objects with
    their refinesFrom / refinesTowards arrows.
  - Tests in `html/test/` for each of these.
- `html/ch01.md` ("Echelons and Instruments") speaks of kinds of method and of
  echelons as concepts where it now implies classes.
- The 0.4.4 HTML is rebuilt with the container build (`scripts/build-spec.sh`); the
  `spec` workflow checks that the committed specification is what the sources build.
  Diagrams no longer written are deleted from `html/puml/` and `html/media/`.

## Not in this change

- The `a cprmv-serve:core-xml` configuration inheritance between method nodes.
- The subclasses of `Rule` and `RuleSet` (TestSet, Case, Decision, Explanation,
  catalogs, …).
- Other 0.4.4 roadmap items (governance layering, inventory methods, iKnow, …).
- `CHANGELOG.md`: its entry comes with the release.

## Risks

- **A method that loses its kind** in the rewrite: the test that every method has
  one.
- **The API attaches a PublicationMethod's register wrongly** after the change in
  `PublicationMethod.py`: the `dso` and `roo` tests.
- **Echelons lost in the move** from shapes to data: the table test.
- **Something else reads `rdf:type` for a kind**: a `git grep` for the eleven kind
  names in `serve_api/` and `html/shaclgen.py`, in the pull request.
- **The SPARQL constraint behaves differently in pyshacl than intended**: the
  examples in `test.ttl` and `testinvalid.ttl`.

## Changed after review (8 December 2026)

The review of #73 led to these changes to the design above:

- **Core SHACL only.** The SPARQL constraint on `RuleMethodShape` is dropped, with
  the `cprmv:shapes` node that declared its prefixes. SHACL-SPARQL is an optional
  extension that not every engine supports, and the echelons only serve to
  categorise methods. The echelons a kind states are information: the shapes check
  only that an echelon is in `cprmv:Echelons`. `testinvalid.ttl` loses its case of an
  echelon the kind does not allow.
- **No recursion.** `MethodKindShape` checked broader kinds by referring to itself.
  Now a property shape with the path `[ sh:oneOrMorePath skos:broader ]` points to a
  separate `MethodKindConceptShape` (scheme, label, definition).
- **API output validates on its own.** `sh:targetNode` on the eleven kinds is
  dropped: it made them focus nodes in every validation, so a RuleSet from the API,
  which does not carry `cprmv.ttl`, got their missing scheme, label and definition
  as violations. A published RuleSet now carries the SKOS description (`a`,
  `inScheme`, `prefLabel`, `definition`, `broader`) of the kinds it names and of
  their broader kinds, not their echelons. `test.sh` validates the stored API outputs
  without `cprmv.ttl` as data.
- **A RuleSet names every kind of its method**, through its method nodes, less a kind
  that is only broader than another it names (`named_method_kinds`). `bwb` is thus
  also a SerialisationMethod (from `core-xml`) and `dso` a PublicationMethod and a
  SerialisationMethod besides a FormalisationMethod.
- **`test.sh` checks the number of results** of each run and exits non-zero on a
  difference.
