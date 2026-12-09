# CPRMV 0.4.4: governance layering of method configuration

Status: draft for review, with the decisions of 9 December 2026. Issue #76.

## Intent

From `ROADMAP.md`, 0.4.4: "Add support for governance layering of CPRMV method
configuration, allowing for method configuration at a local, national, eu and
worldwide level."

Today the catalog of methods is one group, and every CPRMV API instance supports all
of it. Two things are wanted:

- **Categorising methods** by where they are deemed applicable: BWB is specific to
  Dutch government (national), Formex 4 to the EU (regional), DMN is used everywhere
  (worldwide). It only categorises: any instance may support any method.
- **Configuring an instance** (the local level): which part of the catalog it
  supports, and, later more and more, settings of methods it wants different from
  the catalog's (an API's base URL, say).

The folder structure of `rdf/0.4.4/methods/` does not change.

## Decided (9 December 2026)

- **The property is `dct:spatial`** (Dublin Core), as DCAT-AP and CPSV-AP use it
  for geographic coverage, with an IRI for the area, not a code or a CPRMV term.
- **The configuration stays RDF, layered.** No single YAML or Turtle file for an
  instance that repeats the catalog. The catalog in `rdf/<version>/` is the
  standard; an instance adds a small overlay that states only what differs.
- **`serve_api/data/cprmvmethods.ttl` stays generated**, so the image carries the
  catalog (the image is built from `serve_api/` and cannot reach `rdf/`), but it is
  never edited by hand: CI checks it is what `rdf/<version>/` defines.
- **"Supported" is not "acknowledged".** `cprmvmethods:acknowledged` stays what it
  is: the value lists of the standard. What an instance supports is the instance's
  policy, stated in its overlay.

## The areas

| Level | `dct:spatial` |
| --- | --- |
| national | a country of the EU authority table "country", e.g. `http://publications.europa.eu/resource/authority/country/NLD`, `…/country/FRA` |
| regional | `http://publications.europa.eu/resource/authority/country/EUR` ("European Union", in the same table) |
| worldwide | `http://sws.geonames.org/6295630/` (GeoNames "Earth"). The EU tables have no entry for the whole world: neither `country` nor `continent` (which has `EUROPE`, `AFRICA`, …) nor `place`. |
| local | not a value: the instance's overlay. |

Checked on 9 December 2026: `country/NLD`, `country/FRA`, `country/EUR` and
`continent/EUROPE` resolve, with labels; `continent/WORLD` and a `WORLD` in
`place` do not exist.

A method may have more than one area (two countries, say). The area is the method's
own: it is **not** inherited along the method chain (`repository-overheid-nl-bwb`
is `a frbr-sru, bwb`; `frbr-sru` is worldwide, `bwb` national). So every method the
catalog acknowledges states its own, and a test checks that.

## The areas of the methods (proposal, to review)

Every member of `cprmvmethods:rulemethods`' acknowledged list:

| Area | Methods | Why |
| --- | --- | --- |
| NLD | `bwb`, `cvdr`, `juriconnect`, `elinl`, `repository-overheid-nl` (the module, acknowledged itself), `repository-overheid-nl-bwb`, `repository-overheid-nl-cvdr` | Dutch official publications and their references |
| NLD | `dso`, `dso-service-register`, `sttr` | the Dutch Omgevingswet's digital system |
| NLD | `roo`, `roo-catalogus`, `roo-uri` | the Dutch register of government organisations |
| NLD | `jas`, `regelspraak` (listed as `alef-regelspraak`), `regelrecht` | Dutch methods: Wetsanalyse, the tax authority's RegelSpraak, RegelRecht |
| NLD | `iou-norms`, `iou-operaton`, `norms-backend.linkeddata.open-regels.nl`, `operaton.open-regels.nl` | the Dutch IOU and Open Regels platforms |
| EUR | `fmx4`, `eucellar-fmx4`, `elifmx4` | Formex 4 and EU CELLAR |
| FRA | `regalgo` | an experimental French method |
| Earth | `dmn13`, `operaton` | an OMG standard and a general engine for it |
| Earth | `openfisca`, `catala` | French in origin, used in other countries too |
| Earth | `flint` | a general method, from the Netherlands |
| Earth | `cprmvapi` | CPRMV's own references |

The building blocks `frbr-sru` and `git` (not acknowledged, but method nodes in
`cprmvmethods`) get Earth too. The `core-*` methods in `cprmv-serve` get none: they
are part of the API, not of the catalog.

**Decided (9 December 2026):** `catala`, `openfisca` and `flint` are Earth; the
Open Regels methods `norms-backend.linkeddata.open-regels.nl` and
`operaton.open-regels.nl` are NLD.

## The instance overlay

An instance is given a folder with Turtle files, by `CPRMV_CONFIG_DIR`. Without it,
the API behaves as now: everything in the catalog is supported. The API reads the
files after the catalog (`cprmvmethods.ttl`, `cprmv.ttl`) and before it loads the
methods.

