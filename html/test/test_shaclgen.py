"""The parts of html/shaclgen.py, on small inputs. The whole is in test_shaclgen_output.py."""
import copy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import XSD

HTML = Path(__file__).resolve().parents[1]
EX = Namespace("https://example.org/")


# version, paths and files


def test_version_comes_from_package_json(shaclgen, tmp_path):
    package_json = tmp_path / "package.json"
    package_json.write_text('{"version": "1.2.3"}', encoding="utf-8")
    assert shaclgen.read_version(package_json) == "1.2.3"


def test_a_version_that_is_not_x_y_z_is_refused(shaclgen, tmp_path):
    package_json = tmp_path / "package.json"
    package_json.write_text('{"version": "../1.2"}', encoding="utf-8")
    with pytest.raises(ValueError, match="package.json"):
        shaclgen.read_version(package_json)


def test_namespaces_carry_the_version(shaclgen):
    assert str(shaclgen.CPRMV) == f"https://standaarden.open-regels.nl/standards/cprmv/{shaclgen.VERSION}#"
    assert str(shaclgen.CPRMVMETHODS) == f"https://cprmv.open-regels.nl/{shaclgen.VERSION}/methods/"


def test_a_module_without_method_ttl_is_allowed(shaclgen, tmp_path, capsys):
    assert shaclgen.load_method_module(Graph(), tmp_path / "method.ttl") is False
    assert capsys.readouterr().err == ""


def test_a_module_without_a_folder_is_reported(shaclgen, tmp_path, capsys):
    # Most likely a typing error: the module would be missing from the specification.
    assert shaclgen.load_method_module(Graph(), tmp_path / "typo" / "method.ttl") is False
    assert str(tmp_path / "typo") in capsys.readouterr().err


def test_a_method_ttl_that_does_not_parse_stops_the_build(shaclgen, tmp_path):
    method = tmp_path / "method.ttl"
    method.write_text("this is not turtle", encoding="utf-8")
    with pytest.raises(ValueError, match="method.ttl"):
        shaclgen.load_method_module(Graph(), method)


def test_files_are_utf8_with_lf(shaclgen, tmp_path):
    shaclgen.write_text(tmp_path / "x.md", "één ’regel’\n")
    assert (tmp_path / "x.md").read_bytes() == "één ’regel’\n".encode("utf-8")


def test_a_missing_vocabulary_folder_is_named(tmp_path):
    html = tmp_path / "html"
    html.mkdir()
    shutil.copy(HTML / "shaclgen.py", html)
    (html / "package.json").write_text('{"version": "9.9.9"}', encoding="utf-8")
    run = subprocess.run([sys.executable, "shaclgen.py"], cwd=html, capture_output=True, text=True)
    assert run.returncode != 0
    assert f"{Path('rdf') / '9.9.9'} does not exist" in run.stderr


def test_it_does_not_matter_where_it_is_started(generated, tmp_path):
    # Its own copy: other tests read the shared one.
    own = tmp_path / "copy"
    shutil.copytree(generated.parent, own)
    (own / "html" / "ch03.md").unlink()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    run = subprocess.run(
        [sys.executable, str(own / "html" / "shaclgen.py")], cwd=elsewhere, capture_output=True, text=True
    )
    assert run.returncode == 0, run.stderr
    assert (own / "html" / "ch03.md").read_bytes() == (generated / "ch03.md").read_bytes()
    assert list(elsewhere.iterdir()) == []


# the model


def test_cardinality_defaults(shaclgen):
    # Without a range at most one, with a range any number; explicit counts win.
    assert shaclgen.Property().cardinality() == "0..1"
    assert shaclgen.Property(ranges=[EX.B]).cardinality() == "0..*"
    assert shaclgen.Property(ranges=[EX.B], min_count=1, max_count=1).cardinality() == "1..1"


# reading the vocabulary


