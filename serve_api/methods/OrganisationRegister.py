from Register import Register

class AcknowledgedOrganisation:

    def __init__(self, ref=''):
        self.ref = ref

# A method of kind cprmv:OrganisationRegister. /organisations reads it through Register (#80).
class OrganisationRegister(Register):

    def get_organisation_by_ruleset(self, rulesetid):
        return AcknowledgedOrganisation()
