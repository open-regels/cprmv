"""Tests for scripts/record-fixtures.py, with a fake opener: nothing reaches a source."""
import email.message
import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("record_fixtures", SCRIPTS / "record-fixtures.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

# The reader side, loaded by path: it is standard library only.
spec = importlib.util.spec_from_file_location("sources", SCRIPTS.parent / "serve_api/test/sources.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

SENT_VALUE = "never-written-to-disk"
BWB = "https://repository.example.org/bwb/BWB1/xml"
DSO = "https://service.example.org/toepasbareRegels/abc/sttrBestand"
REQUESTS = {
    "bwb": [{"url": BWB, "accept": "application/xml", "file": "bwb/BWB1.json"}],
    "dso": [{"url": DSO, "file": "dso/abc-sttr.json"}],
}


class Answer(io.BytesIO):
    def __init__(self, body, content_type, status=200):
        super().__init__(body)
        self.status = status
        self.headers = email.message.Message()
        self.headers["Content-Type"] = content_type


def opener(answers, seen):
    def open_(request, timeout=None):
        seen.append(request)
        answer = answers[request.full_url]
        if isinstance(answer, Exception):
            raise answer
        return answer
    return open_


def written(fixtures):
    return {p.relative_to(fixtures).as_posix(): p.read_bytes() for p in fixtures.rglob("*") if p.is_file()}


def test_a_recording_writes_body_fixture_and_index_entry(tmp_path):
    seen = []
    paths = R.record("bwb", REQUESTS, tmp_path, opener({BWB: Answer(b"<wet/>", "application/xml")}, seen))
    assert [p.relative_to(tmp_path).as_posix() for p in paths] == ["bwb/BWB1.json"]
    assert json.loads((tmp_path / "bwb/BWB1.json").read_text()) == {
        "status": 200, "content_type": "application/xml", "body": "BWB1.xml"}
    assert (tmp_path / "bwb/BWB1.xml").read_bytes() == b"<wet/>"
    assert json.loads((tmp_path / "index.json").read_text()) == [
        {"method": "GET", "url": BWB, "accept": "application/xml", "file": "bwb/BWB1.json"}]
    assert seen[0].get_header("Accept") == "application/xml"


def test_the_key_is_sent_but_written_nowhere(tmp_path):
    seen = []
    R.record("dso", REQUESTS, tmp_path, opener({DSO: Answer(b'{"id": "abc"}', "application/json")}, seen),
             api_key=SENT_VALUE)
    assert seen[0].get_header("X-api-key") == SENT_VALUE
    assert not [name for name, content in written(tmp_path).items() if SENT_VALUE.encode() in content]


def test_dso_without_a_key_refuses(tmp_path, capsys):
    requests_file = tmp_path / "requests.json"
    requests_file.write_text(json.dumps(REQUESTS))
    fixtures = tmp_path / "fixtures"
    code = R.main(["dso"], requests_file=requests_file, fixtures_dir=fixtures, environ={},
                  opener=opener({}, []))
    assert code == 2
    assert "DSO_API_KEY" in capsys.readouterr().err
    assert not fixtures.exists()


def test_an_unknown_source_is_a_usage_error(tmp_path, capsys):
    requests_file = tmp_path / "requests.json"
    requests_file.write_text(json.dumps(REQUESTS))
    assert R.main(["nope"], requests_file=requests_file, fixtures_dir=tmp_path, environ={}) == 2
    assert "bwb, dso" in capsys.readouterr().err


def test_an_http_error_is_recorded_as_an_error_fixture(tmp_path):
    error = urllib.error.HTTPError(BWB, 404, "Not Found", email.message.Message(), None)
    R.record("bwb", REQUESTS, tmp_path, opener({BWB: error}, []))
    assert json.loads((tmp_path / "bwb/BWB1.json").read_text()) == {
        "error": "HTTPError", "status": 404, "reason": "Not Found"}


def test_recording_twice_does_not_duplicate_index_entries(tmp_path):
    answers = {BWB: Answer(b"<wet/>", "application/xml")}
    R.record("bwb", REQUESTS, tmp_path, opener(answers, []))
    answers[BWB] = Answer(b"<wet versie='2'/>", "application/xml")
    R.record("bwb", REQUESTS, tmp_path, opener(answers, []))
    assert len(json.loads((tmp_path / "index.json").read_text())) == 1
    assert (tmp_path / "bwb/BWB1.xml").read_bytes() == b"<wet versie='2'/>"


def test_a_recording_is_read_back_by_recorded_sources(tmp_path):
    R.record("bwb", REQUESTS, tmp_path, opener({BWB: Answer(b"<wet/>", "application/xml")}, []))
    request = S.urllib.request.Request(BWB, headers={"Accept": "application/xml"})
    assert S.RecordedSources(tmp_path).urlopen(request).read() == b"<wet/>"


def test_fixture_and_index_files_are_written_with_lf(tmp_path):
    R.record("bwb", REQUESTS, tmp_path, opener({BWB: Answer(b"<wet/>", "application/xml")}, []))
    assert b"\r" not in (tmp_path / "bwb/BWB1.json").read_bytes()
    assert b"\r" not in (tmp_path / "index.json").read_bytes()


def test_a_body_is_written_byte_for_byte(tmp_path):
    R.record("bwb", REQUESTS, tmp_path, opener({BWB: Answer(b"<wet>\r\n</wet>", "application/xml")}, []))
    assert (tmp_path / "bwb/BWB1.xml").read_bytes() == b"<wet>\r\n</wet>"


GIT = "https://git.example.org/service-repository.git"


def test_a_git_repository_is_recorded_as_a_bundle_and_listed_as_its_mirror(tmp_path):
    # #113: the git method reads the bundle in place of the repository.
    ran = []

    def run(args, **kwargs):
        ran.append(args)
        if args[3] == "bundle":
            Path(args[5]).write_bytes(b"# v2 git bundle\n")

    requests = {"repo": [{"git": GIT, "branch": "main", "file": "git/repo.bundle"}]}
    (written,) = R.record("repo", requests, tmp_path, run=run)
    assert written == tmp_path / "git/repo.bundle" and written.read_bytes().startswith(b"# v2 git bundle")
    assert ran[0][:2] == ["git", "clone"] and GIT in ran[0] and "main" in ran[0]
    assert json.loads((tmp_path / "git/mirrors.json").read_text(encoding="utf-8")) == {GIT: "repo.bundle"}
    assert not (tmp_path / "index.json").exists()  # a bundle is no HTTP recording
    R.record("repo", requests, tmp_path, run=run)  # again: still one mirror
    assert json.loads((tmp_path / "git/mirrors.json").read_text(encoding="utf-8")) == {GIT: "repo.bundle"}
