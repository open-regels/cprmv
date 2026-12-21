IOU is a set of middleware solutions in development for organizations comprising of a Operaton DMN server, a CPSV Editor, Linked Data Explorer, IOU API's, a Dashboard behind a Keycloack login and a CPRMV API. See https://iou-architectuur.open-regels.nl/nl/. 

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
