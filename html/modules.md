# CPRMV Method Modules


## regelspraak (method module)




### <dfn>RegelSpraak</dfn>
 # ALEF RegelSpraak

The alef-regelspraak method is a formalisation method that can be used within the ALEF IDE by the Dutch national tax authority.
It is to some extend analogous to RuleSpeak and defines a controlled Dutch natural language.


subclass of: <a>RuleMethod</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


method kind: <a>FormalisationMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.RegelSpraak.png' alt='class diagram RegelSpraak' /><figcaption>class diagram RegelSpraak</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## bwb (method module)

The bwb method is the official analysis and serialisation method for legal rulesets defined by Dutch national government organisations focused on the structure and presentation thereof. It also specifies how to refer to rulesets using a BWB id which is to be used within the Juriconnect reference method. BWB is based on Akoma Ntoso and XML serialisation.

See method repository-overheid-nl fore more information



### <dfn>bwb</dfn>
 zie: https://www.overheid.nl/sites/default/files/wetten/Procedurehandboek_BWB_3.7.pdf and https://www.overheid.nl/sites/default/files/pdf/Handleiding%2BSRU%2BBWB.pdf


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>RuleMethod</a>


subclass of: <a>core.xml</a>


method kind: <a>AnalysisMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.bwb.png' alt='class diagram bwb' /><figcaption>class diagram bwb</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## catala (method module)

The catala method is a well known formalisation method originating in France. It typically uses Markdown to serialise formal rules expressed in the catala language along with explanatory content.



### <dfn>Catala</dfn>
 See https://catala-lang.org


subclass of: <a>RuleMethod</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


method kind: <a>FormalisationMethod</a>


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.Catala.png' alt='class diagram Catala' /><figcaption>class diagram Catala</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## cprmvapi (method module)

The cprmvidpath method is the CPRMV API's default reference method

This reference method is defined for support within API's that serve CPRMV metadated publications of which the CPRMV API is a reference implementation and therefor it is definied in the cprmv-serve namespace.



### <dfn>cprmvapi</dfn>
 CPRMV API functions as a Reference resolver but to enable this harbours it's own way of referencing (rule id path). Also it allows for additional functionality on top of what methods like juriconnect and eli offer


subclass of: <a>RuleMethod</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


method kind: <a>ReferenceMethod</a>


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.cprmvapi.png' alt='class diagram cprmvapi' /><figcaption>class diagram cprmvapi</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## cvdr (method module)

The cvdrmethod is the official analysis and serialisation method for legal rulesets defined by Dutch local governments focused on the structure and presentation thereof. It also specifies how to refer to rulesets using a CVDR id which is to be used within the Juriconnect reference method. CVDR is based on Akoma Ntoso and XML serialisation.

See method repository-overheid-nl fore more information



### <dfn>cvdr</dfn>
 zie: https://www.overheid.nl/sites/default/files/pdf/Handleiding%2BSRU%2BBWB.pdf


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>RuleMethod</a>


subclass of: <a>core.xml</a>


method kind: <a>AnalysisMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.cvdr.png' alt='class diagram cvdr' /><figcaption>class diagram cvdr</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## dmn13 (method module)

The DMN 1.3 method is a well known formalisation method by the OMG Group to express Decision Models. 
It typically uses XML as a serialisation format.



### <dfn>dmn13</dfn>
 see https://www.omg.org/spec/DMN/1.3/About-DMN


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>RuleMethod</a>


subclass of: <a>core.xml</a>


method kind: <a>FormalisationMethod</a>


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.dmn13.png' alt='class diagram dmn13' /><figcaption>class diagram dmn13</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## sttr (method module)

The STTR method is a formalisation method based on DMN used within the Dutch environment law domain (Digitaal Stelsel Omgevingswet (DSO)). See https://iplo.nl/digitaal-stelsel/aansluiten/standaarden/sttr-imtr/ for more information.



### <dfn>sttr</dfn>
 see https://iplo.nl/digitaal-stelsel/aansluiten/standaarden/sttr-imtr/


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>RuleMethod</a>


subclass of: <a>core.xml</a>


method kind: <a>FormalisationMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.sttr.png' alt='class diagram sttr' /><figcaption>class diagram sttr</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## eli (method module)

The eli method is a well known reference method at EU level conforming to the ELI standard.



### <dfn>elinl</dfn>
 Experimental ELI for BWB and CVDR (Dutch standards)