def vocabulary(shaclgen, turtle):
    graph = Graph()
    graph.parse(
        data=f"""
        @prefix cprmv: <{shaclgen.CPRMV}> .
        @prefix m: <{shaclgen.CPRMVMETHODS}> .
        @prefix ex: <{EX}> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        cprmv:A a owl:Class ; skos:prefLabel "A" ; skos:definition "an A" .
        cprmv:B a owl:Class ; skos:prefLabel "B" ; skos:definition "a B" .
        m:A a owl:Class ; skos:prefLabel "method A" ; skos:definition "a method A" .
        m:B a owl:Class ; skos:prefLabel "method B" ; skos:definition "a method B" .
        {turtle}
        """,
        format="turtle",
    )
    return graph


def read(shaclgen, rules, turtle):
    graph = vocabulary(shaclgen, turtle)
    classes = shaclgen.read_classes(graph, rules)
    shaclgen.read_properties(graph, classes, rules)
    shaclgen.read_shapes(graph, classes, rules)
    return classes


def read_core(shaclgen, turtle):
    return read(shaclgen, shaclgen.CORE_RULES, turtle)


def read_method_terms(shaclgen, turtle):
    return read(shaclgen, shaclgen.METHOD_RULES, turtle)


def test_core_takes_a_range_class_from_the_shape(shaclgen):
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        cprmv:p a owl:ObjectProperty ; rdfs:domain cprmv:A .
        [] a sh:NodeShape ; sh:targetClass cprmv:A ;
            sh:property [ sh:path cprmv:p ; sh:class cprmv:B ; sh:minCount 1 ; sh:maxCount 2 ] .
    """)
    prop = classes[core.A].properties[core.p]
    assert prop.ranges == [core.B]
    assert prop.cardinality() == "1..2"


def test_core_takes_range_classes_from_sh_or(shaclgen):
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        cprmv:p a owl:ObjectProperty ; rdfs:domain cprmv:A .
        [] a sh:NodeShape ; sh:targetClass cprmv:A ;
            sh:property [ sh:path cprmv:p ; sh:or ( [ sh:class cprmv:A ] [ sh:class cprmv:B ] ) ] .
    """)
    assert sorted(classes[core.A].properties[core.p].ranges) == [core.A, core.B]


def test_core_uses_rdfs_range_to_its_own_class_when_the_shapes_give_none(shaclgen):
    """hasPart's case: a shape on the class, without sh:class or sh:datatype."""
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        cprmv:p a owl:ObjectProperty ; rdfs:domain cprmv:A ; rdfs:range cprmv:B .
        [] a sh:NodeShape ; sh:targetClass cprmv:A ; sh:property [ sh:path cprmv:p ] .
    """)
    prop = classes[core.A].properties[core.p]
    assert prop.ranges == [core.B]
    assert prop.cardinality() == "0..*"


def test_a_shape_class_wins_over_rdfs_range(shaclgen):
    """isBasedOn's case: the shape says which class, rdfs:range is broader."""
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        cprmv:p a owl:ObjectProperty ; rdfs:domain cprmv:A ; rdfs:range cprmv:A .
        [] a sh:NodeShape ; sh:targetClass cprmv:A ; sh:property [ sh:path cprmv:p ; sh:class cprmv:B ] .
    """)
    assert classes[core.A].properties[core.p].ranges == [core.B]


def test_a_datatype_wins_over_rdfs_range(shaclgen):
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        cprmv:p a owl:ObjectProperty ; rdfs:domain cprmv:A ; rdfs:range cprmv:B .
        [] a sh:NodeShape ; sh:targetClass cprmv:A ;
            sh:property [ sh:path cprmv:p ; sh:datatype <http://www.w3.org/2001/XMLSchema#string> ] .
    """)
    prop = classes[core.A].properties[core.p]
    assert prop.ranges == []
    assert prop.datatype == XSD.string


def test_core_keeps_rdfs_range_to_an_outside_class(shaclgen):
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        cprmv:p a owl:ObjectProperty ; rdfs:domain cprmv:A ; rdfs:range ex:X .
        cprmv:q a owl:ObjectProperty ; rdfs:domain cprmv:A ; rdfs:range owl:Thing .
    """)
    assert classes[core.A].properties[core.p].ranges == [EX.X]
    assert classes[core.A].properties[core.q].ranges == []


def test_core_skips_a_sequence_path(shaclgen):
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        [] a sh:NodeShape ; sh:targetClass cprmv:A ;
            sh:property [ sh:path ( cprmv:p rdf:first ) ; sh:class cprmv:B ] .
    """)
    assert classes[core.A].properties == {}