**Replacing.** For each subject and property the overlay states, the overlay's values
replace the catalog's (in plain RDF a second value would sit beside the first). So:

```turtle
cprmvmethods:roo core-api:api-base-url "https://roo.test.example/api"^^xsd:anyURI .
```

gives `roo` that base URL and no other. A subject the catalog does not have is just
added: that is how an instance defines **methods of its own** (the local level). Such
a method is loaded like any other, so it needs a Python class in the image if it is to
do more than be listed: typically a configuration of an existing method, as
`operaton.open-regels.nl` is of `operaton`.

**Selecting.** The node `cprmv-serve:instance` states what the instance supports:

```turtle
cprmv-serve:instance
    cprmv-serve:selectsArea
        <http://publications.europa.eu/resource/authority/country/NLD> ,
        <http://sws.geonames.org/6295630/> ;
    cprmv-serve:selectsMethod cprmvmethods:fmx4 ;
    cprmv-serve:excludesMethod cprmvmethods:flint .
```

- A method is supported if its `dct:spatial` is a selected area, or it is selected by
  name, and it is not excluded. The API's own `core-*` methods (in `cprmv-serve`, without an
  area) are always supported unless excluded by name: they are part of the API, and
  selecting an area must not drop them. No `selectsArea` and no `selectsMethod`: all are
  supported (only exclusions apply).
- Methods a supported method needs are supported with it, whatever their area and even
  when excluded (with a warning at start-up): the methods it is (`rdf:type`:
  `iou-operaton` is an `operaton`, which is a worldwide `dmn13`, so selecting NLD brings
  `dmn13`; `dso` is an `sttr`) and what it states with `cprmv-serve:utilizes`, which are
  the registers of a publication method (`dso` needs `dso-service-register`, which needs
  `roo`). The reference methods the API resolves references with are selected like
  any other.
- An instance's own methods (subjects the catalog lacks) are supported unless
  excluded.

**The effect.** A method not supported is not loaded: its Python class is not
instantiated, so the API does not fetch or serve rule sets with it. It stays in the
catalog the instance serves at `/methods`, which remains the standard. The API adds
`cprmv-serve:instance cprmv-serve:supports <method>` for each method it loaded, so
`/methods` shows what this instance supports. `/<version>/methods/…` of frozen
versions is not affected.

**Terms.** `cprmv-serve:instance`, `selectsArea`, `selectsMethod`,
`excludesMethod` and `supports` are API terms, in the `cprmv-serve` namespace,
defined in `rdf/0.4.4/cprmvmethods.ttl` beside the other `cprmv-serve` terms. They
are not part of the vocabulary `cprmv`.

**Deployment.** The overlay is read from a folder, so an instance mounts one (a
Compose volume, a mounted share) or builds an image on top of this one. This branch
does not change the acc or stable deployment: they run without an overlay, as now.

## The vocabulary and the specification

- `cprmv.shacl.ttl`: `RuleMethodShape` gets `dct:spatial`, optional, `sh:nodeKind
  sh:IRI`. Core SHACL only. Optional, because a published RuleSet carries its
  method without it, and because the catalog check is the API's test.
- The specification shows the property in the RuleMethod table (generated) and each
  method's area (the generator lists a method's `dct:spatial`). `ch01.md` gets a
  paragraph on the levels.

## Found while designing

- **`alef-regelspraak`** is in three `acknowledged` lists, but the node in
  `methods/alef-regelspraak/method.ttl` is `cprmvmethods:regelspraak`: the lists
  point at a node with no definition. Corrected here: the lists name
  `cprmvmethods:regelspraak` (the IRI the definition has, and the one a reader
  expects).
- **`regalgo`** is acknowledged but has no `method.ttl`, only a README. Proposed: a
  minimal definition (`FormalisationMethod`, `FRA`, the README's description), so
  every acknowledged method has one.
- **`detect_cprmv_serve_reference_method_and_transform`** indexes
  `app.cprmvmethods` by every acknowledged reference method, so it raises
  `KeyError` once one is not loaded; `detect_publication` already skips those. It
  must skip them too.
- **`get_method_config` copies every non-`cprmv` property of a method's parents onto
  the method**, which would give `repository-overheid-nl-bwb` the areas of
  `frbr-sru` and `bwb`. `dct:spatial` is left out of that copy.

## Not in this branch

- Overlays for acc and stable, and a way to mount them (`deployment/vm/`).
- Moving the Open Regels instances out of the catalog into an overlay.
- Other per-instance settings than the method selection and replaced values (they
  work through replacing already, but none is needed yet).

## Risks and how they are checked

- **An instance with an overlay breaks a request path** that assumes every
  acknowledged method is loaded: tests with an overlay that excludes a reference
  method, a publication method and a register.
- **Replacing removes more than meant**: a test that only the stated subject and
  property change.
- **The generated data drifts from `rdf/`**: the CI check, failing on a hand edit.
- **A method without an area**: the test over the acknowledged list.
