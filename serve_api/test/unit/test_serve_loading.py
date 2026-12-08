"""Method loading at start-up, the mounted MCP app, and the start-up helpers."""
from pathlib import Path

from fastapi.testclient import TestClient

from ...src import serve
from ...src.serve import CPRMVMETHODS, app, get_acknowledged_methods, get_method_config, load_methods


def test_the_acknowledged_rule_methods_are_listed():
    methods = get_acknowledged_methods(CPRMVMETHODS.rulemethods)
    assert CPRMVMETHODS["repository-overheid-nl-bwb"] in methods
    assert get_acknowledged_methods(CPRMVMETHODS.rulemethods) is methods  # cached


def test_the_config_of_a_known_method():
    assert get_method_config("repository_overheid_nl_bwb") == CPRMVMETHODS["repository-overheid-nl-bwb"]


def test_an_unknown_method_has_no_config():
    assert get_method_config("no_such_method") is None


def test_every_implemented_method_is_loaded():
    loaded = load_methods()
    assert {"repository_overheid_nl_bwb", "repository_overheid_nl_cvdr", "eucellar_fmx4", "dso"} <= set(loaded)
    assert set(loaded) == set(app.cprmvmethods)


def test_the_mcp_app_is_mounted():
    with TestClient(app) as client:
        response = client.post("/mcp/", json={}, headers={"Accept": "application/json, text/event-stream"})
    assert response.status_code != 404


def test_the_ssl_context_works_without_the_bundled_certificate(monkeypatch):
    monkeypatch.setattr(serve, "_BUNDLED_INTERMEDIATE", Path("/nonexistent/certificate.crt"))
    assert serve._build_ssl_context() is not None


def test_the_method_knowledge_can_be_replaced_and_extended(monkeypatch):
    monkeypatch.setattr(app, "cprmvsettings", dict(app.cprmvsettings))
    replaced = serve.set_CPRMVMETHODSKG("./data/cprmv.ttl", additive=False)
    size = len(replaced)
    extended = serve.set_CPRMVMETHODSKG("./data/cprmvmethods.ttl")
    assert extended is replaced and len(extended) > size
