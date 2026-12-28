"""Shared fixtures: every test runs behind the recorded sources (test/sources.py)."""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from ..src import serve  # noqa: F401  (loads the method modules into sys.modules)
from .sources import RecordedSources, UnrecordedRequest

FIXTURES = Path(__file__).resolve().parent / "fixtures"

# The method modules that call urlopen; they are imported as top-level modules.
URLOPEN_MODULES = ("core_web", "eli", "frbr_sru", "operaton")
# The method modules that read today's date.
DATE_MODULES = ("frbr_sru", "juriconnect", "PublicationMethod")


@pytest.fixture(autouse=True)
def sources(monkeypatch):
    """The recorded sources, in place of urlopen in every method module."""
    recorded = RecordedSources(FIXTURES)
    for name in URLOPEN_MODULES:
        monkeypatch.setattr(sys.modules[name], "urlopen", recorded.urlopen)
    return recorded


@pytest.fixture(autouse=True)
def git_repositories(monkeypatch, tmp_path_factory):
    """The recorded git repositories (test/fixtures/git, as bundles) in place of the real
    ones, for the git method (#113). Any other remote is refused, as a request without a
    recording is."""
    module = sys.modules["git"]
    monkeypatch.setenv(module.MIRRORS_VARIABLE, str(FIXTURES / "git" / "mirrors.json"))
    monkeypatch.setenv(module.CACHE_VARIABLE, str(tmp_path_factory.getbasetemp() / "git-cache"))
    real = module.run_git

    def recorded(args, allowed_protocols="https", **options):
        remote = [a for a in args if str(a).startswith(("https://", "http://", "ssh://", "git@", "git://"))]
        if remote:
            raise UnrecordedRequest(f"git {args[0]} of a repository without a recording: {remote[0]}")
        return real(args, allowed_protocols, **options)

    monkeypatch.setattr(module, "run_git", recorded)
    module.clear_cache()
    yield module
    module.clear_cache()


@pytest.fixture
def today(monkeypatch):
    """Fixes datetime.now() in the method modules that read it. Returns a setter."""

    def set_today(value="2026-12-01"):
        fixed = datetime.fromisoformat(value)

        class FixedDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed

        for name in DATE_MODULES:
            monkeypatch.setattr(sys.modules[name], "datetime", FixedDatetime)

    set_today()
    return set_today


@pytest.fixture
def answers(monkeypatch, tmp_path):
    """Hand-written answers for one test, in place of the recordings.

    For input no source can be made to send: malformed or incomplete answers, to reach
    a parser's error branches. answers({url: body}) answers a GET of url with body
    (bytes, as application/xml); a dict value is a fixture as the recorder writes it,
    e.g. {"error": "URLError", "reason": "refused"}. Keys may be (method, url).
    Returns the RecordedSources, whose requests the test can read.
    """

    def install(table):
        entries = []
        for i, (key, answer) in enumerate(table.items()):
            method, url = key if isinstance(key, tuple) else ("GET", key)
            if isinstance(answer, dict):
                fixture = answer
            else:
                (tmp_path / f"answer{i}.body").write_bytes(answer)
                fixture = {"status": 200, "content_type": "application/xml", "body": f"answer{i}.body"}
            (tmp_path / f"answer{i}.json").write_text(json.dumps(fixture), encoding="utf-8")
            entries.append({"method": method, "url": url, "file": f"answer{i}.json"})
        (tmp_path / "index.json").write_text(json.dumps(entries), encoding="utf-8")
        recorded = RecordedSources(tmp_path)
        for name in URLOPEN_MODULES:
            monkeypatch.setattr(sys.modules[name], "urlopen", recorded.urlopen)
        return recorded

    return install
