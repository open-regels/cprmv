 # Changelog CPRMV / CPRMV API  
  
This changelog is going to be maintained starting from CPRMV / CPRMV API v0.4.0.   
Usage of earlier versions is deprecated and at own risk.   
Note that CPRMV / CPRMV API still is highly subjected to change.   

**v0.4.4**
- **The kinds of RuleMethod are no longer OWL subclasses but SKOS concepts in the new concept scheme cprmv:MethodKinds, and keep their IRIs (cprmv:AnalysisMethod, cprmv:PublicationMethod, ...). A RuleMethod states its kind or kinds with the new property cprmv:methodKind**
- **The echelons are SKOS concepts in the new concept scheme cprmv:Echelons; the class cprmv:Echelon is removed. Which echelons a kind can refine from and towards is now data on the kind (cprmv:refinesFrom, cprmv:refinesTowards) instead of one SHACL shape per subclass**
- **The SHACL shapes use core SHACL only, without SPARQL constraints or recursive shapes. They check that a method's kinds are in cprmv:MethodKinds and its echelons in cprmv:Echelons**
- **The range of cprmv:hasPart is cprmv:Rule**
- **The ReSpec documentation describes both concept schemes in chapter 3, with a diagram, and lists the kinds of each method**
- **The ReSpec documentation is built in a pinned container on any machine with Docker (sh scripts/build-spec.sh), and CI checks that what is committed is what the sources build. Text and links that the old build cut up (for example "Application Profile (CPSV-AP)" and several overheid.nl links) are whole again; the published 0.4.3 documentation is left as it is**
- **Method diagrams show the names of properties whose URI ends in /name, and the open-regels.nl module has its description in the documentation**
- **Fixes three method definitions that pointed at core-web under a wrong name, so methods built on core-api, core-rdf and operaton now inherit from it**
- **The frbr: prefix has the FRBR Core namespace with its '#', and the class is spelled frbr:Endeavour: a RuleSet is a subclass of http://purl.org/vocab/frbr/core#Endeavour and cprmv:isBasedOn a subproperty of http://purl.org/vocab/frbr/core#relatedEndeavour, instead of IRIs that FRBR Core does not have (coreEndeavor, corerelatedEndeavour)**
- **cprmv:Method is labelled "Method" instead of "Tool"**
- **The range of cprmv:hasPart is rdf:List: its value is the list of Rules, whose members cprmv:hasPartShape requires to be cprmv:Rule. With the range cprmv:Rule, SHACL validation with inference took the list node for a Rule and asked it for a cprmv:id, so the examples and the API outputs did not conform. They do now, and CI validates them**
- **A RuleSet's cprmv:isBasedOn may point at the file it was published as, typed frbr:Item, besides another RuleSet: the shapes accept either**
- **Every acknowledged method has a section in the ReSpec documentation, with its definition, kinds and area: catala, openfisca, flint, regelspraak, regelrecht, jas, regalgo, cprmvapi and core.markdown, core.python and core.yaml were named only by their IRI, because no method module listed them. frbr-sru and git are modules too. cprmvmethods:repository-overheid-nl is a method module only and no longer an acknowledged rule method; its two methods, repository-overheid-nl-bwb and repository-overheid-nl-cvdr, stay acknowledged**

