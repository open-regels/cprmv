import competent_authority
from frbr_sru import frbr_sru, FRBR_SRU
from bwb import bwb
from cvdr import cvdr
from utils.constants import CPRMVSERVE

OVERHEID = "http://standaarden.overheid.nl/owms/terms/"
DCTERMS = "http://purl.org/dc/terms/"


class repository_overheid_nl_bwb(frbr_sru, bwb):

    # The ministry responsible for the law, as the SRU record names it today
    # (overheid:authority): the BWB toestand itself names only the minister who signed it.
    def complete_output_of(self, g, xml, publication):
        names = self.authorities(publication)
        competent_authority.attach(
            g, [competent_authority.find(self, name, "Ministerie", "ministerie van") for name in names])

    def authorities(self, publication):
        kg = self.app.cprmvsettings["CPRMVMETHODS_KG"]
        url_format = kg.value(self.config, FRBR_SRU["url"])
        if url_format is None:
            return []
        # The authority of the version asked for: valid on its own date, which is stable,
        # and not on today, which made the request differ every day.
        parts = publication[CPRMVSERVE["id_parts"]]
        parts = {**parts, "valid-on": parts.get("date") or self.today()}
        record = self.sru_record(str(url_format).format_map(parts))
        if record is None:
            return []
        return [e.text.strip() for e in record.iter(f"{{{OVERHEID}}}authority") if e.text and e.text.strip()]


class repository_overheid_nl_cvdr(frbr_sru, cvdr):

    # The organisation that made the regulation: dcterms:creator in the publication's own
    # metadata, its scheme the kind (overheid:Gemeente, overheid:Provincie, ...).
    def complete_output_of(self, g, xml, publication):
        found = []
        for creator in xml.iter(f"{{{DCTERMS}}}creator"):
            name = (creator.text or "").strip()
            if not name:
                continue
            kind, prefix = competent_authority.CVDR_KINDS.get(creator.get("scheme"), (None, None))
            found.append(competent_authority.find(self, name, kind, prefix))
        competent_authority.attach(g, found)
