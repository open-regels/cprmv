"""The recorded sources: the fake urlopen every test runs behind (test/sources.py)."""
import json
import sys
import urllib.error
import urllib.request

import pytest

from ..sources import RecordedSources, UnrecordedRequest

URL = "https://repository.example.org/bwb/BWB1/xml"


def record(tmp_path, entries):
    """A fixture set in tmp_path: entries are (index entry, fixture JSON, body or None)."""
    index = []
    for entry, fixture, body in entries:
        path = tmp_path / entry["file"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if body is not None:
            fixture = {**fixture, "body": path.stem + ".body"}
            (path.parent / fixture["body"]).write_bytes(body)
        path.write_text(json.dumps(fixture), encoding="utf-8")
        index.append(entry)
    (tmp_path / "index.json").write_text(json.dumps(index), encoding="utf-8")
    return RecordedSources(tmp_path)


def ok(url, file, body, content_type="application/xml", accept=None):
    entry = {"method": "GET", "url": url, "file": file}
    if accept:
        entry["accept"] = accept
    return entry, {"status": 200, "content_type": content_type}, body


def test_a_recorded_request_answers_with_its_body_status_and_type(tmp_path):
    sources = record(tmp_path, [ok(URL, "bwb/one.json", b"<wet/>")])
    with sources.urlopen(urllib.request.Request(URL)) as response:
        assert response.read() == b"<wet/>"
        assert response.status == 200
        assert response.getcode() == 200
        assert response.headers["Content-Type"] == "application/xml"
        assert response.geturl() == URL


def test_the_accept_header_selects_between_two_recordings(tmp_path):
    sources = record(tmp_path, [
        ok(URL, "a/json.json", b"{}", "application/json", accept="application/json"),
        ok(URL, "a/xml.json", b"<x/>", "application/xml", accept="application/xml"),
    ])
    for accept, body in (("application/xml", b"<x/>"), ("application/json", b"{}")):
        request = urllib.request.Request(URL, headers={"Accept": accept})
        assert sources.urlopen(request).read() == body
    # Neither recording is for a request without Accept.
    with pytest.raises(UnrecordedRequest, match=r"no recording for GET .*BWB1"):
        sources.urlopen(URL)


def test_a_plain_url_string_is_a_get(tmp_path):
    sources = record(tmp_path, [ok(URL, "bwb/one.json", b"<wet/>")])
    assert sources.urlopen(URL, timeout=5).read() == b"<wet/>"
    assert sources.requests[0].method == "GET"


def test_an_unrecorded_request_fails_with_its_url(tmp_path):
    sources = record(tmp_path, [ok(URL, "bwb/one.json", b"<wet/>")])
    with pytest.raises(UnrecordedRequest, match="https://elsewhere.example.org/x"):
        sources.urlopen("https://elsewhere.example.org/x")


@pytest.mark.parametrize("error, raised", [
    ({"error": "HTTPError", "status": 404, "reason": "Not Found"}, urllib.error.HTTPError),
    ({"error": "URLError", "reason": "Name or service not known"}, urllib.error.URLError),
    ({"error": "timeout", "reason": "timed out"}, TimeoutError),
])
def test_error_fixtures_raise_as_urlopen_does(tmp_path, error, raised):
    sources = record(tmp_path, [({"method": "GET", "url": URL, "file": "e/err.json"}, error, None)])
    with pytest.raises(raised) as caught:
        sources.urlopen(URL)
    if raised is urllib.error.HTTPError:
        assert caught.value.code == 404


def test_requests_are_kept_with_their_headers(tmp_path):
    sources = record(tmp_path, [({"method": "POST", "url": URL, "file": "p/post.json"},
                                 {"status": 200, "content_type": "text/plain"}, b"ok")])
    request = urllib.request.Request(URL, method="POST", headers={"x-api-key": "k"})
    sources.urlopen(request, data=b"body")
    [seen] = sources.requests
    assert (seen.method, seen.url, seen.body) == ("POST", URL, b"body")
    assert seen.headers["X-api-key"] == "k"


def test_loopback_is_passed_to_the_real_urlopen(tmp_path, monkeypatch):
    sources = record(tmp_path, [])
    passed = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: passed.append(a) or "real")
    assert sources.urlopen("http://localhost:8000/health", timeout=5) == "real"
    assert passed and sources.requests == []


def test_no_module_reaches_the_network():
    # The autouse fixture in conftest.py is in place for every test.
    for module in ("core_web", "eli", "frbr_sru"):
        with pytest.raises(UnrecordedRequest):
            sys.modules[module].urlopen("https://example.org/")
