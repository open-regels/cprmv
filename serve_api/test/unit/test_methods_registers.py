"""The service and organisation registers: what they acknowledge by default."""
import sys

from ...src.serve import app


def test_the_service_register_defaults_acknowledge_nothing():
    register = sys.modules["ServiceRegister"].ServiceRegister
    assert register.get_service_by_ruleset(None, "x").ref == ""
    assert register.get_organisation_by_service(None, None).ref == ""
    assert register.get_services_by_organisation(None, None) == []
    assert register.get_rulesets_by_service(None, None) == []


def test_the_organisation_register_default_acknowledges_nothing():
    assert sys.modules["OrganisationRegister"].OrganisationRegister().get_organisation_by_ruleset("x").ref == ""


def test_roo_acknowledges_no_organisation_by_ruleset():
    assert app.cprmvmethods["roo"].get_organisation_by_ruleset("x").ref == ""


def test_dso_acknowledges_no_services_or_rulesets_by_lookup():
    register = app.cprmvmethods["dso_service_register"]
    assert register.get_services_by_organisation(None) == []
    assert register.get_rulesets_by_service(None) == []
