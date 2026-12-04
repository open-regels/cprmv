# Custom script for generating normative ReSpec documentation (markdown and plantuml)
# from RDFS/OWL/SHACL definitions.
#
# Note that this script has been created only for CPRMV and only supports standards as far as
# is neccesary for CPRMV

import io
import json
import re
import sys
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph, Namespace, BNode
from rdflib.term import URIRef
from rdflib.namespace import RDF, RDFS, OWL, SH, XSD, split_uri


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

def write_text(path, content):
    """UTF-8 with LF on every machine, so the build gives the same files everywhere."""
    path.write_text(content, encoding="utf-8", newline="\n")


def load_method_module(graph, path):
    """Add a method module's method.ttl to the graph; False if the module has none.

    Some modules are only a README. A file that exists but does not parse stops the
    build: the specification would silently lose the module.
    """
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


@dataclass(frozen=True)
class ReadRules:
    """What differs between reading the core vocabulary and reading the methods."""

    # Read the classes and properties in the CPRMV namespace.
    core_terms: bool
    # rdfs:range counts when it is NOT one of the classes read (and not from OWL);
    # when False, only when it is one of them. True came with commit edb6e63, and is why
    # hasPart has no range: no shape gives it one. To be fixed where the specification
    # is rebuilt, because it changes the output.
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


def warn(message):
    print(f"Warning: {message}", file=sys.stderr)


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
            for range_uri in as_list(graph, graph.value(uri, RDFS.range)):
                if rules.ranges_outside_classes:
                    counts = range_uri not in classes and range_uri not in OWL
                else:
                    counts = range_uri in classes
                if counts:
                    add_range(prop, range_uri, rules)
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
            methods[uri] = info
    return modules, methods


def load_core():
    """The classes of the CPRMV vocabulary itself."""
    graph = Graph()
    graph.parse(RDF_DIR / "cprmv.ttl", format="turtle")
    graph.parse(RDF_DIR / "cprmv.shacl.ttl", format="turtle")
    classes = read_classes(graph, CORE_RULES)
    read_properties(graph, classes, CORE_RULES)
    read_shapes(graph, classes, CORE_RULES)
    return classes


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


def genmd(classes, out='ch03.md', title='CPRMV Specification', namespace=CPRMV):
    page = io.StringIO()
    with redirect_stdout(page):
        print(f"# {title}\n\n")
        for c in classes.keys():
            if c not in namespace:
                continue
            if URIRef(c) in CPRMV:
                print(f"### <dfn>{URIRef(c).fragment}</dfn>\n {definition_of(c, classes)}\n\n")
            else:
                print(f"### <dfn>{label_of(c, classes)}</dfn>\n {definition_of(c, classes)}\n\n")
            if classes[c].parents:
                for pc in classes[c].parents:
                    if pc in classes.keys():
                        print(f"subclass of: <a>{label_of(pc, classes)}</a>\n\n")
                    elif URIRef(pc) in CPRMV:
                        print(f"subclass of: <a>{URIRef(pc).fragment}</a>\n\n")
                    else:
                        print(f"subclass of: [{pc}]({pc})\n\n")
            print(f"<figure id='concepts'><img src='./media/class.{label_of(c, classes).replace('.','-').replace('_','-')}.png' alt='class diagram {label_of(c, classes)}' /><figcaption>class diagram {label_of(c, classes)}</figcaption></figure>")
            print("properties:\n\n")
            print("| Property | Type/Range | Cardinality | Definition |")
            print("| --- | --- | --- | --- |")
            for p in classes[c].properties:
                prop = classes[c].properties[p]
                label = f'unknown, no SKOS.prefLabel for property {p}' if prop.label is None else prop.label
                definition = f'unknown, no SKOS.definition for property{p}' if prop.definition is None else prop.definition
                if prop.ranges:
                    rangeclasses = ','.join(' ' + (label_of(r, classes) if r in classes else r) for r in prop.ranges)
                elif prop.datatype is not None:
                    rangeclasses = prop.datatype.replace(str(XSD), 'xsd:')
                else:
                    rangeclasses = ' '
                print(f"| {label} | {rangeclasses} | {prop.cardinality()} | {definition} |")
                for value in prop.values:
                    if value in classes:
                        print(f"| | | | <a>{label_of(value, classes)}</a> |")
                    else:
                        print(f"| | | | <a>{value}</a> |")
            print('\n\n')
    write_text(HTML_DIR / out, page.getvalue())