def test_core_adds_a_property_known_only_from_a_shape(shaclgen):
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        ex:p skos:prefLabel "p" ; skos:definition "a p" .
        [] a sh:NodeShape ; sh:targetClass cprmv:A ; sh:property [ sh:path ex:p ; sh:minCount 1 ] .
    """)
    prop = classes[core.A].properties[EX.p]
    assert (str(prop.label), str(prop.definition), prop.min_count) == ("p", "a p", 1)


def test_a_property_known_only_from_a_shape_has_its_declared_range(shaclgen):
    # dct:spatial: described in the vocabulary with a range, but no domain, as a domain
    # would make everything with an area a RuleMethod under inference (#76).
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        ex:p skos:prefLabel "p" ; skos:definition "a p" ; rdfs:range ex:Location .
        [] a sh:NodeShape ; sh:targetClass cprmv:A ; sh:property [ sh:path ex:p ; sh:minCount 0 ] .
    """)
    prop = classes[core.A].properties[EX.p]
    assert prop.ranges == [EX.Location]
    assert prop.cardinality() == "0..*"


def test_methods_keep_rdfs_range_to_their_own_classes(shaclgen):
    methods = shaclgen.CPRMVMETHODS
    classes = read_method_terms(shaclgen, """
        m:p a owl:ObjectProperty ; rdfs:domain m:A ; rdfs:range m:B .
        m:q a owl:ObjectProperty ; rdfs:domain m:A ; rdfs:range ex:X .
    """)
    assert shaclgen.CPRMV.A not in classes
    assert classes[methods.A].properties[methods.p].ranges == [methods.B]
    assert classes[methods.A].properties[methods.q].ranges == []


def test_methods_do_not_add_properties_from_shapes(shaclgen):
    methods = shaclgen.CPRMVMETHODS
    classes = read_method_terms(shaclgen, """
        m:p a owl:ObjectProperty ; rdfs:domain m:A .
        [] a sh:NodeShape ; sh:targetClass m:A ;
            sh:property [ sh:path m:p ; sh:minCount 1 ; sh:class m:B ] , [ sh:path m:unknown ; sh:minCount 1 ] .
    """)
    assert list(classes[methods.A].properties) == [methods.p]
    assert classes[methods.A].properties[methods.p].min_count == 1
    assert classes[methods.A].properties[methods.p].ranges == [methods.B]


def test_a_union_domain_puts_the_property_on_both_classes(shaclgen):
    core = shaclgen.CPRMV
    classes = read_core(shaclgen, """
        cprmv:p a owl:ObjectProperty ; rdfs:domain ( owl:unionOf ( cprmv:A cprmv:B ) ) .
        cprmv:q a owl:ObjectProperty ; rdfs:domain [ owl:unionOf ( cprmv:A cprmv:B ) ] .
    """)
    for uri in (core.A, core.B):
        assert set(classes[uri].properties) == {core.p, core.q}


METHOD = "m:mod a m:module ; m:hasMethods ( m:x ) ."


def test_method_label_falls_back_to_id_then_local_name(shaclgen):
    x = shaclgen.CPRMVMETHODS.x
    modules, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD + ' m:x cprmv:id "x-id" .'))
    assert modules == {shaclgen.CPRMVMETHODS.mod: [x]}
    assert str(classes[x].label) == "x-id"
    _, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD))
    assert str(classes[x].label) == "x"


def test_method_definition_falls_back_to_comment_then_local_name(shaclgen):
    x = shaclgen.CPRMVMETHODS.x
    _, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD + ' m:x cprmv:comment "about x" .'))
    assert str(classes[x].definition) == "about x"
    _, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD))
    assert str(classes[x].definition) == "x"
    # An empty comment is an answer: that method has no definition to show.
    _, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD + ' m:x cprmv:comment "" .'))
    assert str(classes[x].definition) == ""


