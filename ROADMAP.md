# Roadmap CPRMV / CPRMV API  

Note: this roadmap can change at any moment without prior notice  

Each version has a milestone on GitHub, which lists the issues it includes: [0.4.4](https://github.com/open-regels/cprmv/milestone/1), [0.4.5](https://github.com/open-regels/cprmv/milestone/2).

Expected by 31 December 2026:

**0.4.4 CPRMV**
- **To simplify the vocabulary and make it more flexible, the Echelons and RuleMethods will become soft typed using a type property** (done in v2026.12.0)
- **Add support for governance layering of CPRMV method configuration, allowing for method configuration at a local, national, eu and worldwide level** (#76)
- **Every acknowledged method is documented in the specification with its definition, kinds and area, also when it is in no method module** (#77)
- **The SHACL validation of 0.4.4 passes again (the range of cprmv:hasPart), and runs in CI** (#72)
- **Fixes small slips in the vocabulary: the frbr: namespace, the label of cprmv:Method** (items 5 and 6 of #2)

**0.4.4 CPRMV API**
- **Pagination on the /rules endpoint: a total count and a first page of N rules, and register methods that fetch their catalogues page by page** (#80)
- **/organisations and /services endpoints as aggregated views of /rules, paged in the same way** (#80)
- **The reverse lookups between organisations, services and rulesets: the services of an organisation, the rulesets of a service, and the service and competent authority of a ruleset** (#80)
- **Improvement of Operaton method to reference rulesets by their decision key, instead of references that contain two long ids that can not easily be found** (#81)
- **/methods?method_name answers with the method again** (#75)
- **Errors are answered with an HTTP status that says what went wrong (404, 401, 502, 504) instead of 200** (#67)
- **A rule set id with a version part the method does not support (such as a second date) is refused, instead of another version being served under the requested id** (#87)
- **Small fixes from the review of 0.4.4: an unsupported format answered with 200, the method file order, a default argument computed at import** (#64, #66)
- **A git method that reads a service model repository, the git repository the CPSV editor publishes service descriptions, their catalog versions and their rule sets to, as a service register and a publication** (#113)
- **The PRA's explanation methods, pra-explanation and pra-qa, of kind ExplanationMethod, for the explanation rule sets the CPSV editor publishes** (#115)

Expected by 31 January 2027:

**0.4.5 CPRMV**
- **Add acknowledgement of methods not yet in the CPRMV standard but contained in the inventory: https://legal-technology-09ea24.gitlab.io/typologie.html, translated to english**
- **Adds acknowledgement of PNA Group's iKnow as a AnalysisMethod (mainly as tooling) from which DMN's can be exported**
- **Improvement of DMN13 method to interpret DMN knowledgesource information as cprmv:isBasedOn references**
- **Add acknowledgement of more methods**
- **The PDF of the specification looks like the HTML, without content off the page** (#70)

**0.4.5 CPRMV API**
- **Adds that the API properly and always references to a service (which can be an unknown however) but with always the right competent authority (for all supported methods)** (#80)
- **Support for utilizing organisation and product and services catalog information within references in the /rules endpoint**
- **While the CPRMV-API will soft type RuleMethods, in the CPRMV API different types of RuleMethods will keep their own class implementation**
- **Add support of more methods like Catala, RegelSpraak, OpenFisca, LegiFrance, MC/DC**
- **Support for automatically determining :isBasedOn relations using ref2link**
- **Support for utilizing :isBasedOn relations within references in the /rules endpoint. It should be possible to refer to all rulesets based on a given ruleset and vice versa**
- **Support for a zichtdatum (date of sight): the rule set valid on a given date as it was known on a second date, for BWB first and for other methods where their sources allow it; juriconnect references with z use it** (#85)
- **The MCP tool for /ref works for juriconnect and ELI references** (#79)
- **The remaining findings from documenting v0.4.3** (#2)
- **Housekeeping of dependencies and CI: unused dependencies, a Semgrep scan that survives a fork pull request, uv instead of pip-tools to be decided** (#4, #48, #55)

Expected Q1 2027:

**0.4.6 CPRMV**
-  **Support for Dutch parliamentary documents that are officially published and the linkage of rulesets that relate to them using the :isBasedOn relation**
-  **Adds example of a fully traceable piece of law, from parliament  to execution of formalised rules (Article 7a of the Dutch Old Age Pension law)**
-  **Adds example of a fully traceable piece of law, from parliament to execution of formalised rules (Home Battery Subsidy Flevoland)**
-  **Adds example of a fully traceable piece of law, from parliament to execution of formalised rules (Normenbrief)**
-  **Adds example of a fully traceable piece of law, from parliament to execution of formalised rules (a selected service basd on a single STTR published in the DSO)**

**0.4.6 CPRMV API**
- **Support for Dutch parliamentary documents that are officially published and the linkage of rulesets that relate to them using the :isBasedOn relation**
- **Adds a caching feaure to the CPRMV API. RuleSets requested for can be cached and fetched from this cache. One can request recaching a RuleSet**
- **Adds the possibility to determin a need for recaching so new versions are automatically fetched and chached when there are new versions of a RuleSet (if the request is not already specifically requesting a specific version in time).**
- **Adds some easy caching settings with which memory/disk usage can be controlled**
- **Adds the use of CPRMV API as publishing node from which RuleSets in a backoffice can be retrieved through the CPRMV API. The CPRMV API then automatically can be registered as a publication respository in relation to a single organisation for which the API is hosted and gives access to RuleSets of (the organisation is held to be the competent authority of these RuleSets)**
- **Adds supports of signing the Rulesets using a key tied to the competent authority so it's authenticity can be validated when the CPRMV API is used as publishing node**
- **Improves security**
- **Search over large lists of rulesets, offloaded to the systems behind the methods: where a source pages and searches itself (the DSO does), the method passes that on; an indexing service such as the Linked Data Explorer / TriplyDB becomes a CPRMV method of its own. A store for indexes is optional and not tied to TriplyDB, so the CPRMV API keeps working outside the IOU** (#80)

Later:

**CPRMV / CPRMV API**
- **BPMN as a method: BPMN process descriptions served as rule sets, with references to the decisions they call, so the CPSV editor can cite them next to DMNs. Processes on the IOU's Operaton are deployed under a tenant, so this needs the tenant settled in the method instance** (#83)
