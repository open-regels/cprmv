"""The e2e shim: the API in its container answers from the recorded sources.

Mounted read-only into the cprmv-api container by deployment/e2e/compose.override.yml,
with this folder on PYTHONPATH. Python imports sitecustomize at start-up, before the
API, so every `from urllib.request import urlopen` in the method modules gets the
recorded one. Loopback requests (the container's healthcheck, which runs its own
Python in the same environment) pass through to the real urlopen.

Never part of the image: only the e2e stack in CI mounts it.
"""
import importlib.util
import sys
import urllib.request
from pathlib import Path

TEST = Path(__file__).resolve().parent.parent
# Loaded by path: "test" is also the name of a standard-library package.
_spec = importlib.util.spec_from_file_location("e2e_recorded_sources", TEST / "sources.py")
_sources = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _sources  # dataclasses looks its module up while building the class
_spec.loader.exec_module(_sources)

RECORDED = _sources.RecordedSources(TEST / "fixtures")
urllib.request.urlopen = RECORDED.urlopen
print(f"e2e shim: urlopen answers from {TEST / 'fixtures'}", file=sys.stderr)