def test_method_without_subclassof_uses_its_rdf_types(shaclgen):
    x = shaclgen.CPRMVMETHODS.x
    _, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD + " m:x a m:A ."))
    assert classes[x].parents == [shaclgen.CPRMVMETHODS.A]
    _, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD + " m:x a m:A ; rdfs:subClassOf m:B ."))
    assert classes[x].parents == [shaclgen.CPRMVMETHODS.B]


def test_a_documented_class_must_have_a_label_and_a_definition(shaclgen):
    # Not the text "None" in the specification.
    uri = shaclgen.CPRMV.A
    with pytest.raises(ValueError, match="#A has no skos:prefLabel"):
        shaclgen.label_of(uri, {uri: shaclgen.ClassInfo(definition="an A")})
    with pytest.raises(ValueError, match="#A has no skos:definition"):
        shaclgen.definition_of(uri, {uri: shaclgen.ClassInfo(label="A")})


# writing


def two_classes(shaclgen, prop):
    core = shaclgen.CPRMV
    return {
        core.A: shaclgen.ClassInfo("A", "an A", parents=[core.B, EX.X], properties={core.p: prop}),
        core.B: shaclgen.ClassInfo("B", "a B"),
    }


def test_a_value_that_is_not_a_class_is_shown_only_when_asked(shaclgen):
    core = shaclgen.CPRMV
    prop = shaclgen.Property("p", "a p", values=[core.B, EX.x])
    classes = two_classes(shaclgen, prop)
    known = ["| p |   | 0..1 | a p |", "| | | | <a>B</a> |"]
    unknown = ["| | | | <a>https://example.org/x</a> |"]
    assert shaclgen.property_rows(core.p, prop, classes, show_unknown_values=True) == known + unknown
    assert shaclgen.property_rows(core.p, prop, classes, show_unknown_values=False) == known


def test_class_section_links_a_known_parent_and_spells_out_an_unknown_one(shaclgen):
    classes = two_classes(shaclgen, shaclgen.Property("p", "a p"))
    section = shaclgen.class_section(shaclgen.CPRMV.A, classes, show_unknown_values=True)
    assert "### <dfn>A</dfn>\n an A\n" in section
    assert "subclass of: <a>B</a>\n" in section
    assert "subclass of: [https://example.org/X](https://example.org/X)\n" in section


def test_diagram_draws_a_range_as_an_arrow_with_cardinality(shaclgen):
    core = shaclgen.CPRMV
    classes = two_classes(shaclgen, shaclgen.Property("p", "a p", ranges=[core.B]))
    lines = shaclgen.render_diagram(classes, only=[core.A], cpsv=False, package=False).split("\n")
    assert '    A --> "0..*" B : p' in lines
    assert '    object "B" as B' in lines
    assert "        p" not in lines


def test_diagram_draws_a_property_without_range_as_an_attribute(shaclgen):
    core = shaclgen.CPRMV
    classes = two_classes(shaclgen, shaclgen.Property("p", "a p", datatype=XSD.string))
    lines = shaclgen.render_diagram(classes, only=[core.A], cpsv=False, package=False).split("\n")
    assert "        p : xsd:string" in lines


def test_rendering_changes_nothing(shaclgen):
    core = shaclgen.CPRMV
    classes = two_classes(shaclgen, shaclgen.Property(ranges=[core.B, EX.X]))
    before = copy.deepcopy(classes)
    shaclgen.render_classes(classes, "Title", core)
    shaclgen.render_diagram(classes, cpsv=True, package=True)
    assert classes == before


def test_a_method_property_has_its_name_in_the_diagram(shaclgen):
    """Method URIs end in /<name>, not #<name>."""
    core = shaclgen.CPRMV
    has_x = shaclgen.CPRMVMETHODS["hasX"]
    classes = {core.A: shaclgen.ClassInfo("A", "an A", properties={has_x: shaclgen.Property("hasX", "x")})}
    lines = shaclgen.render_diagram(classes, only=[core.A], cpsv=False, package=False).split("\n")
    assert "        hasX" in lines


def test_property_name_is_the_fragment_or_the_last_segment(shaclgen):
    assert shaclgen.property_name(shaclgen.CPRMV.hasPart) == "hasPart"
    assert shaclgen.property_name(shaclgen.CPRMVMETHODS["hasX"]) == "hasX"
    assert shaclgen.property_name(shaclgen.URIRef(f"{shaclgen.CPRMVMETHODS}core-api#url")) == "url"


