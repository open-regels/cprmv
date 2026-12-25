# Generates the normative part of the ReSpec documentation from the vocabulary.
#
# Reads   ../rdf/<version>/ : cprmv.ttl, cprmv.shacl.ttl, cprmvmethods.ttl and
#         methods/*/method.ttl and README.md; <version> is the one in package.json.
# Writes  ch03.md, methods.md, modules.md and api.md, and the PlantUML sources in puml/.
#
# The kinds of RuleMethod and the echelons are SKOS concepts in two concept schemes, not
# classes (#69): ch03.md ends with a table per scheme, a method is documented with its
# cprmv:methodKind, and echelons-and-methods.puml draws the concepts.
#
# It supports RDFS, OWL, SKOS and SHACL only as far as CPRMV needs. The tests are in test/ and
# compare the result with the committed files: python -m pytest html/test

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph, Namespace, BNode
from rdflib.term import URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, OWL, SH, XSD, split_uri


def read_version(package_json):
    """The vocabulary version the specification is built for."""
    version = json.loads(package_json.read_text(encoding="utf-8"))["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError(f"{package_json}: version {version!r} is not of the form x.y.z")
    return version


HTML_DIR = Path(__file__).resolve().parent
VERSION = read_version(HTML_DIR / "package.json")
RDF_DIR = HTML_DIR.parent / "rdf" / VERSION

SKOS = Namespace('http://www.w3.org/2004/02/skos/core#')
CPRMV = Namespace(f'https://standaarden.open-regels.nl/standards/cprmv/{VERSION}#')
CPRMVMETHODS = Namespace(f'https://cprmv.open-regels.nl/{VERSION}/methods/')
CPRMVBASE = Namespace(f'https://standaarden.open-regels.nl/standards/cprmv/{VERSION}/')
CPRMVSERVE = Namespace(f'https://cprmv.open-regels.nl/{VERSION}/serve-api/')

CPSVAP3_2_0_PUML = """

package "cpsv-ap v3.2.0 (relevant part)" as cpsv-ap {
    object "cpsv-ap:Rule" as cpsvrule
    object "cpsv-ap:PublicService" as service
    service "0..*" -u-> cpsvrule : follows

    object "frbroo:F1_Work" as frbrooWork
    object "eli:LegalResource" as legalresource
    frbrooWork <|-- legalresource
    legalresource <-[dotted]- "0..*" cpsvrule : implements
    object "cv:output" as output
    service "0..*" -l-> output : produces
    object "dcat:dataset" as dcat
    output --> "0..*" dcat : isPartOf
    object "cv:Event" as event
    object "cv.LifeEvent" as lifeevent
    lifeevent -u-|> event
    service <-- event : hasRelatedService
    service --> event : isGroupedBy

    object "cv:PublicOrganisation" as organisation
    service --> "1..*" organisation : hasCompetentAuthority

    service "0..*" --> service : requires
    service "0..*" --> service : related
}

"""

CPRMV_CPSV_PUML = """

RuleSet --> "1..1" frbrooWork : isBasedOn
RuleSet  -[dotted]-> service : "isOutputOf"
output <|--  RuleSet
frbrooWork <|--  RuleSet
"""

# Properties whose arrows are drawn from one class only, to keep the diagrams readable.
DRAWN_ONLY_FROM = {
    CPRMV.refinesFrom: CPRMV.RuleMethod,
    CPRMV.refinesTowards: CPRMV.RuleMethod,
    CPRMV.isOutputOf: URIRef("http://purl.org/vocab/cpsv#PublicService"),
}


def warn(message):
    print(f"Warning: {message}", file=sys.stderr)


def write_text(path, content):
    """UTF-8 with LF on every machine, so the build gives the same files everywhere."""
    path.write_text(content, encoding="utf-8", newline="\n")


def load_method_module(graph, path):
    """Add a method module's method.ttl to the graph; False if the module has none.

    Some modules are only a README. A file that exists but does not parse stops the
    build: the specification would silently lose the module.
    """
    if not path.parent.is_dir():
        warn(f"{path.parent} does not exist, so the specification lacks this module")
    if not path.exists():
        return False
    try:
        graph.parse(path, format="turtle")
    except Exception as error:  # rdflib raises several unrelated types
        raise ValueError(f"{path} is not valid Turtle: {error}") from error
    return True


@dataclass
class Property:
    """A property as it is used on one class."""

    label: str | None = None
    definition: str | None = None
    ranges: list[URIRef] = field(default_factory=list)
    datatype: URIRef | None = None
    min_count: int | None = None
    max_count: int | None = None
    values: list = field(default_factory=list)  # what the class itself has for it
    # rdfs:range to one of the classes read, used when no shape gives a class or a datatype.
    declared_ranges: list[URIRef] = field(default_factory=list)

    def cardinality(self):
        """Without counts in a shape: optional, and only a property with a range repeats."""
        default_max = "*" if self.ranges else 1
        return (
            f"{0 if self.min_count is None else self.min_count}"
            f"..{default_max if self.max_count is None else self.max_count}"
        )


@dataclass
class ClassInfo:
    """A class of the vocabulary, or a method."""

    label: str | None = None
    definition: str | None = None
    parents: list[URIRef] = field(default_factory=list)
    properties: dict[URIRef, Property] = field(default_factory=dict)
    kinds: list[URIRef] = field(default_factory=list)  # a method's cprmv:methodKind
    areas: list[URIRef] = field(default_factory=list)  # where a method is applicable: dct:spatial


@dataclass
class Concept:
    """A concept in a concept scheme: a kind of RuleMethod, or an echelon."""

    label: str | None = None
    definition: str | None = None
    broader: list[URIRef] = field(default_factory=list)
    refines_from: list[URIRef] = field(default_factory=list)
    refines_towards: list[URIRef] = field(default_factory=list)


@dataclass
class Scheme:
    """A concept scheme of the vocabulary, with its concepts."""

    label: str | None = None
    definition: str | None = None
    concepts: dict[URIRef, Concept] = field(default_factory=dict)


@dataclass(frozen=True)
class ReadRules:
    """What differs between reading the core vocabulary and reading the methods."""

    # Read the classes and properties in the CPRMV namespace.
    core_terms: bool
    # True: an rdfs:range outside the classes read (and not from OWL) counts as it is,
    # and one of the classes read only when no shape gives the property a class or a
    # datatype (hasPart's case; the shapes say more precisely what isBasedOn points to).
    # False: rdfs:range counts only when it is one of the classes read.
    ranges_outside_classes: bool
    # A shape may add a property that has no rdfs:domain among the classes read.
    shapes_add_properties: bool
    # Read the classes inside sh:or.
    read_or: bool
    # List each range once.
    unique_ranges: bool


CORE_RULES = ReadRules(
    core_terms=True,
    ranges_outside_classes=True,
    shapes_add_properties=True,
    read_or=True,
    unique_ranges=True,
)
METHOD_RULES = ReadRules(
    core_terms=False,
    ranges_outside_classes=False,
    shapes_add_properties=False,
    read_or=False,
    unique_ranges=False,
)


def as_list(graph, node):
    """The members of an RDF list or an owl:unionOf, last one first; or the node itself."""
    if node is None or node == RDF.nil:
        return []
    if isinstance(node, BNode):
        items = as_list(graph, graph.value(node, RDF.rest))
        items.extend(as_list(graph, graph.value(node, RDF.first)))
        items.extend(as_list(graph, graph.value(node, OWL.unionOf)))
        if items:
            return items
    return [node]


def last(graph, subject, predicate):
    """The last value rdflib returns: of several labels, the one that is used."""
    value = None
    for value in graph.objects(subject, predicate):
        pass
    return value


def read_class(graph, uri):
    return ClassInfo(
        label=last(graph, uri, SKOS.prefLabel),
        definition=last(graph, uri, SKOS.definition),
        parents=list(graph.objects(uri, RDFS.subClassOf)),
    )


def read_property(graph, uri):
    return Property(label=last(graph, uri, SKOS.prefLabel), definition=last(graph, uri, SKOS.definition))


def warn_if_undocumented(uri, info):
    if info.label is None:
        warn(f"{uri} does not define a skos:prefLabel")
    if info.definition is None:
        warn(f"{uri} does not define a skos:definition")


def list_member_property(graph, path):
    """The property P of a shape path ( P [ sh:zeroOrMorePath rdf:rest ] rdf:first ), or None.

    That path reaches the members of the RDF list that P points to (cprmv:hasPartShape).
    """
    if not isinstance(path, BNode):
        return None
    steps = list(graph.items(path))
    if len(steps) != 3 or not isinstance(steps[0], URIRef) or steps[2] != RDF.first:
        return None
    if graph.value(steps[1], SH.zeroOrMorePath) != RDF.rest:
        return None
    return steps[0]


def list_member_classes(graph, uri):
    """The classes the shapes give the members of the list that property uri points to."""
    return [cls
            for shape in graph.subjects(SH.path, None)
            if list_member_property(graph, graph.value(shape, SH.path)) == uri
            for cls in graph.objects(shape, SH["class"])]


def add_declared_ranges(graph, uri, prop, classes, rules):
    """The rdfs:range of the property, as far as the rules show ranges.

    A range of rdf:List counts as the class of the list's members, as a shape gives it:
    cprmv:hasPart points to a list of cprmv:Rule (#72).
    """
    for range_uri in as_list(graph, graph.value(uri, RDFS.range)):
        if range_uri == RDF.List:
            for member in list_member_classes(graph, uri):
                if member in classes:
                    prop.declared_ranges.append(member)
            continue
        if not rules.ranges_outside_classes:
            if range_uri in classes:
                add_range(prop, range_uri, rules)
        elif range_uri in classes:
            prop.declared_ranges.append(range_uri)
        elif range_uri not in OWL:
            add_range(prop, range_uri, rules)


def add_range(prop, uri, rules):
    if not (rules.unique_ranges and uri in prop.ranges):
        prop.ranges.append(uri)


def read_classes(graph, rules):
    """Everything declared as an owl:Class, without its properties."""
    classes = {}
    for uri in graph.subjects(RDF.type, OWL.Class):
        if uri in CPRMV and not rules.core_terms:
            continue
        classes[uri] = read_class(graph, uri)
        warn_if_undocumented(uri, classes[uri])
    return classes


def read_properties(graph, classes, rules):
    """Put every owl:ObjectProperty on the classes in its rdfs:domain."""
    for uri in graph.subjects(RDF.type, OWL.ObjectProperty):
        if uri in CPRMV and not rules.core_terms:
            continue
        for domain in as_list(graph, graph.value(uri, RDFS.domain)):
            if domain not in classes:
                continue
            prop = read_property(graph, uri)
            warn_if_undocumented(uri, prop)
            add_declared_ranges(graph, uri, prop, classes, rules)
            prop.values = as_list(graph, graph.value(domain, uri))
            classes[domain].properties[uri] = prop


def read_shapes(graph, classes, rules):
    """Add the counts, datatypes and classes that the SHACL shapes give."""
    for shape in graph.subjects(RDF.type, SH.NodeShape):
        target = graph.value(shape, SH.targetClass)
        if target not in classes:
            continue
        properties = classes[target].properties
        for constraint in graph.objects(shape, SH.property):
            path = graph.value(constraint, SH.path)
            if path is None or isinstance(path, BNode):  # complex paths are not supported
                continue
            if path not in properties:
                if not rules.shapes_add_properties:
                    continue
                properties[path] = read_property(graph, path)
                # A property only a shape names (dct:spatial) still has the range the
                # vocabulary states for it.
                add_declared_ranges(graph, path, properties[path], classes, rules)
            prop = properties[path]
            min_count = last(graph, constraint, SH.minCount)
            max_count = last(graph, constraint, SH.maxCount)
            datatype = last(graph, constraint, SH.datatype)
            if min_count is not None:
                prop.min_count = int(min_count)
            if max_count is not None:
                prop.max_count = int(max_count)
            if datatype is not None:
                prop.datatype = datatype
            for value in graph.objects(constraint, SH["class"]):
                for uri in as_list(graph, value):
                    if rules.core_terms or uri in classes:
                        add_range(prop, uri, rules)
            if rules.read_or:
                for alternatives in graph.objects(constraint, SH["or"]):
                    for alternative in as_list(graph, alternatives):
                        for uri in graph.objects(alternative, SH["class"]):
                            add_range(prop, uri, rules)
    for info in classes.values():
        for prop in info.properties.values():
            if not prop.ranges and prop.datatype is None:
                for uri in prop.declared_ranges:
                    add_range(prop, uri, rules)


def read_methods(graph):
    """The method modules with their methods, and the methods as classes.

    A method is documented as a class, with defaults for what it does not define.
    """
    modules = {}
    methods = {}
    for module in graph.subjects(RDF.type, CPRMVMETHODS.module):
        modules[module] = []
        for uri in as_list(graph, graph.value(module, CPRMVMETHODS.hasMethods)):
            modules[module].append(uri)
            local_name = graph.namespace_manager.compute_qname(uri)[2]
            info = read_class(graph, uri)
            if info.label is None:
                info.label = graph.value(uri, CPRMV.id, default=local_name)
            if info.definition is None:
                info.definition = graph.value(uri, CPRMV.comment, default=local_name)
            if not info.parents:
                info.parents = list(graph.objects(uri, RDF.type))
            info.kinds = list(graph.objects(uri, CPRMV.methodKind))
            info.areas = list(graph.objects(uri, DCTERMS.spatial))
            methods[uri] = info
    return modules, methods


def read_schemes(graph):
    """The concept schemes in the CPRMV namespace, each with its concepts."""
    schemes = {}
    for uri in graph.subjects(RDF.type, SKOS.ConceptScheme):
        if uri not in CPRMV:
            continue
        scheme = Scheme(label=last(graph, uri, SKOS.prefLabel), definition=last(graph, uri, SKOS.definition))
        warn_if_undocumented(uri, scheme)
        for concept in graph.subjects(SKOS.inScheme, uri):
            scheme.concepts[concept] = Concept(
                label=last(graph, concept, SKOS.prefLabel),
                definition=last(graph, concept, SKOS.definition),
                broader=list(graph.objects(concept, SKOS.broader)),
                refines_from=list(graph.objects(concept, CPRMV.refinesFrom)),
                refines_towards=list(graph.objects(concept, CPRMV.refinesTowards)),
            )
        schemes[uri] = scheme
    return schemes


def load_core():
    """The classes of the CPRMV vocabulary itself, and its concept schemes."""
    graph = Graph()
    graph.parse(RDF_DIR / "cprmv.ttl", format="turtle")
    graph.parse(RDF_DIR / "cprmv.shacl.ttl", format="turtle")
    classes = read_classes(graph, CORE_RULES)
    read_properties(graph, classes, CORE_RULES)
    read_shapes(graph, classes, CORE_RULES)
    return classes, read_schemes(graph)


def load_methods():
    """The method modules, and the classes and methods outside the CPRMV namespace."""
    graph = Graph()
    for name in ("cprmv.ttl", "cprmv.shacl.ttl", "cprmvmethods.ttl"):
        graph.parse(RDF_DIR / name, format="turtle")
    # Before the modules are added: a class in a method.ttl is documented only if its
    # module lists it as a method.
    classes = read_classes(graph, METHOD_RULES)
    for module in graph.objects(CPRMVBASE.methods, OWL.imports):
        folder = graph.namespace_manager.compute_qname(module)[2].replace("core-", "core.")
        load_method_module(graph, RDF_DIR / "methods" / folder / "method.ttl")
    modules, methods = read_methods(graph)
    classes |= methods
    read_properties(graph, classes, METHOD_RULES)
    read_shapes(graph, classes, METHOD_RULES)
    return modules, classes


def label_of(uri, classes):
    if classes[uri].label is None:
        raise ValueError(f"{uri} has no skos:prefLabel, so it cannot be documented")
    return classes[uri].label


def definition_of(uri, classes):
    if classes[uri].definition is None:
        raise ValueError(f"{uri} has no skos:definition, so it cannot be documented")
    return classes[uri].definition


def property_rows(prop_uri, prop, classes, *, show_unknown_values):
    """The table row of a property, followed by one row for every value the class has."""
    label = f"unknown, no SKOS.prefLabel for property {prop_uri}" if prop.label is None else prop.label
    definition = f"unknown, no SKOS.definition for property{prop_uri}" if prop.definition is None else prop.definition
    if prop.ranges:
        ranges = ",".join(f" {label_of(uri, classes) if uri in classes else uri}" for uri in prop.ranges)
    elif prop.datatype is not None:
        ranges = prop.datatype.replace(str(XSD), "xsd:")
    else:
        ranges = " "
    rows = [f"| {label} | {ranges} | {prop.cardinality()} | {definition} |"]
    for value in prop.values:
        if value in classes:
            rows.append(f"| | | | <a>{label_of(value, classes)}</a> |")
        elif show_unknown_values:
            rows.append(f"| | | | <a>{value}</a> |")
    return rows


# The names of the areas the methods are applicable in (#76): EU authority tables, and
# GeoNames' Earth for worldwide. Another area is shown as its IRI.
AREA_NAMES = {
    URIRef("http://publications.europa.eu/resource/authority/country/NLD"): "the Netherlands",
    URIRef("http://publications.europa.eu/resource/authority/country/FRA"): "France",
    URIRef("http://publications.europa.eu/resource/authority/country/EUR"): "the European Union",
    URIRef("http://sws.geonames.org/6295630/"): "worldwide",
}


def diagram_name(name):
    """The name of a class in the file name of its diagram."""
    return name.replace(".", "-").replace("_", "-")


def class_section(uri, classes, *, show_unknown_values):
    """The Markdown section of one class: definition, parents, diagram and properties."""
    info = classes[uri]
    label = label_of(uri, classes)
    title = uri.fragment if uri in CPRMV else label
    lines = [f"### <dfn>{title}</dfn>\n {definition_of(uri, classes)}\n\n"]
    for parent in info.parents:
        if parent in classes:
            lines.append(f"subclass of: <a>{label_of(parent, classes)}</a>\n\n")
        elif parent in CPRMV:
            lines.append(f"subclass of: <a>{parent.fragment}</a>\n\n")
        else:
            lines.append(f"subclass of: [{parent}]({parent})\n\n")
    for kind in info.kinds:
        lines.append(f"method kind: <a>{kind.fragment}</a>\n\n")
    if info.areas:
        areas = ", ".join(f"[{AREA_NAMES.get(area, area)}]({area})" for area in info.areas)
        lines.append(f"applicable in: {areas}\n\n")
    caption = f"class diagram {label}"
    lines.append(
        f"<figure id='concepts'><img src='./media/class.{diagram_name(label)}.png' alt='{caption}' />"
        f"<figcaption>{caption}</figcaption></figure>"
    )
    lines.append("properties:\n\n")
    lines.append("| Property | Type/Range | Cardinality | Definition |")
    lines.append("| --- | --- | --- | --- |")
    for prop_uri, prop in info.properties.items():
        lines.extend(property_rows(prop_uri, prop, classes, show_unknown_values=show_unknown_values))
    lines.append("\n\n")
    return "\n".join(lines) + "\n"


def render_classes(classes, title, namespace):
    """A chapter with the classes in a namespace."""
    sections = [class_section(uri, classes, show_unknown_values=True) for uri in classes if uri in namespace]
    return f"# {title}\n\n\n" + "".join(sections)


def concept_label(uri, concepts):
    if concepts[uri].label is None:
        raise ValueError(f"{uri} has no skos:prefLabel, so it cannot be documented")
    return concepts[uri].label


def render_schemes(schemes):
    """A section per concept scheme: a table of its concepts.

    The columns for broader concepts and for the echelons refined from and towards are
    shown only when a concept of the scheme has them.
    """
    every_concept = {uri: c for scheme in schemes.values() for uri, c in scheme.concepts.items()}

    def links(uris):
        return ", ".join(f"<a>{concept_label(u, every_concept) if u in every_concept else u}</a>" for u in uris)

    text = ""
    for uri, scheme in schemes.items():
        concepts = scheme.concepts.values()
        broader = any(c.broader for c in concepts)
        refines = any(c.refines_from or c.refines_towards for c in concepts)
        header = ["Concept"] + (["Broader"] if broader else []) \
            + (["Refines from", "Refines towards"] if refines else []) + ["Definition"]
        if scheme.definition is None:
            raise ValueError(f"{uri} has no skos:definition, so it cannot be documented")
        lines = [f"### <dfn>{uri.fragment}</dfn>\n {scheme.definition}\n\n",
                 "concepts:\n\n",
                 "| " + " | ".join(header) + " |",
                 "|" + " --- |" * len(header)]
        for concept_uri, concept in scheme.concepts.items():
            cells = [f"<dfn>{concept_label(concept_uri, every_concept)}</dfn>"]
            if concept.definition is None:
                raise ValueError(f"{concept_uri} has no skos:definition, so it cannot be documented")
            if broader:
                cells.append(links(concept.broader))
            if refines:
                cells += [links(concept.refines_from), links(concept.refines_towards)]
            cells.append(str(concept.definition))
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("\n\n")
        text += "\n".join(lines) + "\n"
    return text


def render_concept_diagram(schemes):
    """A PlantUML diagram of the concept schemes: broader concepts and what kinds refine."""
    every_concept = {uri: c for scheme in schemes.values() for uri, c in scheme.concepts.items()}
    lines = ["```puml", "@startuml", "!pragma layout elk", "left to right direction", ""]
    arrows = []
    for uri, scheme in schemes.items():
        lines.append(f'package "{uri.fragment}" {{')
        for concept_uri, concept in scheme.concepts.items():
            # The alias comes from the IRI, as the arrows' do; the label is only the text.
            name = alias(local_name(concept_uri))
            lines.append(f'    object "{concept_label(concept_uri, every_concept)}" as {name}')
            arrows += [f"    {name} --|> {alias(local_name(b))}" for b in concept.broader]
            arrows += [f"    {name} --> {alias(local_name(e))} : refinesFrom" for e in concept.refines_from]
            arrows += [f"    {name} --> {alias(local_name(e))} : refinesTowards" for e in concept.refines_towards]
        lines.append("}")
    lines.extend(arrows)
    lines.extend(["", "@enduml", "```"])
    return "\n".join(lines) + "\n"


def module_readme(module_name):
    """The README of a method module without its title, or nothing.

    The folder is named as the module (open-regels.nl), or with '.' for '-' (core.api).
    """
    for folder in dict.fromkeys((module_name, module_name.replace("-", "."))):
        readme = RDF_DIR / "methods" / folder / "README.md"
        if readme.exists():
            return "".join(readme.read_text(encoding="utf-8").splitlines(keepends=True)[2:])
    return ""


def render_modules(modules, classes, title, namespace):
    """A chapter with the methods in a namespace, grouped by module."""
    text = f"# {title}\n\n\n"
    for module, methods in modules.items():
        documented = [uri for uri in methods if uri in namespace and uri in classes]
        if not documented:
            continue
        name = split_uri(module)[1]
        text += f"## {name} (method module)\n\n{module_readme(name)}\n\n\n"
        text += "".join(class_section(uri, classes, show_unknown_values=False) for uri in documented)
    return text


def local_name(uri):
    return split_uri(uri)[1]


def property_name(uri):
    """The name of a property in a diagram: the part after '#', or else after the last '/'."""
    return uri.fragment or uri.rstrip("/").rsplit("/", 1)[-1]


def alias(name):
    """A class name as PlantUML accepts it for an object."""
    return name.replace(".", "_").replace("-", "_")


def matches(uri, pattern):
    """A pattern is a class, or '*' and the end of its URI."""
    return uri.endswith(pattern[1:]) if pattern.startswith("*") else uri == pattern


def render_diagram(classes, *, only=(), cpsv, package):
    """A PlantUML diagram of the classes that match a pattern in only; without a match, of all.

    cpsv adds the relevant part of CPSV-AP; package draws a box around the CPRMV classes.
    """
    drawn = [uri for uri in classes if any(matches(uri, pattern) for pattern in only)] or list(classes)
    lines = ["```puml", "@startuml", "!pragma layout elk", "left to right direction", ""]
    if package:
        lines.append("package cprmv {")
    arrows = []
    targets = []  # classes an arrow points to
    for uri in drawn:
        name = local_name(uri)
        for parent in classes[uri].parents:
            if parent in classes:
                targets.append(local_name(parent))
                arrows.append(f"    {alias(name)} --|> {alias(local_name(parent))}")
        for kind in classes[uri].kinds:
            targets.append(local_name(kind))
            arrows.append(f"    {alias(name)} ..> {alias(local_name(kind))} : methodKind")
        lines.append(f'    object "{name}" as {alias(name)} {{')
        for prop_uri, prop in classes[uri].properties.items():
            if not prop.ranges:
                datatype = "" if prop.datatype is None else prop.datatype.replace(str(XSD), " : xsd:")
                lines.append(f"        {property_name(prop_uri)}{datatype}")
            elif DRAWN_ONLY_FROM.get(prop_uri, uri) == uri:
                for range_uri in prop.ranges:
                    target = local_name(range_uri)
                    targets.append(target)
                    arrows.append(f'    {alias(name)} --> "{prop.cardinality()}" {alias(target)} : {property_name(prop_uri)}')
        lines.append("    }")
    names = {local_name(uri) for uri in drawn}
    for target in dict.fromkeys(targets):  # each once, in the order they were met
        if target not in names:
            lines.append(f'    object "{target}" as {alias(target)}')
    lines.extend(arrows)
    lines.append("")
    if package:
        lines.append("}")
    if cpsv:
        lines.extend([CPSVAP3_2_0_PUML, CPRMV_CPSV_PUML])
    lines.extend(["@enduml", "```"])
    return "\n".join(lines) + "\n"


def write_class_diagrams(classes):
    """One diagram for every class or method in the CPRMV namespaces."""
    for uri in classes:
        namespace, name = split_uri(uri)
        if namespace in (str(CPRMV), str(CPRMVMETHODS), str(CPRMVSERVE)):
            diagram = render_diagram(classes, only=[uri], cpsv=False, package=False)
            write_text(HTML_DIR / "puml" / f"class.{diagram_name(name)}.puml", diagram)


def main():
    if not RDF_DIR.is_dir():  # rdflib takes a missing C:/... path for a URL and says so
        raise FileNotFoundError(f"{RDF_DIR} does not exist; the version is the one in {HTML_DIR / 'package.json'}")
    core, schemes = load_core()
    overview = [CPRMV.RuleSet, CPRMV.Rule, CPRMV.Instrument, CPRMV.Method, CPRMV.RuleMethod]
    write_text(HTML_DIR / "puml" / "overview.puml", render_diagram(core, only=overview, cpsv=True, package=True))
    write_text(HTML_DIR / "puml" / "echelons-and-methods.puml", render_concept_diagram(schemes))
    write_text(
        HTML_DIR / "ch03.md",
        render_classes(core, "CPRMV Specification", CPRMV) + render_schemes(schemes),
    )

    modules, methods = load_methods()
    write_class_diagrams(methods | core)
    in_a_module = {uri for uris in modules.values() for uri in uris}
    listed = {uri: info for uri, info in methods.items() if uri in in_a_module}
    unlisted = {uri: info for uri, info in methods.items() if uri not in in_a_module}
    write_text(HTML_DIR / "methods.md", render_classes(unlisted | core, "CPRMV Methods", CPRMVMETHODS))
    write_text(HTML_DIR / "modules.md", render_modules(modules, listed, "CPRMV Method Modules", CPRMVMETHODS))
    write_text(HTML_DIR / "api.md", render_modules(modules, listed, "CPRMV API", CPRMVSERVE))


if __name__ == "__main__":
    main()
