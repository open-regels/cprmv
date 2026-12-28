#!/usr/bin/env python3
"""Records the answers of an outside source as fixtures for the API's tests.

    python scripts/record-fixtures.py <source>

Reads the requests of <source> from serve_api/test/fixtures/requests.json, fetches
each from the real source, and writes its fixture (status, content type, body file)
and its entry in serve_api/test/fixtures/index.json, which serve_api/test/sources.py
answers from. An HTTP error is recorded as an error fixture. Re-recording is a
deliberate change: the diff shows what the source now answers.

DSO needs a key: DSO_API_KEY=... python scripts/record-fixtures.py dso (and dso-services). It is sent
only as the x-api-key header. No request header is ever written to disk, so the key
reaches no fixture; check with `git grep` before committing all the same.

A source whose requests name a git repository ({"git": url, "branch": ..., "file": ...})
is recorded as a git bundle of that branch, and listed in the folder's mirrors.json, which
the git method reads in place of the repository (CPRMV_GIT_MIRRORS, #113).

Standard library only.
"""
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "serve_api" / "test" / "fixtures"
REQUESTS = FIXTURES / "requests.json"
KEYED = {"dso": "DSO_API_KEY", "dso-services": "DSO_API_KEY"}
EXTENSIONS = {"application/xml": ".xml", "text/xml": ".xml", "application/json": ".json", "application/hal+json": ".json", "application/sparql-results+json": ".json",
              "application/ld+json": ".jsonld", "text/turtle": ".ttl", "text/html": ".html"}


def body_name(fixture_file, content_type):
    media_type = content_type.split(";")[0].strip().lower()
    suffix = EXTENSIONS.get(media_type, ".txt")
    if suffix == ".json":
        suffix = ".body.json"  # never the same name as the fixture file itself
    return Path(fixture_file).stem + suffix


def record_git(spec, fixtures_dir, run=subprocess.run):
    """Writes the branch of the repository spec names as a git bundle, and lists it as the
    mirror of the repository in mirrors.json next to it. Returns the bundle's path."""
    bundle = Path(fixtures_dir) / spec["file"]
    bundle.parent.mkdir(parents=True, exist_ok=True)
    branch = spec.get("branch", "main")
    with tempfile.TemporaryDirectory() as clone:
        run(["git", "clone", "--quiet", "--bare", "--single-branch", "--branch", branch, spec["git"], clone],
            check=True)
        run(["git", "--git-dir", clone, "bundle", "create", str(bundle), f"refs/heads/{branch}"],
            check=True, capture_output=True)
    listed = bundle.parent / "mirrors.json"
    mirrors = json.loads(listed.read_text(encoding="utf-8")) if listed.exists() else {}
    mirrors[spec["git"]] = bundle.name
    listed.write_text(json.dumps(dict(sorted(mirrors.items())), indent=2) + "\n", encoding="utf-8", newline="\n")
    return bundle


def record(source, requests, fixtures_dir, opener=urllib.request.urlopen, api_key=None, run=subprocess.run):
    """Fetches every request of source and writes its fixture; returns the fixture paths."""
    fixtures_dir = Path(fixtures_dir)
    written, entries = [], []
    for spec in requests[source]:
        if "git" in spec:
            written.append(record_git(spec, fixtures_dir, run))
            continue
        headers = {}
        if spec.get("accept"):
            headers["Accept"] = spec["accept"]
        if api_key:
            headers["x-api-key"] = api_key
        try:
            with opener(urllib.request.Request(spec["url"], headers=headers), timeout=60) as response:
                content_type = response.headers.get("Content-Type", "application/octet-stream")
                body = response.read()
                fixture = {"status": response.status, "content_type": content_type,
                           "body": body_name(spec["file"], content_type)}
        except urllib.error.HTTPError as error:
            fixture, body = {"error": "HTTPError", "status": error.code, "reason": str(error.reason)}, None
        path = fixtures_dir / spec["file"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if body is not None:
            (path.parent / fixture["body"]).write_bytes(body)
        path.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8", newline="\n")
        written.append(path)
        entry = {"method": "GET", "url": spec["url"]}
        if spec.get("accept"):
            entry["accept"] = spec["accept"]
        entry["file"] = spec["file"]
        entries.append(entry)
    if entries:
        merge_index(fixtures_dir / "index.json", entries)
    return written


def merge_index(index_file, entries):
    def key(entry):
        return entry["method"], entry["url"], entry.get("accept") or ""

    current = json.loads(index_file.read_text(encoding="utf-8")) if index_file.exists() else []
    merged = {key(e): e for e in current}
    merged.update({key(e): e for e in entries})
    index_file.write_text(json.dumps([merged[k] for k in sorted(merged)], indent=2) + "\n", encoding="utf-8",
                          newline="\n")


def main(argv, requests_file=REQUESTS, fixtures_dir=FIXTURES, environ=os.environ,
         opener=urllib.request.urlopen):
    requests = json.loads(Path(requests_file).read_text(encoding="utf-8"))
    if len(argv) != 1 or argv[0] not in requests:
        print(f"usage: record-fixtures.py <source>; sources: {', '.join(sorted(requests))}", file=sys.stderr)
        return 2
    source = argv[0]
    api_key = None
    if source in KEYED:
        api_key = environ.get(KEYED[source])
        if not api_key:
            print(f"record-fixtures.py: {source} needs {KEYED[source]} in the environment", file=sys.stderr)
            return 2
    for path in record(source, requests, fixtures_dir, opener, api_key):
        print(f"recorded {Path(path).relative_to(fixtures_dir).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