@pytest.mark.parametrize("module, folder", [("open-regels.nl", "open-regels.nl"), ("core-api", "core.api")])
def test_a_module_readme_is_found(shaclgen, tmp_path, monkeypatch, module, folder):
    readme = tmp_path / "methods" / folder / "README.md"
    readme.parent.mkdir(parents=True)
    readme.write_text("# Title\n\nThe text.\n", encoding="utf-8")
    monkeypatch.setattr(shaclgen, "RDF_DIR", tmp_path)
    assert shaclgen.module_readme(module) == "The text.\n"


# concept schemes: the kinds of RuleMethod and the echelons (#69)

SCHEMES = """
    cprmv:Kinds a skos:ConceptScheme ; skos:prefLabel "Kinds" ; skos:definition "the kinds" .
    cprmv:Levels a skos:ConceptScheme ; skos:prefLabel "Levels" ; skos:definition "the levels" .
    cprmv:K1 a skos:Concept ; skos:inScheme cprmv:Kinds ; skos:prefLabel "K1" ; skos:definition "kind one" ;
        cprmv:refinesFrom cprmv:L1 ; cprmv:refinesTowards cprmv:L1, cprmv:L2 .
    cprmv:K2 a skos:Concept ; skos:inScheme cprmv:Kinds ; skos:prefLabel "K2" ; skos:definition "kind two" ;
        skos:broader cprmv:K1 .
    cprmv:L1 a skos:Concept ; skos:inScheme cprmv:Levels ; skos:prefLabel "L1" ; skos:definition "level one" .
    cprmv:L2 a skos:Concept ; skos:inScheme cprmv:Levels ; skos:prefLabel "L2" ; skos:definition "level two" .
"""


def schemes(shaclgen):
    return shaclgen.read_schemes(vocabulary(shaclgen, SCHEMES))


def test_a_concept_scheme_is_read_with_its_concepts(shaclgen):
    core = shaclgen.CPRMV
    read = schemes(shaclgen)
    assert set(read) == {core.Kinds, core.Levels}
    kinds = read[core.Kinds]
    assert (str(kinds.label), str(kinds.definition)) == ("Kinds", "the kinds")
    assert set(kinds.concepts) == {core.K1, core.K2}
    assert kinds.concepts[core.K2].broader == [core.K1]
    assert kinds.concepts[core.K1].refines_from == [core.L1]
    assert set(kinds.concepts[core.K1].refines_towards) == {core.L1, core.L2}


def test_a_concept_scheme_is_rendered_as_a_table_of_its_concepts(shaclgen):
    core = shaclgen.CPRMV
    text = shaclgen.render_schemes(schemes(shaclgen))
    assert "### <dfn>Kinds</dfn>\n the kinds\n" in text
    assert "| Concept | Broader | Refines from | Refines towards | Definition |" in text
    assert "| <dfn>K2</dfn> | <a>K1</a> |  |  | kind two |" in text
    assert "| <dfn>K1</dfn> |  | <a>L1</a> | " in text
    # A scheme whose concepts have no broader and refine nothing has only two columns.
    assert "### <dfn>Levels</dfn>\n the levels\n" in text
    assert "| Concept | Definition |" in text
    assert "| <dfn>L1</dfn> | level one |" in text


def test_a_concept_needs_a_label_and_a_definition(shaclgen):
    graph = vocabulary(shaclgen, SCHEMES + " cprmv:K3 a skos:Concept ; skos:inScheme cprmv:Kinds .")
    with pytest.raises(ValueError, match="#K3 has no skos:prefLabel"):
        shaclgen.render_schemes(shaclgen.read_schemes(graph))


def test_the_concept_diagram_draws_broader_and_refines(shaclgen):
    lines = shaclgen.render_concept_diagram(schemes(shaclgen)).split("\n")
    assert '    object "K1" as K1' in lines
    assert '    object "L2" as L2' in lines
    assert "    K2 --|> K1" in lines
    assert "    K1 --> L1 : refinesFrom" in lines
    assert "    K1 --> L2 : refinesTowards" in lines


