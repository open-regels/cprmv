from Register import Register

class AcknowledgedOrganisation:

    def __init__(self, ref=''):
        self.ref = ref

# A method of kind cprmv:OrganisationRegister. /organisations reads it through Register (#80).
class OrganisationRegister(Register):

    def get_organisation_by_ruleset(self, rulesetid):
        return AcknowledgedOrganisation()

    # Another identifier of an organisation, by the scheme it is in (such as "oin"), for a
    # service register that names organisations otherwise (#80). None when the register
    # does not know it.
    def identifier_of(self, organisation_iri, scheme):
        return None

    # The IRI of the organisation that has value in scheme, or None.
    def organisation_with(self, scheme, value):
        return None
