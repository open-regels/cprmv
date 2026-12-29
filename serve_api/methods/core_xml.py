from utils.constants import CPRMV, CPRMVSERVE
from SerialisationMethod import SerialisationMethod
from lxml import etree

# core serialisation method that can transform a publication that is serialised as XML into cprmv:RuleSet knowledge using a given XSL transformation
# definition stored in a file of which the name is set in the method definition knowledge (xslt property). This XSL tranformation file is contained
# within the method definition folder besides the method.ttl file.
class core_xml(SerialisationMethod):
    def get_cprmv_rule_set_from_raw_publication(self, g, raw, publication):
        cprmvMethods = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        cprmvid = publication[CPRMVSERVE["id_parts"]]['cprmvid']
        methodLabel = cprmvMethods.value(self.config, CPRMV.label)
        print(f"opening raw publication from temp file {raw}")
        xml = etree.parse(open(raw))
        print(f"transforming {methodLabel} resource into CPRMV RuleSet ...")
        print("preparing XSLT")
        ac = etree.XSLTAccessControl(read_network=False, read_file=False)
        xsl = cprmvMethods.value(self.config, CPRMVSERVE["xslt"])
        transform = etree.XSLT(
            etree.parse("./data/"+xsl), access_control=ac
        )
        print("transforming...")
        result = str(transform(xml, cprmvid=etree.XSLT.strparam(cprmvid)))
        print("Loading transformed publication into KG ...: "+result)
        g.parse(data=result, format="turtle")
        self.complete_output_of(g, xml, publication)
        return

    # The transformation gives the rule set a blank cpsv:PublicService it is the output of:
    # which service produced it, the publication does not say. A method that can tell who is
    # responsible for it, or which service produced it, adds that here (competent_authority.py).
    def complete_output_of(self, g, xml, publication):
        return
