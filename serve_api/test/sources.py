"""Recorded responses of the outside sources, in place of urllib.request.urlopen.

Every unit test runs behind RecordedSources (test/conftest.py), and so does the
container in the e2e run (test/shim/sitecustomize.py). A request is answered from
test/fixtures/: index.json maps (method, URL, Accept) to a fixture file, which gives
the status and content type and names the body file next to it, or an error to
raise. A request with no recording raises UnrecordedRequest, so no test can reach
the network or pass on an empty answer. Loopback requests (the container's
healthcheck) go to the real urlopen.

Standard library only: the shim imports this module inside the API image.
Fixtures are written by scripts/record-fixtures.py.
"""
import email.message
import io
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

LOOPBACK = {"localhost", "127.0.0.1", "::1"}
REAL_URLOPEN = urllib.request.urlopen


class UnrecordedRequest(AssertionError):
    """A request that has no recording in test/fixtures/."""


@dataclass
class RecordedRequest:
    method: str
    url: str
    headers: dict
    body: bytes | None


class RecordedResponse(io.BytesIO):
    """What the code reads from urlopen: read(), status, getcode(), headers, geturl()."""

    def __init__(self, url, status, content_type, body):
        super().__init__(body)
        self.url = url
        self.status = status
        self.headers = email.message.Message()
        self.headers["Content-Type"] = content_type

    def getcode(self):
        return self.status

    def geturl(self):
        return self.url


class RecordedSources:
    def __init__(self, fixtures_dir):
        self.fixtures_dir = Path(fixtures_dir)
        index = self.fixtures_dir / "index.json"
        entries = json.loads(index.read_text(encoding="utf-8")) if index.exists() else []
        self.index = {(e["method"], e["url"], e.get("accept")): e["file"] for e in entries}
        self.requests = []

    def urlopen(self, url, data=None, timeout=None, *, context=None):
        request = url if isinstance(url, urllib.request.Request) else urllib.request.Request(url)
        if urlsplit(request.full_url).hostname in LOOPBACK:
            real = urllib.request.urlopen
            if getattr(real, "__self__", None) is self:  # the shim installed this instance
                real = REAL_URLOPEN
            return real(url, data, timeout)
        if data is not None:
            request.data = data  # as urlopen does; it also makes get_method() POST
        method = request.get_method()
        accept = request.get_header("Accept")
        self.requests.append(RecordedRequest(method, request.full_url, dict(request.header_items()), request.data))
        file = self.index.get((method, request.full_url, accept)) or self.index.get((method, request.full_url, None))
        if file is None:
            raise UnrecordedRequest(f"no recording for {method} {request.full_url}"
                                    + (f" (Accept: {accept})" if accept else ""))
        return self._answer(request.full_url, self.fixtures_dir / file)

    def _answer(self, url, path):
        fixture = json.loads(path.read_text(encoding="utf-8"))
        error = fixture.get("error")
        if error == "HTTPError":
            raise urllib.error.HTTPError(url, fixture["status"], fixture["reason"], email.message.Message(), None)
        if error == "URLError":
            raise urllib.error.URLError(fixture["reason"])
        if error == "timeout":
            raise TimeoutError(fixture["reason"])
        body = (path.parent / fixture["body"]).read_bytes()
        return RecordedResponse(url, fixture["status"], fixture["content_type"], body)