subclass of: <a>RuleMethod</a>


method kind: <a>ReferenceMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.elinl.png' alt='class diagram elinl' /><figcaption>class diagram elinl</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>elifmx4</dfn>
 ELI references to Formex 4 documents in EU CELLAR


subclass of: <a>RuleMethod</a>


method kind: <a>ReferenceMethod</a>


applicable in: [the European Union](http://publications.europa.eu/resource/authority/country/EUR)


<figure id='concepts'><img src='./media/class.elifmx4.png' alt='class diagram elifmx4' /><figcaption>class diagram elifmx4</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## eucellar-fmx4 (method module)




### <dfn>eucellar-fmx4</dfn>
 see: ... 


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>core.web</a>


subclass of: <a>fmx4</a>


applicable in: [the European Union](http://publications.europa.eu/resource/authority/country/EUR)


<figure id='concepts'><img src='./media/class.eucellar-fmx4.png' alt='class diagram eucellar-fmx4' /><figcaption>class diagram eucellar-fmx4</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## flint (method module)

The flint method is a analysis and formalisation method that focuses on norm engineering in which the expression of norms is developed in a methodical way such that legal rule expressions as well as formalized rule expressions are kept fully synchronised.



### <dfn>Calculemus / FLINT</dfn>
 zie: https://normativesystems.gitlab.io/knowledge-modeling/documentation-website/docs/


subclass of: <a>RuleMethod</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


method kind: <a>AnalysisMethod</a>


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.Calculemus / FLINT.png' alt='class diagram Calculemus / FLINT' /><figcaption>class diagram Calculemus / FLINT</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## fmx4 (method module)

The fmx4 method is a well known analysis and serialisation method for, though mostly focused on the presentation of, legal ruleset's used by the EU's publication office. It typically serialises rules in a specific Akomo Ntoso compatible XML based format.



### <dfn>fmx4</dfn>
 see: ... 


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>RuleMethod</a>


subclass of: <a>core.xml</a>


method kind: <a>AnalysisMethod</a>


applicable in: [the European Union](http://publications.europa.eu/resource/authority/country/EUR)


<figure id='concepts'><img src='./media/class.fmx4.png' alt='class diagram fmx4' /><figcaption>class diagram fmx4</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## frbr-sru (method module)

The frbr-sru method is a well known analysis and publication method focusing on the finding, identification, selection and retrieval of bibliographic information and its users through the FRBR vocabulary issued by IFLA (International Federation of Library Associations and Institutions) as well as the SRU (Search/Retrieve via URL) open web protocol created by the Library of Congress for systems for search an retrieval of bilbiographic information. 

Many existing publication methods are based on FRBR and/or SRU. The methods eucellar, ELI and repository.overheid.nl are examples of such.
Also note that the CPRMV itself currently defines a RuleSet in terms of FRBR (a RuleSet is a F1_Work).

In the context of CPRMV this publication method defines a set of properties which allows an API serving CPRMV metadated publications to extract key information from SRU responses. The CPRMV API is a reference implementation for this.



### <dfn>FRBR SRU</dfn>
 


subclass of: <a>core.web</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.FRBR SRU.png' alt='class diagram FRBR SRU' /><figcaption>class diagram FRBR SRU</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |
| url |   | 0..1 | The URL the SRU REST service can be accessed. |
| response-publication-location-term-namespace |   | 0..1 | The namespace for the term in the SRU response that indicates the web location the publication can be retrieved from. |
| response-publication-location-term |   | 0..1 | The term name in the SRU response that indicates the web location the publication can be retrieved from. |
| response-from-date-term-namespace |   | 0..1 | The namespace for the term in the SRU response that indicates the date from which the publication to be retrieved is valid. |
| response-from-date-term |   | 0..1 | The term name in the SRU response that indicates the date from which the publication to be retrieved is valid. |



## git (method module)

The git method is a well known base publication method for the publication of rulesets in git repositories.



### <dfn>git-service-repository</dfn>
 A git repository of service model packages as the CPSV editor publishes them: the versions of an organisation's service catalog (SC_...), the versions of a service's description (PS_...), and the rule sets the services own. A rule set in a package is addressed through its description version: PS_...,{rule set id}.


subclass of: <a>RuleMethod</a>


subclass of: <a>Git</a>


method kind: <a>ServiceRegister</a>


method kind: <a>PublicationMethod</a>


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.git-service-repository.png' alt='class diagram git-service-repository' /><figcaption>class diagram git-service-repository</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>Git</dfn>
 Public Git repository as ruleset publication repository


subclass of: <a>core.web</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.Git.png' alt='class diagram Git' /><figcaption>class diagram Git</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## jas (method module)

The jas method is a analysis method that focuses on a methodical and standardized semantic analysis of legal rulesets in natural language using a judicial analysis scheme as laid out in the book: Wetsnalyse



### <dfn>Law Analysis / JAS</dfn>
 zie: https://regels.overheid.nl/standaarden/wetsanalyse


subclass of: <a>RuleMethod</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


method kind: <a>AnalysisMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.Law Analysis / JAS.png' alt='class diagram Law Analysis / JAS' /><figcaption>class diagram Law Analysis / JAS</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## juriconnect (method module)

The juriconnect method is a well known Dutch reference method.



### <dfn>juriconnect</dfn>
 Juriconnect (not fully supported yet)


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>RuleMethod</a>


method kind: <a>ReferenceMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.juriconnect.png' alt='class diagram juriconnect' /><figcaption>class diagram juriconnect</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## open-regels.nl (method module)

open-regels.nl is the development environment for CPRMV, the CPRMV API, and the IOU software stack.



### <dfn>norms-backend.linkeddata.open-regels.nl</dfn>
 zie open-regels.nl


subclass of: <a>iou-norms</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.norms-backend-linkeddata-open-regels-nl.png' alt='class diagram norms-backend.linkeddata.open-regels.nl' /><figcaption>class diagram norms-backend.linkeddata.open-regels.nl</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>operaton.open-regels.nl</dfn>
 zie open-regels.nl


subclass of: <a>iou-operaton</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.operaton-open-regels-nl.png' alt='class diagram operaton.open-regels.nl' /><figcaption>class diagram operaton.open-regels.nl</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## openfisca (method module)

The openfisca method is a well known formalisation, testing and publication method.



### <dfn>OpenFisca</dfn>
 see https://openfisca.org


subclass of: <a>RuleMethod</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


method kind: <a>FormalisationMethod</a>


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.OpenFisca.png' alt='class diagram OpenFisca' /><figcaption>class diagram OpenFisca</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## operaton (method module)

The Operaton method is a well known execution as well as publication method for BPMN process and DMN decision models.
It can be combined with the dmn13 method as such.



### <dfn>Operaton</dfn>
 DMN decision models in an Operaton engine. A rule set is a DMN file, referenced by the key of a decision in it and the version of that key (DMN1.3_{key}_{date}_{index}), or by its deployment and resource id. An instance names its engine with cprmv-serve:operaton-engine-rest-url.


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>core.web</a>


subclass of: <a>dmn13</a>


subclass of: <a>RuleMethod</a>


method kind: <a>ExecutionMethod</a>


applicable in: [worldwide](http://sws.geonames.org/6295630/)


<figure id='concepts'><img src='./media/class.Operaton.png' alt='class diagram Operaton' /><figcaption>class diagram Operaton</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## pra (method module)

The PRA (Persoonlijke Regelingen Assistent, https://github.com/open-regels/pra) is an app that shows people which government schemes fit their situation, checks them against the official decision rules, and explains the outcome. This module defines its two explanation methods, both of kind ExplanationMethod: explanation texts keyed by the codes a decision model produces (pra-explanation), and a Q&A model for a service (pra-qa). The CPSV editor publishes rule sets of both next to a service's decision model, in the service's package in a service model repository. Neither method has a publication of its own: such a rule set is published by the method that holds it, today git-service-repository.



### <dfn>pra-binding</dfn>
 A decision binding in the PRA's format (pra:DecisionBinding): which decision of a decision model the PRA evaluates, and what fills each of its inputs, a field the person answers, a constant or a value of the system. Each field is a cprmv:Rule whose cprmv:id is the field's id. The rule set is cprmv:isBasedOn the decision model. Temporary, until CPRMV has a method of its own for bindings.


subclass of: <a>RuleMethod</a>


method kind: <a>ExecutionMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.pra-binding.png' alt='class diagram pra-binding' /><figcaption>class diagram pra-binding</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>pra-qa</dfn>
 A Q&A model for a public service in the PRA's format, in one language: the questions people ask about the service, with their answers, based on its rules.


subclass of: <a>RuleMethod</a>


method kind: <a>ExplanationMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.pra-qa.png' alt='class diagram pra-qa' /><figcaption>class diagram pra-qa</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>pra-explanation</dfn>
 Explanation texts in the PRA's format, in one language. Each part is a cprmv:Rule whose cprmv:id is a code the decision model produces (a reason, a missing data item, an action, a sub-decision) and whose cprmv:definition is the text. The rule set and its parts are cprmv:isBasedOn the decision model and its decisions.


subclass of: <a>RuleMethod</a>


method kind: <a>ExplanationMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.pra-explanation.png' alt='class diagram pra-explanation' /><figcaption>class diagram pra-explanation</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## digitaal-stelsel-omgevingswet (method module)




### <dfn>dso-service-register</dfn>
 DSO functioneleStructuurRef can be seen as (sub)services. As service register, the rulesetid is tied to one specific functioneleStructuurRef as well as organisation responsible for the rules.


subclass of: <a>RuleMethod</a>


subclass of: <a>core.api</a>


subclass of: <a>core.json</a>


method kind: <a>ServiceRegister</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.dso-service-register.png' alt='class diagram dso-service-register' /><figcaption>class diagram dso-service-register</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>dso</dfn>
 see https://iplo.nl/digitaal-stelsel/


subclass of: <a>core.api</a>


subclass of: <a>sttr</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.dso.png' alt='class diagram dso' /><figcaption>class diagram dso</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## register-overheids-organisaties (method module)




### <dfn>roo-catalogus</dfn>
 see https://organisaties.overheid.nl


subclass of: <a>RuleMethod</a>


subclass of: <a>core.api</a>


subclass of: <a>core.json</a>


method kind: <a>OrganisationRegister</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.roo-catalogus.png' alt='class diagram roo-catalogus' /><figcaption>class diagram roo-catalogus</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>roo-uri</dfn>
 see https://organisaties.overheid.nl


subclass of: <a>RuleMethod</a>


subclass of: <a>core.api</a>


subclass of: <a>core.json</a>


method kind: <a>OrganisationRegister</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.roo-uri.png' alt='class diagram roo-uri' /><figcaption>class diagram roo-uri</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>roo</dfn>
 see https://organisaties.overheid.nl


subclass of: <a>RuleMethod</a>


subclass of: <a>core.api</a>


subclass of: <a>core.json</a>


method kind: <a>OrganisationRegister</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.roo.png' alt='class diagram roo' /><figcaption>class diagram roo</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## regalgo (method module)

RegAlgo is an (experimental) french formalisation and codification method to express a set of rules (seen as an algorithm) directly in  Python code.



### <dfn>RegAlgo</dfn>
 An (experimental) French formalisation and codification method to express a set of rules (seen as an algorithm) directly in Python code.


subclass of: <a>RuleMethod</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


method kind: <a>FormalisationMethod</a>


applicable in: [France](http://publications.europa.eu/resource/authority/country/FRA)


<figure id='concepts'><img src='./media/class.RegAlgo.png' alt='class diagram RegAlgo' /><figcaption>class diagram RegAlgo</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## regelrecht (method module)

RegelRecht is an experimental Dutch project (https://regelrecht.rijks.app). It uses a specific github repository to publish rulesets, defined by experts in an AI augmented way. It defines a RegelRecht "Law format" formalisation method as such. This regelrecht method is a specialisation of the generic git publication method referring to this project specific github repository. It also forms formalisation method (which within RegelRecht is called "Law format": https://regelrecht.rijks.app/concepts/law-format).



### <dfn>RegelRecht git repository</dfn>
 zie https://regelrecht.rijks.app


subclass of: <a>Git</a>


subclass of: [https://cprmv.open-regels.nl/0.4.4/methods/module](https://cprmv.open-regels.nl/0.4.4/methods/module)


subclass of: <a>RuleMethod</a>


method kind: <a>FormalisationMethod</a>


method kind: <a>ExecutionMethod</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.RegelRecht git repository.png' alt='class diagram RegelRecht git repository' /><figcaption>class diagram RegelRecht git repository</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## iou (method module)

**Supported Rule Set Formats:**

1. **Operaton server at operaton.open-regels.nl, by decision key (preferred):**
 - Format: `DMN1.3_{key}_{date}_{index}`, where `{key}` is the key of the decision in Operaton (the DMN's decision id), `{index}` is Operaton's version of that key and `{date}` the day that version was deployed (Dutch time)
 - `DMN1.3_{key}` gives the latest version, and `DMN1.3_{key}_{date}_latest` the latest version deployed on or before `{date}`. The rule set gets the id of the version found, with its date and version, so a reference can be pinned to it
 - A version with another date than its deployment date gives 404, naming the right id
 - Keys may contain `_` and `R`. Only decisions deployed without a tenant are found
 - Example: `DMN1.3_RONL_BijstandsnormBedragen_2025-09-05_1`
 - Fetches from: https://operaton.open-regels.nl/

   A key stays the same when a model is deployed again, so a reference by key survives a redeploy. Give a decision a meaningful id before publishing it: a modeler default such as `Decision_01ofdqx` makes a poor key.

2. **Operaton server at operaton.open-regels.nl, by deployment and resource id:**
 - Format: `DMN1.3_{deploymentid}R{resourceid}_{date}_{index}` (A date and index must be provided but are not used)
 - Example: `DMN1.3_e62cb254-0e74-11f1-a5e9-f68ed60940f5Re62cb255-0e74-11f1-a5e9-f68ed60940f5_2026-01-01_1, LiteralExpression_2021`
 - Fetches from: https://operaton.open-regels.nl/

3. **IOU Norms API at open-regels.nl:**
 - Format: `IOU-NORMS_{rulesetid}_{date}_{index}` (A date and index must be provided but are not used)
 - Example: `IOU-NORMS_BWBR0015703_2026-01-01_1`
 - Fetches from: http://operaton.open-regels.nl/



### <dfn>iou-operaton</dfn>
 zie open-regels.nl


subclass of: <a>Operaton</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.iou-operaton.png' alt='class diagram iou-operaton' /><figcaption>class diagram iou-operaton</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>iou-norms</dfn>
 Sets of Norms from IOU Norms API V2 based on legal rules or Norm change announcement publications ahead of changes in legal rules


subclass of: <a>core.api</a>


subclass of: <a>core.json</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.iou-norms.png' alt='class diagram iou-norms' /><figcaption>class diagram iou-norms</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



## repository-overheid-nl (method module)

The repository.overheid.nl method is an official Dutch publication method (a web repository for official publications) for legal rulesets that are the output of the BWB and CVDR methods.

**Supported Rule Set Id formats:**

1. **BWB (Dutch Law Repository):**
- Format: `{BWB_ID}_{DATE}_{INDEX}` : retrieves the specific indicated version published on the given date with given index number
- Example: `BWBR0015703_2025-07-01_0` ([open with CPRMV API /rules endpoint](/rules/BWBR0015703_2025-07-01_0),[open with CPRMV API /raw endpoint](/raw/BWBR0015703_2025-07-01_0))
- Format: `{BWB_ID}_{DATE}_latest` : Retrieves the version valid on the date specified
- Example: `BWBR0015703_2025-07-02_latest`
- Format: `{BWB_ID}` : Retrieves the version valid on the current day
- Example: `BWBR0015703`
- Fetches from: https://repository.officiele-overheidspublicaties.nl/bwb/

2. **CVDR (Dutch Municipal Regulations):**
- Format: `{CVDR_ID}_{INDEX}` : retrieves the specific indicated with the given index number
- Example: `CVDR712517_1`
- Format: `{CVDR_ID}_{DATE}_latest` : Retrieves the version valid on the date specified
- Example: `CVDR712517_2025-07-02_latest`
- Format: `{CVDR_ID}` : Retrieves the version valid on the current day
- Example: `CVDR712517`
- Fetches from: https://repository.officiele-overheidspublicaties.nl/cvdr/



### <dfn>repository.overheid.nl-cvdr</dfn>
 zie repository.overheid.nl


subclass of: <a>FRBR SRU</a>


subclass of: <a>cvdr</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.repository-overheid-nl-cvdr.png' alt='class diagram repository.overheid.nl-cvdr' /><figcaption>class diagram repository.overheid.nl-cvdr</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



### <dfn>repository.overheid.nl-bwb</dfn>
 zie repository.overheid.nl


subclass of: <a>FRBR SRU</a>


subclass of: <a>bwb</a>


applicable in: [the Netherlands](http://publications.europa.eu/resource/authority/country/NLD)


<figure id='concepts'><img src='./media/class.repository-overheid-nl-bwb.png' alt='class diagram repository.overheid.nl-bwb' /><figcaption>class diagram repository.overheid.nl-bwb</figcaption></figure>
properties:


| Property | Type/Range | Cardinality | Definition |
| --- | --- | --- | --- |