def genmethodsmd(classes, out='ch03.md', title='CPRMV Specification', namespace=CPRMV, modules=[]):
    page = io.StringIO()
    with redirect_stdout(page):
        print(f"# {title}\n\n")
        for m in modules.keys():
            mns, mname = split_uri(m)
            defaultvalue = ''
            try:
                # This misses open-regels.nl, whose folder has a '-'. To be fixed where
                # the specification is rebuilt: it adds that README to modules.md.
                readme = RDF_DIR / 'methods' / mname.replace('-','.') / 'README.md'
                defaultvalue = ''.join(readme.read_text(encoding='utf-8').splitlines(keepends=True)[2:])
            except FileNotFoundError:
                defaultvalue = ''
            modulesectionwritten = False
            for c in modules[m]:
                if c not in namespace:
                    continue
                if c not in classes:
                    continue
                if modulesectionwritten == False:
                    print(f"## {mname} (method module)\n\n{defaultvalue}\n\n")
                    modulesectionwritten = True
                if URIRef(c) in CPRMV:
                    print(f"### <dfn>{URIRef(c).fragment}</dfn>\n {definition_of(c, classes)}\n\n")
                else:
                    print(f"### <dfn>{label_of(c, classes)}</dfn>\n {definition_of(c, classes)}\n\n")
                if classes[c].parents:
                    for pc in classes[c].parents:
                        if pc in classes.keys():
                            print(f"subclass of: <a>{label_of(pc, classes)}</a>\n\n")
                        elif URIRef(pc) in CPRMV:
                            print(f"subclass of: <a>{URIRef(pc).fragment}</a>\n\n")
                        else:
                            print(f"subclass of: [{pc}]({pc})\n\n")
                print(f"<figure id='concepts'><img src='./media/class.{label_of(c, classes).replace('.','-').replace('_','-')}.png' alt='class diagram {label_of(c, classes)}' /><figcaption>class diagram {label_of(c, classes)}</figcaption></figure>")
                print("properties:\n\n")
                print("| Property | Type/Range | Cardinality | Definition |")
                print("| --- | --- | --- | --- |")
                for p in classes[c].properties:
                    prop = classes[c].properties[p]
                    label = f'unknown, no SKOS.prefLabel for property {p}' if prop.label is None else prop.label
                    definition = f'unknown, no SKOS.definition for property{p}' if prop.definition is None else prop.definition
                    if prop.ranges:
                        rangeclasses = ','.join(' ' + (label_of(r, classes) if r in classes else r) for r in prop.ranges)
                    elif prop.datatype is not None:
                        rangeclasses = prop.datatype.replace(str(XSD), 'xsd:')
                    else:
                        rangeclasses = ' '
                    print(f"| {label} | {rangeclasses} | {prop.cardinality()} | {definition} |")
                    for value in prop.values:
                        if value in classes:
                            print(f"| | | | <a>{label_of(value, classes)}</a> |")
                print('\n\n')
    write_text(HTML_DIR / out, page.getvalue())

