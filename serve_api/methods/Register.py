from utils.constants import CPRMV, CPRMVSERVE
from utils.errors import CannotAnswer

# The common interface of the register methods (OrganisationRegister, ServiceRegister) through
# which /organisations and /services read them (#80). The core knows no register: what a
# register is, where its catalogue comes from and which filters it understands, its module says.
#
# A catalogue entry is a dict with the same fields for every register:
#   id        the IRI the register gives the organisation or service
#   name      its name, or None
#   type      the IRI of its kind, or None
#   register  the id of the register method
#   rules     a /rules path to the register's own detail rule set for it, or None
#
# filters holds the generic filters, q (part of the name, any case), id (one IRI) and
# valid_on (a date), and the filters the module declares in its method.ttl
# (cprmv-serve:filter), each by name; a filter not given is absent.
class Register:

    # (entries, total): the entries offset to offset+limit of those that pass filters, in the
    # register's own order, and how many pass in all. Raises CannotAnswer when the register
    # cannot answer the request; by default a register does not list its catalogue, so a
    # register that only looks one entry up is left out of an aggregated answer, not broken.
    def find(self, filters, offset, limit):
        raise CannotAnswer("This register does not list its catalogue.")

    # How many entries pass filters. A module that can count without fetching overrides it.
    def count(self, filters):
        return self.find(filters, 0, 0)[1]

    # The id the register is asked for by (register=...): its cprmv:id.
    def register_id(self):
        kg = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        ids = sorted(str(o) for o in kg.objects(self.config, CPRMV.id))
        return ids[0] if ids else str(self.config).rsplit("/", 1)[-1]

    # Adds to graph what the register knows of one entry beyond the generic fields, about
    # member, its node: for an organisation, CPOV (cv:PublicOrganisation) such as its
    # homepage and jurisdiction. Called only for a request for one entry (id=), never for a
    # list, since it may cost calls to the source (#80). By default nothing.
    def describe(self, entry, graph, member):
        return

    # The names of the filters the module declares in its method.ttl (cprmv-serve:filter).
    def declared_filters(self):
        kg = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        return {str(kg.value(f, CPRMVSERVE["name"])) for f in kg.objects(self.config, CPRMVSERVE["filter"])}
