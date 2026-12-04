# `shaclgen.py`: tests and refactor — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `html/shaclgen.py` is covered by tests that CI runs, and is maintainable, while every file it generates stays exactly as it is today.

**Architecture:** Task 1 pins today's output by running the unchanged generator on a temporary copy and comparing every file. Tasks 2 to 4 refactor under that test: first the module's edges (version, paths, files), then one data model and one reader, then one set of writers. The script stays one file, run as `python shaclgen.py` from `html/`.

**Tech Stack:** Python 3.14, rdflib and pytest from `serve_api/requirements-dev.txt`, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-27-respec-build-design.md`, sections "Order of work" and "`shaclgen.py`: tests, then the refactor".

## Global Constraints

- No generated file changes in this pull request: the diff touches nothing in `html/puml/`, `html/media/`, `html/public/`, `html/*.md` except `html/README.md`, `rdf/` or `serve_api/`.
- The `hasPart` arrow, the `rdfs:range` correction, deleting the 25 leftovers and the `open-regels.nl` README lookup are **not** fixed here. They change output and belong to the container pull request.
- One file, `html/shaclgen.py`, with one dependency, rdflib. No template engine, no general SHACL support.
- `python shaclgen.py` from `html/` keeps working: `html/package.json` and `html/full-package.json` call it and are not edited.
- The job name `test` stays: it is a required check.
- Every commit needs the owner's approval first. Stage, report, hand over the command below with the expected result, and wait. No attribution lines.
- Never run the generator in the checkout: it overwrites the three committed arrow diagrams. Use the tests, which run it on a copy.

**Full check, used in every task** (from the repository root; needs `rdflib` and `pytest`):

```
python -m pytest html/test -q
```

## Review Focus

1. A class or property is added to the vocabulary and nobody regenerates: the test names the files that differ and says how to regenerate. Task 1.
2. A `method.ttl` with a syntax error: the generator stops with that file's path, and does not publish a specification without the module. Task 2.
3. A definition with a non-ASCII character (`é`, `’`) on Windows, where the default encoding is not UTF-8: the Markdown is UTF-8. Task 2.
4. The version in `package.json` is raised before `rdf/<version>/` exists: the error names the missing folder. Task 2.
5. The generator is started from another directory than `html/`: it reads and writes the same files. Task 2.

---

### Task 1: Pin today's output

**Files:**
- Create: `html/test/test_shaclgen_output.py`
- Create: `html/test/expected/class.Rule.puml`, `class.RuleSet.puml`, `overview.puml` (today's generated output, from a scratch copy)
- Modify: `.github/workflows/ci.yml` (job `test`, a step after "API tests")
- Modify: `SECURITY-PIPELINE.md:104` (the `test` row)
- Modify: `html/README.md` (a short section)

**Interfaces:**
- Produces: `html/test/expected/` and the output test that Tasks 2 to 4 must keep green without editing it.

- [ ] **Step 1: Write the test**

A session-scoped fixture `generated` copies `html/shaclgen.py`, `html/package.json` and `rdf/<version>/` to a temporary folder in the same layout, creates an empty `html/puml/`, runs `[sys.executable, "shaclgen.py"]` there with `cwd` set to the copied `html/`, and fails with the process's stderr when the exit code is not 0. `<version>` is read from `html/package.json`.

```python
MARKDOWN = ["ch03.md", "methods.md", "modules.md", "api.md"]

# Committed with the hasPart arrow the generator does not draw (the container pull
# request fixes that). Until then these are compared with html/test/expected/.
NOT_AS_COMMITTED = {"class.Rule.puml", "class.RuleSet.puml", "overview.puml"}

# Committed, but no longer generated. The container pull request deletes them.
LEFTOVERS = {f"class.{name}.puml" for name in (
    "alef-regelspraak", "catala", "core-markdown", "core-python", "core-yaml",
    "core.api", "core.json", "core.web", "core.xml", "core.yaml", "cprmvapi",
    "eli", "eucellar", "flint", "frbr-sru", "git", "iou", "jas",
    "norms-backend.linkeddata.open-regels.nl", "open-regels.nl", "openfisca",
    "operaton.open-regels.nl", "regalgo", "regelrecht", "repository.overheid.nl",
)}

def text(path):  # line endings depend on the machine, not on the generator
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")

def test_the_generator_writes_the_committed_set_of_diagrams(generated):
    committed = {p.name for p in (HTML / "puml").glob("*.puml")}
    assert {p.name for p in (generated / "puml").glob("*.puml")} == committed - LEFTOVERS, REGENERATE

def test_diagrams_are_as_committed(generated):
    differ = [...]   # names whose text differs, NOT_AS_COMMITTED read from EXPECTED
    assert differ == [], REGENERATE

@pytest.mark.parametrize("name", MARKDOWN)
def test_markdown_is_as_committed(generated, name):
    assert text(generated / name) == text(HTML / name), REGENERATE
```

`REGENERATE` is the message: `"The committed files differ from what shaclgen.py makes of rdf/. If the change is intended, run 'python shaclgen.py' in html/ and commit the result."`

- [ ] **Step 2: Run it without `html/test/expected/`**

Run: the full check.
Expected: `test_diagrams_are_as_committed` fails, because the expected files do not exist. The other 5 pass.

- [ ] **Step 3: Add the three expected files**

Run the unchanged generator on a copy of `html/` and `rdf/` in the scratchpad, and copy the three files. Each of them has `hasPart` as an attribute line and no `: hasPart` arrow; check that with `grep` before copying.

- [ ] **Step 4: Run the test**

Run: the full check.
Expected: 6 passed.

- [ ] **Step 5: Prove that it catches a change**

In a scratch copy of the repository, change one `skos:definition` in `rdf/0.4.3/cprmv.ttl` and run the test there.
Expected: `test_markdown_is_as_committed[ch03.md]` fails with the `REGENERATE` message.

- [ ] **Step 6: Run it in CI**

In the `test` job of `ci.yml`, after "API tests", a step "Specification generator tests" with `run: python -m pytest html/test`, from the repository root. In `SECURITY-PIPELINE.md`, the `test` row gains "the specification generator's tests". In `html/README.md`, a section "Tests" in Dutch, as the rest of that file: what the test compares, the full-check command, and that rdflib and pytest come from `serve_api/requirements-dev.txt`.

- [ ] **Step 7: Stage, hand over, and commit after approval**

```
test(spec): pin what shaclgen.py generates
```

---

### Task 2: Version, paths and files

**Files:**
- Modify: `html/shaclgen.py`
- Create: `html/test/conftest.py`, `html/test/test_shaclgen.py`

**Interfaces:**
- Produces:
  - `HTML_DIR: Path`, the folder of `shaclgen.py`
  - `read_version(package_json: Path) -> str`
  - `VERSION: str` and `RDF_DIR: Path` (`HTML_DIR.parent / "rdf" / VERSION`), set at import; the four namespaces are built from `VERSION`
  - `load_method_module(graph: Graph, path: Path) -> bool`
  - `write_text(path: Path, content: str) -> None`
  - `main() -> None`, called only under `if __name__ == "__main__":`
- `conftest.py` produces the fixture `shaclgen`, which imports `html/shaclgen.py` as a module with `importlib`.

- [ ] **Step 1: Write the failing tests**

```python
def test_version_comes_from_package_json(shaclgen, tmp_path):
    p = tmp_path / "package.json"; p.write_text('{"version": "1.2.3"}', encoding="utf-8")
    assert shaclgen.read_version(p) == "1.2.3"

def test_a_version_that_is_not_x_y_z_is_refused(shaclgen, tmp_path):
    p = tmp_path / "package.json"; p.write_text('{"version": "../1.2"}', encoding="utf-8")
    with pytest.raises(ValueError, match="package.json"):
        shaclgen.read_version(p)

def test_namespaces_carry_the_version(shaclgen):
    assert str(shaclgen.CPRMV) == f"https://standaarden.open-regels.nl/standards/cprmv/{shaclgen.VERSION}#"
    assert str(shaclgen.CPRMVMETHODS) == f"https://cprmv.open-regels.nl/{shaclgen.VERSION}/methods/"

def test_a_module_without_method_ttl_is_allowed(shaclgen, tmp_path):
    assert shaclgen.load_method_module(Graph(), tmp_path / "method.ttl") is False

def test_a_method_ttl_that_does_not_parse_stops_the_build(shaclgen, tmp_path):
    p = tmp_path / "method.ttl"; p.write_text("this is not turtle", encoding="utf-8")
    with pytest.raises(ValueError, match="method.ttl"):
        shaclgen.load_method_module(Graph(), p)

def test_files_are_utf8_with_lf(shaclgen, tmp_path):
    shaclgen.write_text(tmp_path / "x.md", "één ’regel’\n")
    assert (tmp_path / "x.md").read_bytes() == "één ’regel’\n".encode("utf-8")

def test_a_missing_vocabulary_folder_is_named(tmp_path): ...
    # copy of shaclgen.py with package.json at 9.9.9 and no rdf/9.9.9:
    # exit code not 0, and "9.9.9" in stderr

def test_it_does_not_matter_where_it_is_started(generated, tmp_path): ...
    # run the copied script by absolute path with cwd=tmp_path:
    # exit 0, nothing written in tmp_path, ch03.md in the copied html/ unchanged
```

The fixture `generated` moves from `test_shaclgen_output.py` to `conftest.py`, so both files can use it. The assertions in `test_shaclgen_output.py` stay untouched.

- [ ] **Step 2: Run them**

Run: the full check.
Expected: the 6 output tests pass, the new ones fail. The import itself already shows why `main()` needs its guard: it runs the generator. Use the fixture only after Step 3, or import from a copy.

- [ ] **Step 3: Implement**

- Every path starts from `HTML_DIR` or `RDF_DIR`. The writers still print into a buffer (`io.StringIO`) for now, and hand the result to `write_text`; Task 4 removes the printing.
- The README lookup catches only `FileNotFoundError`, reads UTF-8, and keeps its path rule (`-` becomes `.`) with a comment that this misses `open-regels.nl` and that the container pull request fixes it.
- `load_method_module` returns `False` when the file does not exist, and raises `ValueError` with the path, from the parser's error, when it does not parse.
- Remove the commented-out code, the unused `lastSubClassOf`, and the names that shadow built-ins (`list`, `range`, `filter`).

- [ ] **Step 4: Run the full check**

Expected: 14 passed.

- [ ] **Step 5: Stage, hand over, and commit after approval**

```
refactor(spec): shaclgen.py reads its version and paths in one place
```

---

### Task 3: One model and one reader

**Files:**
- Modify: `html/shaclgen.py`
- Modify: `html/test/test_shaclgen.py`

**Interfaces:**
- Consumes: `RDF_DIR`, `load_method_module` from Task 2.
- Produces:

```python
@dataclass
class Property:
    label: str | None = None
    definition: str | None = None
    ranges: list[URIRef] = field(default_factory=list)
    datatype: URIRef | None = None
    min_count: int | None = None
    max_count: int | None = None
    values: list = field(default_factory=list)

    def cardinality(self) -> str: ...   # "0..1", "0..*", "1..1"

@dataclass
class ClassInfo:
    label: str | None = None
    definition: str | None = None
    parents: list[URIRef] = field(default_factory=list)
    properties: dict[URIRef, Property] = field(default_factory=dict)

@dataclass(frozen=True)
class ReadRules:
    core_terms: bool             # read classes and properties of the CPRMV namespace
    ranges_outside_classes: bool # rdfs:range counts when it is NOT a class read here (and not OWL)
    shapes_add_properties: bool  # a shape may add a property that has no rdfs:domain here
    read_or: bool                # read classes inside sh:or
    unique_ranges: bool          # list each range once

CORE_RULES = ReadRules(True, True, True, True, True)
METHOD_RULES = ReadRules(False, False, False, False, False)

def read_classes(graph: Graph, rules: ReadRules) -> dict[URIRef, ClassInfo]
def read_methods(graph: Graph) -> tuple[dict[URIRef, list[URIRef]], dict[URIRef, ClassInfo]]
def read_properties(graph: Graph, classes: dict[URIRef, ClassInfo], rules: ReadRules) -> None
def read_shapes(graph: Graph, classes: dict[URIRef, ClassInfo], rules: ReadRules) -> None
def load_core() -> dict[URIRef, ClassInfo]
def load_methods() -> tuple[dict[URIRef, list[URIRef]], dict[URIRef, ClassInfo]]
```

`METHOD_RULES` reads `rdfs:range` only when it **is** a class read there. `ranges_outside_classes=True` is the condition inverted in `edb6e63`; its comment says so, and that it is why `hasPart` has no range today.

- [ ] **Step 1: Write the failing tests**

Each on a small Turtle string with a `CPRMV` class `A`, a class `B` and one property `p`:

```python
def test_cardinality_defaults():
    # no range: at most one; with a range: any number; explicit counts win
    assert Property().cardinality() == "0..1"
    assert Property(ranges=[B]).cardinality() == "0..*"
    assert Property(ranges=[B], min_count=1, max_count=1).cardinality() == "1..1"

def test_core_takes_a_range_class_from_the_shape(): ...        # sh:class B       -> ranges == [B]
def test_core_takes_range_classes_from_sh_or(): ...            # sh:or (A B)      -> set(ranges) == {A, B}
def test_core_ignores_rdfs_range_to_its_own_classes(): ...     # rdfs:range B     -> ranges == []
def test_core_keeps_rdfs_range_to_an_outside_class(): ...      # rdfs:range ex:X  -> ranges == [ex:X]
def test_core_skips_a_sequence_path(): ...                     # no property added, no error
def test_core_adds_a_property_known_only_from_a_shape(): ...
def test_methods_keep_rdfs_range_to_their_own_classes(): ...   # the opposite of core
def test_methods_do_not_add_properties_from_shapes(): ...
def test_a_union_domain_puts_the_property_on_both_classes(): ...
def test_method_label_falls_back_to_id_then_local_name(): ...
def test_method_definition_falls_back_to_comment_then_local_name(): ...
def test_method_without_subclassof_uses_its_rdf_types(): ...
```

- [ ] **Step 2: Run them**

Run: the full check.
Expected: the new tests fail on missing names, the 14 others pass.

- [ ] **Step 3: Implement**

- `load()` and `loadmethods()` go. `asList` becomes `as_list` with the same results in the same order; the order decides the order of ranges in the output.
- The three writers read attributes instead of RDF-keyed dictionaries, and use `cardinality()`. No writer changes a `Property` or `ClassInfo` any more: the fallback texts for a missing label or definition (`unknown, no SKOS.prefLabel for property <uri>` and `unknown, no SKOS.definition for property<uri>`, the latter without a space, as today) are made where they are printed.
- The order of classes and properties in the dictionaries stays the order in which rdflib returns them.
- Progress messages are reduced to warnings about missing labels and definitions, on stderr.

- [ ] **Step 4: Run the full check**

Expected: 27 passed. If an output test fails, the reader changed something: fix the reader, never the expected files.

- [ ] **Step 5: Stage, hand over, and commit after approval**

```
refactor(spec): one model and one reader in shaclgen.py
```

---

### Task 4: One set of writers

**Files:**
- Modify: `html/shaclgen.py`
- Modify: `html/test/test_shaclgen.py`

**Interfaces:**
- Consumes: `ClassInfo`, `Property`, `write_text`.
- Produces, all returning the text and writing nothing:

```python
def property_rows(prop_uri: URIRef, prop: Property, classes: dict[URIRef, ClassInfo], *, show_unknown_values: bool) -> list[str]
def class_section(uri: URIRef, classes: dict[URIRef, ClassInfo], *, show_unknown_values: bool) -> str
def render_classes(classes, title: str, namespace: Namespace) -> str            # was genmd
def render_modules(modules, classes, title: str, namespace: Namespace) -> str   # was genmethodsmd
def render_diagram(classes, *, only: list[str] = [], cpsv: bool, package: bool) -> str  # was genpuml
```

`show_unknown_values` is the one difference between the two copied bodies: `genmd` prints a value that is not a class (`True`), `genmethodsmd` leaves it out (`False`).

- [ ] **Step 1: Write the failing tests**

```python
def test_a_value_that_is_not_a_class_is_shown_only_when_asked(): ...
    # "| | | | <a>https://example.org/x</a> |" in the rows with True, absent with False
def test_class_section_links_a_known_parent_and_spells_out_an_unknown_one(): ...
    # "subclass of: <a>B</a>" and "subclass of: [https://example.org/X](https://example.org/X)"
def test_diagram_draws_a_range_as_an_arrow_with_cardinality(): ...
    # '    A --> "0..*" B : p' and 'object "B" as B'
def test_diagram_draws_a_property_without_range_as_an_attribute(): ...
    # "        p : xsd:string" for datatype xsd:string
def test_rendering_twice_gives_the_same_text(): ...
    # nothing is changed while rendering
```

- [ ] **Step 2: Run them**

Run: the full check.
Expected: the 5 new tests fail on missing names, the 27 others pass.

- [ ] **Step 3: Implement**

`main()` becomes: load, render, `write_text`, in the same order as today. `redirect_stdout` and the buffers of Task 2 go. The default filter of `genpuml` (which draws `refinesFrom`, `refinesTowards` and `isOutputOf` only from one class) becomes a module constant `DRAWN_ONLY_FROM` with a comment. Update the header comment of the file: what it reads, what it writes, and where the tests are.

- [ ] **Step 4: Run the full check, and check the constraint**

Run: the full check. Expected: 32 passed.
Run: `git diff --stat acc -- html rdf serve_api`. Expected: only `html/shaclgen.py`, `html/README.md` and `html/test/`.

- [ ] **Step 5: Stage, hand over, and commit after approval**

```
refactor(spec): one set of writers in shaclgen.py
```

---

### After the tasks

1. Review of the whole branch by a fresh reviewer, with one question above the others: can any input that is valid today give other output than before?
2. Push and open the pull request into `acc`, after approval. Its description says that no generated file changes, and names what the container pull request does with `html/test/expected/` and the leftovers.
3. Ask Bas to look at the new structure of `shaclgen.py`: it is his script, and he asked for this.