def genpuml(
    classes,
    out='puml/overview.puml',
    classhierarchy=[],
    drawnonlyfrom={ CPRMV.refinesFrom : CPRMV.RuleMethod, CPRMV.refinesTowards : CPRMV.RuleMethod, CPRMV.isOutputOf : URIRef("http://purl.org/vocab/cpsv#PublicService")},
    includeCPSV=True,
    wrapInPackage=True
    ):
    page = io.StringIO()
    with redirect_stdout(page):
        print('```puml')
        print('@startuml')
        print('!pragma layout elk')
        print('left to right direction')
        print('')
        if wrapInPackage:
            print('package cprmv {')
        rels = ''
        infocus = []
        require_objects = []
        included_objects = []
        for h in classhierarchy:
            for c in classes.keys():
                if str(h).startswith("*"):
                    if str(c).endswith(str(h)[1:]):
                        infocus.append(c)
                elif c == h:
                    infocus.append(c)
        for c in classes.keys():
            if len(infocus) > 0 and c not in infocus:
                continue
            cns, cname = split_uri(URIRef(c))
            cnameobj = cname.replace('.','_').replace('-','_')
            if classes[c].parents:
                for pc in classes[c].parents:
                    if pc in classes.keys():
                        parentns, parentname = split_uri(URIRef(pc))
                        parentnameobj = parentname.replace('.','_').replace('-','_')
                        if parentname not in require_objects:
                            require_objects.append(parentname)
                        rels = rels + f"    {cnameobj} --|> {parentnameobj}\n"
            included_objects.append(cname)
            print(f"    object \"{cname}\" as {cnameobj} {{")
            for p in classes[c].properties:
                prop = classes[c].properties[p]
                if not prop.ranges:
                    t = ''
                    if prop.datatype is not None:
                        t = prop.datatype.replace(str(XSD), " : xsd:")
                    print(f"        {URIRef(p).fragment}{t}")
                else:
                    for rangeclass in prop.ranges:
                        rns, rname = split_uri(URIRef(rangeclass))
                        rnameobj = rname.replace('.','_').replace('-','_')
                        if p in drawnonlyfrom and c != drawnonlyfrom[p]:
                           continue
                        cardinality = f" \"{prop.cardinality()}\""
                        rels = rels + f"    {cnameobj} -->{cardinality} {rnameobj} : {URIRef(p).fragment}\n"
                        if rname not in require_objects:
                            require_objects.append(rname)
            print("    }")
        for obj in require_objects:
            if obj not in included_objects:
                objname = obj.replace('.','_').replace('-','_')
                print(f"    object \"{obj}\" as {objname}")
        print(rels)
        if wrapInPackage:
            print('}')
        if includeCPSV:
            print(CPSVAP3_2_0_PUML)
            print(CPRMV_CPSV_PUML)
        print('@enduml')
        print('```')
    write_text(HTML_DIR / out, page.getvalue())

def genpumlforallclasses(classes):
    for c in classes.keys():
        ns, name = split_uri(c)
        name = name.replace('.','-').replace('_','-')
        if ns in [CPRMV, CPRMVMETHODS, CPRMVSERVE]:
            genpuml(classes, out=f"puml/class.{name}.puml", classhierarchy=[c], includeCPSV=False, wrapInPackage=False)

def main():
    classes = load_core() # CPRMV namespace, chapter 3
    genpuml(classes, classhierarchy=[CPRMV.RuleSet, CPRMV.Rule, CPRMV.Instrument, CPRMV.Method, CPRMV.RuleMethod])
    genpuml(classes, out='puml/echelons-and-methods.puml', classhierarchy=["*Echelon", "*Method"], includeCPSV=False)
    genpumlforallclasses(classes)
    genmd(classes)
    modules, mclasses = load_methods() # CPRMV Methods / Serve API namespaces, chapter 4 and 5
    genpumlforallclasses(mclasses | classes)
    moduleclasses = {} # classes referenced in cprmvmethod:module's
    methodnsclasses = {} # classes not referenced in cprmvmethod:module's
    for c in mclasses.keys():
        for m in modules.keys():
            if c in modules[m]:
                moduleclasses[c] = mclasses[c]
    for c in mclasses.keys():
        if c not in moduleclasses:
            methodnsclasses[c] = mclasses[c]
    genmd(methodnsclasses | classes, 'methods.md', "CPRMV Methods", CPRMVMETHODS)
    genmethodsmd(moduleclasses, 'modules.md', "CPRMV Method Modules", CPRMVMETHODS, modules)
    genmethodsmd(moduleclasses, 'api.md', "CPRMV API", CPRMVSERVE, modules)


if __name__ == "__main__":
    main()
