"""Shared fixtures: every test runs behind the recorded sources (test/sources.py)."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

from ..src import serve  # noqa: F401  (loads the method modules into sys.modules)
from .sources import RecordedSources

FIXTURES = Path(__file__).resolve().parent / "fixtures"

# The method modules that call urlopen; they are imported as top-level modules.
URLOPEN_MODULES = ("core_web", "eli", "frbr_sru")
# The method modules that read today's date.
DATE_MODULES = ("frbr_sru", "juriconnect", "PublicationMethod")


@pytest.fixture(autouse=True)
def sources(monkeypatch):
    """The recorded sources, in place of urlopen in every method module."""
    recorded = RecordedSources(FIXTURES)
    for name in URLOPEN_MODULES:
        monkeypatch.setattr(sys.modules[name], "urlopen", recorded.urlopen)
    return recorded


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