def test_a_concept_scheme_needs_a_definition(shaclgen):
    graph = vocabulary(shaclgen, SCHEMES.replace(' ; skos:definition "the levels"', ""))
    with pytest.raises(ValueError, match="#Levels has no skos:definition"):
        shaclgen.render_schemes(shaclgen.read_schemes(graph))


def test_the_concept_diagram_names_a_concept_by_its_iri_and_shows_its_label(shaclgen):
    graph = vocabulary(shaclgen, SCHEMES.replace('skos:prefLabel "L1"', 'skos:prefLabel "Level one"'))
    lines = shaclgen.render_concept_diagram(shaclgen.read_schemes(graph)).split("\n")
    assert '    object "Level one" as L1' in lines
    assert "    K1 --> L1 : refinesFrom" in lines


def test_kinds_and_echelons_are_not_classes(shaclgen):
    classes = read_core(shaclgen, SCHEMES)
    assert shaclgen.CPRMV.K1 not in classes and shaclgen.CPRMV.L1 not in classes


def test_a_method_is_documented_with_its_kinds(shaclgen):
    x = shaclgen.CPRMVMETHODS.x
    _, classes = shaclgen.read_methods(
        vocabulary(shaclgen, METHOD + " m:x a cprmv:B ; cprmv:methodKind cprmv:K1, cprmv:K2 ."))
    assert set(classes[x].kinds) == {shaclgen.CPRMV.K1, shaclgen.CPRMV.K2}
    assert classes[x].parents == [shaclgen.CPRMV.B]
    classes[shaclgen.CPRMV.B] = shaclgen.ClassInfo("B", "a B")
    classes[x].kinds = [shaclgen.CPRMV.K1]
    section = shaclgen.class_section(x, classes, show_unknown_values=False)
    assert "method kind: <a>K1</a>\n" in section
    lines = shaclgen.render_diagram(classes, only=[x], cpsv=False, package=False).split("\n")
    assert "    x ..> K1 : methodKind" in lines
    assert '    object "K1" as K1' in lines


# where a method is applicable (#76)


def test_a_method_is_documented_with_where_it_is_applicable(shaclgen):
    x = shaclgen.CPRMVMETHODS.x
    nld = URIRef("http://publications.europa.eu/resource/authority/country/NLD")
    earth = URIRef("http://sws.geonames.org/6295630/")
    other = URIRef("http://example.org/area")
    _, classes = shaclgen.read_methods(vocabulary(
        shaclgen, METHOD + f" m:x <http://purl.org/dc/terms/spatial> <{nld}>, <{earth}>, <{other}> ."))
    assert set(classes[x].areas) == {nld, earth, other}
    classes[x].areas = [nld, earth, other]
    section = shaclgen.class_section(x, classes, show_unknown_values=False)
    assert (f"applicable in: [the Netherlands]({nld}), [worldwide]({earth}), [{other}]({other})\n"
            in section)


def test_a_method_without_an_area_says_nothing_about_it(shaclgen):
    x = shaclgen.CPRMVMETHODS.x
    _, classes = shaclgen.read_methods(vocabulary(shaclgen, METHOD))
    assert classes[x].areas == []
    assert "applicable in" not in shaclgen.class_section(x, classes, show_unknown_values=False)


def documented_methods(shaclgen):
    """The methods that get a section in the specification, as render_modules picks them."""
    modules, classes = shaclgen.load_methods()
    return {uri for methods in modules.values() for uri in methods if uri in classes}


def test_every_acknowledged_method_has_a_section(shaclgen):
    # #77: a method gets a section only when a method module lists it, so ten
    # acknowledged methods were named in the methods chapter by their IRI alone.
    graph = Graph()
    graph.parse(shaclgen.RDF_DIR / "cprmvmethods.ttl", format="turtle")
    acknowledged = {method for _, members in graph.subject_objects(shaclgen.CPRMVMETHODS.acknowledged)
                    for method in graph.items(members)}
    assert sorted(str(m) for m in acknowledged - documented_methods(shaclgen)) == []
