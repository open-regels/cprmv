
class AcknowledgedOrganisation:

    def __init__(self, ref=''):
        self.ref = ref

class OrganisationRegister():

    def get_organisation_by_ruleset(self, rulesetid):
        return AcknowledgedOrganisation()