**v0.4.4 CPRMV API**
- **Supports the changes in the CPRMV vocabulary version 0.4.4**
- **A published RuleSet names every kind of its method and carries the SKOS description of those kinds, so the API output validates against the SHACL shapes on its own, without cprmv.ttl**
- **The vocabulary version is written in one place, serve_api/pyproject.toml; namespaces and routes follow it**
- **The /0.4.3/methods/{name} IRIs keep resolving, answered from a frozen copy of what 0.4.3 published. The route is now /{version}/methods/{name}; an unknown version or name gives 404**
- **Unit tests for every route and method module, run offline against recorded responses from the sources, with at least 90% branch coverage per file. The image is tested in its deployment stack on every pull request, and the deployed acceptance API against the real sources after each deploy**
- **Fixes two errors in the organisation registers found by the new tests**
- **Browsers may read the API from any origin (CORS): GET and HEAD, without credentials, so clients that run in the browser, such as the CPSV editor and the PRA, can call it directly**
- **A method name answers with that method's own specification: /methods/bwb gives the bwb method instead of the BWB repository instance, and names such as roo and dso give their own description instead of nearly the whole graph. A method's cprmv:id is accepted as a name (RegelSpraak, core.api), and a name that is mentioned but not described gives 404. /methods without a name still gives all methods. /methods?method_name= answers from the current version**
- **Errors have their own HTTP status instead of 200 or 500: 400 for a request the API does not support (an unsupported format or version part of an id), 401 for a missing API key, 404 for something that does not exist, 502 when a source answers with something the API cannot use and 504 when it does not answer in time. /ref answers 404 for an unsupported reference**
- **A version part of an id that is not a number or latest gives 400, and so does a zichtdatum (z=...) in a juriconnect reference, which is not supported yet (#85)**
- **The unused as_seen_on argument of the publication methods is removed**
- **A DMN in Operaton can be referenced by the key of a decision and its version: DMN1.3_{key}_{date}_{index}, where the version is Operaton's and the date the day it was deployed. DMN1.3_{key} gives the latest version and DMN1.3_{key}_{date}_latest the latest deployed by that date; the rule set carries the id of the version found. Such a reference survives a redeploy of the model. The id by deployment and resource id is still accepted. An Operaton instance names its engine with cprmv-serve:operaton-engine-rest-url**
- **The rule sets of the JSON methods (ROO, the IOU norms) and of FMX4 validate against the SHACL shapes on their own. The JSON methods name their method with cprmv:hasMethod instead of cprmv:method (a key in cprmv-json too), state cprmv:validFrom, and give an implied service as cprmv:isOutputOf where they know none, instead of the literal "unknown". In the RDF formats the source URL under cprmv:isBasedOn is typed frbr:Item; cprmv-json keeps it as the URL. FMX4 rule sets name the fmx4 method instead of the undefined cellarfmx4**
- **/rules pages the parts of the rule (set) a path ends at: page (from 1) and page_size (1 to 500; 100 when only page is given). Every answer states the total number of parts, as total in cprmv-json and hydra:totalItems in the RDF formats. A page links to the first, previous, next and last page, as fields in cprmv-json, as a hydra:view in the RDF formats, and in a Link header. A page past the last gives 404 with the total. Without page and page_size the answer holds every part, as before**
- **/organisations lists the organisations in the instance's organisation registers, a page at a time (page, page_size; default 100, at most 500), with the total and links to the other pages. It searches by part of the name (q), one IRI (id) and the date the catalogue is valid on (valid_on, default today). Without register= it aggregates every register of kind cprmv:OrganisationRegister and lists the ones that cannot answer under skipped; register=<id> reads only those. Registers are read through their method modules only (Register.find and count); a register may declare filters of its own in its method.ttl (cprmv-serve:filter), accepted when it is the one register asked for. The ROO catalogue (roo-catalogus) answers it: ROO's list with TOOI's begin and end dates, kept in memory for an hour, with the filters type and code. In cprmv-json an entry gives id, name, type, register and a /rules path to the register's own record; the RDF formats give a hydra:Collection of one cprmv:OrganisationCatalog per register**
- **The rule set of the whole ROO register (ROO_{date}_{index}) names each organisation by its TOOI URI, in the order of those URIs, instead of item_0 … item_1448, so /rules/ROO_{date}_{index},<TOOI URI> keeps meaning the same organisation. /rules accepts a slash in its path for this**
- **/services lists the services in the instance's service registers, a page at a time, in the same way as /organisations, with organisation= (an IRI from an organisation register, or another identifier the register understands) as a generic filter. The DSO service register (dso-service-register) answers it for one organisation: it reads that organisation's rule sets from the DSO, valid on the date, and groups them by activity, one service per activity with the ids of its rule sets, kept for an hour. A TOOI URI is turned into an OIN through the organisation register the DSO method utilizes (ROO). It needs the caller's x-api-key, which it passes on: without one it is skipped, or answers 401 when asked for. In the RDF formats each service is a cpsv:PublicService in a cprmv:ServiceCatalog, with its competent authority as cv:hasCompetentAuthority. The ServiceRegister reverse lookups get_services_by_organisation and get_rulesets_by_service now answer for the DSO**
- **/organisations?id=<IRI> in an RDF format describes that one organisation as CPOV (cv:PublicOrganisation) with what its register knows beyond the generic fields (Register.describe, never for a list). For ROO: its homepage (foaf:homepage), a contact point (cv:ContactPoint with the general e-mail address, telephone number and contact form) from ROO's contact record, and its jurisdiction (dct:spatial), the country of the register**
- **New method git-service-repository, of kind ServiceRegister and PublicationMethod: it reads a service model repository, the git repository the CPSV editor publishes to (open-regels/service-repository for now), at the head of its branch, with the git program in the image; it checks for a newer commit at most every five minutes and needs no token. /rules/SC_{organisation}_{date}_{index} gives a catalog version with the description of each of its services, SC_{organisation} the one in effect today and SC_..._{date}_latest the one on a date; /rules/SC_...,{service} gives one service of it. /rules/PS_... gives a version of a service's description, as its service in the catalog version it was published in, with the newer versions as dct:isReplacedBy; PS_{organisation}_{service} gives the latest. /rules/PS_...,{rule set id} gives a rule set of that package under its own id, and /raw/PS_...,{rule set id} its original (a .dmn); /raw/PS_... gives the service model package as a zip. As a service register it answers /services from each organisation's catalog version in effect on the date, without needing organisation=, so /services without register= now lists those services too; the reverse lookups get_services_by_organisation, get_rulesets_by_service, get_service_by_ruleset and get_organisation_by_service answer for it. A catalog version is read through this method (cprmv:hasMethod): the CPSV editor that writes it is described as a tool, cprmvtools:cpsv-editor, not as a method**
- **A publication method can address more than a rule set of its own with an id (PublicationMethod.path_in_answer, complete_answer), and name the file /raw gives**
- **A rule id path in /rules and /raw may be as short as 6 characters instead of 10, so a short lineage id such as SC_pv24 can be asked for; a shorter one gives 422 as before**
- **New method module pra, with two methods of kind ExplanationMethod: pra-explanation (explanation texts in the PRA's format, each keyed by a code the decision model produces) and pra-qa (a Q&A model for a service). Both are defined, not implemented: a rule set of either is published by the method that holds it, such as git-service-repository for the explanation rule sets the CPSV editor publishes. An answer naming either now describes it with its id and method kind, so it conforms to the core shapes. New value list cprmvmethods:explanationmethods, the acknowledged explanation methods**

**v0.4.3**
- **A RuleSet is now a frbr:Endeavor as it can be a Work, Expression, Manifestation or an Item. This makes the CPRMV applicable to any of these. Note that RuleMethods may be focused on only certain types of Endeavors**
- **Adds support for the concept of method modules (that can bundle multiple methods) and documents all method modules, including the core methods, as part of the ReSpec documentation. There, links to working examples are provided.** 
- **Entirely new first two introductory chapters of the ReSpec documentation**
- **The ReSpec documentation includes generated class diagrams for each owl class**
- **Examples and link to RDF definitions in the ReSpec documentation**  
- **fixes the broken PDF variant generation of the ReSpec documentation**

**v0.4.3 CPRMV API**
- **Supports the changes in the CPRMV vocabulary version 0.4.3**
- **Adds initial and basic support for Service Register and OrganisationRegister methods**
- **Adds support for method modules: core_api, roo (an OrganisationRegister method), sttr, dso (including an implied ServiceRegister) and iou (the Norms API)**
- **Deprecated helper endpoints relating to EU Cellar are removed**
- **Description for the/rules endpoint has been shortened. It still provides a short list of examples that should work, but the more extensive documentation of how methods can be used is now contained in the ReSpec documentation**
- **Adds /raw endpoint with which the referenced unprocessed raw publication file can be retrieved as a download. The prov:wasDerivedFrom is dropped because you can now use this endpoint to access the content it was derived from. The original location this content is fetched from can be found from the method configuration. This will support using the CPRMV API as a gateway lateron**
- **Adds method_name argument to /methods endpoint with which only a single method can be selected such that only the knowledge of that method is returned**
- **Adds /0.4.3/methods variant endpoint of /methods that resolves to a single method. A method module defines methods that when listed in value lists in the ReSpec documentation will make them resolve to this for now.**

**v0.4.2 CPRMV**  
- **Adds concepts about Echelons to which RuleMethod's can be related and categorised linked to Service Management and Design Science Research**
- **Adds concpets about acknowledgements of Services and Organisations as rules in catalogs as RuleSet's published in registers forming official publication methods**
- **Improvements in respec documentation generation from the RDF specification**
- **Improved and more complete cprmv methods knowledge / value lists**
- **Adds acknowledgement of Catala as a FormalisationMethod and tooling related to it**
- **Adds acknowledgement of ALEF with RegelSpraak as a FormalisationMethod and ALEF providing a testmethod as well as webservices generated through ALEF as codification method**
- **Adds acknowledgement of OpenFisca as a FormalisationMethod and tooling related to it**
- **Adds acknowledgement of MC/DC as a testmethod (irt DMN)**
- **Adds acknowledgement of Legifrance as a publicationmethod**
- **Adds acknowledgement of DSO as a publicationmethod**
- **Adds acknowledgement of STTR as an formalisationmethod**
- **Adds acknowledgement of Normenbrief as a publication and formalisation method**
- **Adds acknowledgement of RegelRecht as an analysis, formalisation, test and publicationmethod**
- **updates URI's and documentation to mention 0.4.2 instead of 0.4.1**
- **adds improved compatibility : the SHACL shapes now do not include a recursive definition**
- **makes the output of the API validate against the cprmv SHACL shapes, which failed due to compatibility problems, but also the DMN and FMX4 methods are now made conformant (using dummy properties for the moment though)**
- **updates tests for the API output against SHACL shapes (tests in the rdf folder)** 
- **improves the npm run build script in the full-package.json to create folders if they do not exist**
- **removes old deprecated project folders: /example and /tools**

**v0.4.2 CPRMV API**
- **Refactored code base that supports the support of rule methods as separate modules**
- **Improved use of the API as mcp service**
- **Updates URI's and documentation to mention 0.4.2 instead of 0.4.1**
- **removes some old deprecated project files** 

**v0.4.1 CPRMV**  
- **Updates URI's and documentation to mention 0.4.1 instead of 0.4.0**
- **The CPRMV now defines a RuleSet to be a subclass of FRBR Work (frbroo:F1_Work) instead of an eli:LegalResource as Formalisations like business rules are not to be seen as legal resources in the context of ELI up until further notice. Note that eli:LegalResources are defined as a subclass of FRBR Work too.**
- **The CPRMV now defines the isBasedOn relation as a subProperty of frbroo:R2_is_derivative_of instead of eli:based_on. It still is also defined to be a subProperty of prov:wasDerivedFrom**
- **Documentation on properties in the ReSpec documentation**  
- **Updates the class diagram in the respec documentation to only have rectangular edges as provided through the Elk layout engine in plantuml instead of what Graphviz provides**
- **Fixes publication paths in respec document**
- **Adds PDF version of the respec (as is using pandoc, manually build and committed in the repository)**
- **updates full-package.json that also generates the pdf and runs shaclgen on top of what the normal package.json does**
- **a npm run build now also updates the files in the respec folders of the CPRMV API**

**v0.4.1 CPRMV API**
- **Updates URI's and documentation to mention 0.4.1 instead of 0.4.0**
- **extends the implementation of the /ref endpoint (partly) supports juriconnect, ELI (to EU CELLAR), CPRMV API /rules endpoint and experimental ELI style for NL references** 
- **Bugfix of internal server error when invalid arguments were included in a juriconnect reference** 
- **/cellar-by-celex endpoint : redirects to the output of CELLAR instead of giving the user a URL to CELLAR**
- **Adds a helper /cellar-by-eli endpoint, works analogous to /cellar-by-celex, but accepts ELI references (though it only matches ELI references that are explicitly linked to documents in the EU CELLAR knowledge graph, so for instance partial ELI references won't work)** 
- **Fixes a quote escaping bug for certain BWB resources** 
- **The /rules endpoint always returns a RuleSet with at least a Rule that is part of it. So also when selecting a specific subrule. This makes that certain properties tied to the RuleSet entity are always bundled**
- **The ruleset instance the /rules endpoint returns is placed in the cprmv.open-regels.nl / operaton.open-regels.nl namespace instead of the opencatalogi.open-regels.nl namespace.**
- **The /rules endpoint automatically adds a cprmv:isBasedOn property to the BWB,CVDR,FMX4 and DMN RuleSet's that refers to the original source the CPRMV API retrieves. Note that RuleSets can have multiple isBasedOn relations. A DMN RuleSet retrieved from the CPRMV API in the future could refer to both the DMN in the Operaton as well as the RuleSet (for instance a BWB document) the DMN is based on. Best is when the formalised RuleSet would include this cprmv metadata itself.**
- **The /rules endpoint now applies the optional unformatting of the definition of the first selected Rule before serializing to a requested format. Before 0.4.1 the unformat feature was only usable when the cprmv-json format was requested. Now it is also possible to do this with rdflib's 'n3' as a format for instance.**
- **The /rules endpoint now transforms and dumps json in UTF-8 encoding**
- **The possibility to retrieve DMN files is now documented with the /rules endpoint swagger docs**
- **Adds (basic) support for using the CPRMV API as MCP server (/mcp endpoint)**
   
**v0.4.0 CPRMV**  
-  **More elaborated and updated RDFS/OWL/SHACL specification of CPRMV. Adds several new classes like types of methods. Adds start for alignment with ELI.**  
-  **Changes the official cprmv URI to one that resolves to the respective documentation**  
-  **Normative section generated from RDFS/OWL/SHACL in the ReSpec documentation**  
-  **Generated class diagram in  ReSpec documentation**  
  
**v0.4.0 CPRMV API**  
-  **bugfixes around support for BWB schema (now supports circulaire’s)**  
-  **Adds /respec section hosting the respec documentation (besides the official URI) **  
-  **Adds /ref endpoint which is going to support all reference methods (but currently only implements juriconnect at a basic level)**  
-  **Allows for retrieving DMN 1.3 rulesets published in acknowledged (in value list in cprmvmethods.ttl) Operaton servers (currently only [operaton.open-regels.nl](http://operaton.open-regels.nl))**
