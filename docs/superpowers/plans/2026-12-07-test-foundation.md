# Test foundation for the Rules Serve API: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Rules Serve API gets offline unit tests on recorded responses, a per-file 90% branch-coverage floor with a shrinking ratchet list, a required `e2e` check on the real image in its real stack, and a non-blocking `e2e-live` check against acceptance.

**Architecture:** One fake for `urlopen` (`serve_api/test/sources.py`) answers from recorded fixtures and fails loudly on anything unrecorded. Unit tests install it with `monkeypatch` on the three modules that do outbound HTTP; the container run installs it with a `sitecustomize.py` shim. A stdlib script checks coverage per file against the floor and the ratchet.

**Tech Stack:** Python 3.14, pytest, pytest-cov, FastAPI `TestClient`, httpx, Docker Compose, Caddy, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-26-test-foundation-design.md` (approved 7 December 2026).

## Global Constraints

- Branch coverage floor: **90%** per file under `serve_api/src/` and `serve_api/methods/` (coverage.py's per-file `percent_covered` with `--cov-branch`).
- `pyproject.toml` gets `requires-python = ">=3.14"`; image and CI stay on 3.14.
- A new test dependency goes into `pyproject.toml` and is recompiled with `make deps-linux` (hashed). None is expected: `pytest`, `pytest-cov` and `httpx` are already dev dependencies.
- No test, fixture or log contains the DSO API key. The recorder writes no request headers.
- No required check depends on a government server. Tests run serially.
- `# pragma: no cover` only with a comment saying why, and only for code that cannot run in a test.
- No product behaviour changes. A defect found is pinned with an `xfail(strict=True)` test naming an issue, and fixed in its own pull request. Dead code is deleted in its own commit.
- Job names `test` and `build` stay. `e2e` joins the rulesets only after it has reported on a pull request.
- Frozen data (`serve_api/data/0.4.3/`, `rdf/0.4.0`–`0.4.3`) is never written.
- Method modules are imported as top-level modules (`sys.modules["core_web"]`, `["eli"]`, `["frbr_sru"]`); those three are the only callers of `urlopen` (measured 7 December 2026).

## Review Focus

1. **The date frozen at import.** `as_seen_on=datetime.now()...` is a default argument in `methods/frbr_sru.py:27` and `methods/PublicationMethod.py:84`, so a running API keeps the date it started on. Pinned in Task 4 with an `xfail(strict=True)` test; issue #66.
2. **A source that answers with an error** (404, 500, timeout, `URLError`): the API answers with an error status and a message, never a 200 with an empty graph. Error fixtures in Tasks 4 and 5.
3. **The `x-api-key` header** reaches the source and never the response, a log line or a fixture. Tests in Tasks 2, 4 and 7.
4. **A loopback request inside the container** (the healthcheck) is passed to the real `urlopen`; everything else unknown fails. Test in Task 1 and the healthcheck in Task 7.
5. **The frozen versions keep answering** (`/0.4.3/methods/…`) in the container as in the unit tests. e2e test in Task 7.

---

### Task 0: Bring the branch up to date

`feat/test-foundation` is 74 commits behind `acc`. Merge `origin/acc` into it (the owner's go-ahead is required before the merge), resolve nothing but the design document, and commit this plan next to it.

---

### Task 1: The recorded sources and the test layout

**Files:**
- Create: `serve_api/test/sources.py`, `serve_api/test/conftest.py`, `serve_api/test/unit/__init__.py`, `serve_api/test/unit/test_sources.py`, `serve_api/test/fixtures/index.json`
- Move: `serve_api/test/test_serve.py`, `test_ref.py`, `test_versions.py` → `serve_api/test/unit/` (relative imports become `...src`)
- Modify: `serve_api/pyproject.toml` (`requires-python = ">=3.14"`; `[tool.pytest.ini_options] testpaths = ["test/unit"]`)

**Interfaces:**
- Produces, in `serve_api/test/sources.py` (stdlib only, so the shim can import it):
  - `class UnrecordedRequest(AssertionError)`: message contains the method and URL.
  - `class RecordedSources(fixtures_dir: Path)` with `urlopen(url_or_request, data=None, timeout=None, *, context=None) -> RecordedResponse` and `requests: list[RecordedRequest]` (every request seen, with its headers, for assertions).
  - `RecordedRequest(method: str, url: str, headers: dict[str, str], body: bytes | None)`.
  - `RecordedResponse`: `read()`, `status`, `getcode()`, `headers` (an `email.message.Message`), `geturl()`, context manager.
  - Loopback hosts (`localhost`, `127.0.0.1`, `::1`) go to the real `urllib.request.urlopen`.
- Fixture format: `index.json` is a list of `{"method", "url", "accept" (optional), "file"}`; `file` is a JSON `{"status": int, "content_type": str, "body": "<file next to it>"}` or `{"error": "HTTPError" | "URLError" | "timeout", "status": int (HTTPError only), "reason": str}`.
- Produces, in `conftest.py`: an **autouse** fixture `sources(monkeypatch) -> RecordedSources` that installs `sources.urlopen` on `core_web`, `eli` and `frbr_sru`; and `today(monkeypatch, value="2026-12-01")` that fixes `datetime.now()` in `frbr_sru`, `juriconnect` and `PublicationMethod`.

- [ ] **Step 1: Failing tests** in `test/unit/test_sources.py`, on a `tmp_path` fixture set:
  - `test_a_recorded_request_answers_with_its_body_status_and_type`
  - `test_the_accept_header_selects_between_two_recordings`
  - `test_an_unrecorded_request_fails_with_its_url` (`pytest.raises(UnrecordedRequest, match=url)`)
  - `test_error_fixtures_raise_as_urlopen_does` (parametrized: `HTTPError` with its status, `URLError`, `TimeoutError`)
  - `test_requests_are_kept_with_their_headers`
  - `test_loopback_is_passed_to_the_real_urlopen` (monkeypatch `urllib.request.urlopen` to a stub and assert it was called)
  - `test_no_module_reaches_the_network` (with the autouse fixture: `sys.modules["core_web"].urlopen("https://example.org/")` raises `UnrecordedRequest`)
- [ ] **Step 2:** Run `pytest test/unit/test_sources.py` in the API container. Expected: fails on the import of `test.sources`.
- [ ] **Step 3:** Implement `sources.py` and `conftest.py`; move the three test files; set `testpaths`.
- [ ] **Step 4:** Run `pytest` in the API container. Expected: the 50 existing tests and the 9 new ones (the error test runs three ways) pass, 59 in all.
- [ ] **Step 5:** Hand over the container command and the count; commit after approval: `test(api): recorded sources for offline tests, tests under test/unit`.

---

### Task 2: The fixture recorder, and the DSO hand-over

**Files:**
- Create: `scripts/record-fixtures.py`, `scripts/test/test_record_fixtures.py`, `serve_api/test/fixtures/requests.json`

**Interfaces:**
- `requests.json`: `{"<source>": [{"url": str, "accept": str (optional), "file": str}]}`. DSO requests sit under `"dso"`.
- `record(source: str, requests: dict, fixtures_dir: Path, opener=urllib.request.urlopen, api_key: str | None = None) -> list[Path]`: fetches each request of the source, writes the fixture JSON and body, and merges the entries into `index.json` (sorted, no duplicates). `api_key` is sent only as `x-api-key`. HTTP errors are recorded as error fixtures.
- CLI: `python scripts/record-fixtures.py <source>`; for `dso` it reads `DSO_API_KEY` from the environment and exits 2 with a message when it is unset.

- [ ] **Step 1: Failing tests** with a fake opener:
  - `test_a_recording_writes_body_fixture_and_index_entry`
  - `test_the_key_is_sent_but_written_nowhere` (scan every written file for the key)
  - `test_dso_without_a_key_refuses` (exit 2, nothing written)
  - `test_an_http_error_is_recorded_as_an_error_fixture`
  - `test_recording_twice_does_not_duplicate_index_entries`
  - `test_a_recording_is_read_back_by_recorded_sources` (round trip with Task 1)
- [ ] **Step 2:** Run `python -m pytest scripts/test/test_record_fixtures.py`. Expected: fails on the missing script.
- [ ] **Step 3:** Implement. Fill `requests.json` with the DSO requests the unit and e2e tests need: one `toepasbareRegels/{id}` and its `sttrBestand`, one unknown id (404), with ids from the DSO module's existing examples or the README.
- [ ] **Step 4:** Tests pass. Commit after approval: `test(api): a recorder for source fixtures`.
- [ ] **Step 5: Hand over to the owner:** `DSO_API_KEY=… python scripts/record-fixtures.py dso` from the repository root; check with `git grep -c "$DSO_API_KEY"` (expect nothing) before committing the fixtures. Tasks 3 to 5 go on meanwhile; the DSO tests wait for these fixtures (Task 6).

---

### Task 3: The coverage floor and the ratchet

**Files:**
- Create: `scripts/check-coverage.py`, `scripts/test/test_check_coverage.py`, `serve_api/coverage-ratchet.json`
- Modify: `.github/workflows/ci.yml` (`test` job: the API tests run with `--cov=src --cov=methods --cov-branch --cov-report=json:coverage.json`, then the check)

**Interfaces:**
- `check(report: dict, ratchet: dict[str, float], floor: float = 90.0) -> list[str]`: one message per problem, empty when it passes.
  - a file below the floor and not listed: `"<file>: 72.4% is below 90%"`;
  - a listed file below its recorded value: `"<file>: 51.0% is below its ratchet 58.3%"`;
  - a listed file at or above the floor: `"<file>: 91.2% reaches 90%; remove it from the ratchet"`;
  - a listed file that is no longer measured: `"<file>: listed in the ratchet but not measured"`.
  - Percentages are compared at one decimal, rounded down (`math.floor(p * 10) / 10`).
- CLI: `python scripts/check-coverage.py serve_api/coverage.json serve_api/coverage-ratchet.json`; exit 1 and the messages on stderr when `check` returns any.
- The ratchet starts as every file below 90% today, at its current value (`serve.py` 58.x, `frbr_sru.py` 14.x, …), measured by the implementer in the container. Later tasks remove entries; nothing is added after this task.

- [ ] **Step 1: Failing tests** for the four messages, a pass, the rounding (89.99 is below 90; 58.36 recorded as 58.3 passes at 58.3), and the CLI exit codes.
- [ ] **Step 2:** Run `python -m pytest scripts/test/test_check_coverage.py`. Expected: fails on the missing script.
- [ ] **Step 3:** Implement; write the ratchet from the container's `coverage.json`; add the CI step.
- [ ] **Step 4:** In the container: `pytest --cov=src --cov=methods --cov-branch --cov-report=json:coverage.json && python ../scripts/check-coverage.py coverage.json coverage-ratchet.json`. Expected: exit 0.
- [ ] **Step 5:** Commit after approval: `ci(api): a 90% branch-coverage floor per file, with a ratchet`.

---

### Task 4: `serve.py` to 90%

**Files:**
- Create: `serve_api/test/unit/test_serve_rules.py`, `test_serve_raw.py`, `test_serve_methods.py`, `test_serve_loading.py`; fixtures under `serve_api/test/fixtures/<source>/` (recorded with Task 2 by the implementer, for every source but DSO)
- Modify: `serve_api/test/unit/test_serve.py` (revive or delete each commented-out test; the pull request lists which), `serve_api/src/serve.py` (only: delete the commented-out routes `/cellar-by-eli` and `/cellar-by-celex`, own commit), `serve_api/coverage-ratchet.json`

- [ ] **Step 1: Delete dead code first,** in its own commit after approval: the commented-out routes in `serve.py` (lines 356–440 today) and commented-out imports, `urlopen`/`Request`/`URLError` if unused. `pytest` still passes. Commit: `refactor(api): remove commented-out routes`.
- [ ] **Step 2: Failing tests, one route area per file,** asserting status, content type and specific triples or keys (never whole-document snapshots):
  - `/rules/{path}` and `/raw/{path}` for a BWB, a CVDR, an FMX4/CELLAR and an Operaton rule set, each in `json-ld`, `turtle` and the default format; `rule_id_path` with sub-rules; an unknown method (404); a source error fixture (the API's error status, never 200).
  - `x-api-key` on `/rules`: `sources.requests[-1].headers` has it for a method configured with `pass_on_from_request`, and the response headers and body do not.
  - `/methods` formats; a bad `format` (pins today's `200 null` from #64 as an `xfail(strict=True)` naming #64).
  - Method loading: `get_acknowledged_methods`, `get_method_config` for a known and an unknown id, `load_methods` against `test/cprmvmethods.test.ttl`.
  - `/mcp` is mounted (a request reaches the MCP app, not a 404).
  - **Review Focus 1:** `test_a_running_api_uses_todays_date` (advance `today` between two calls; the second request's `valid-on` follows), `xfail(strict=True)` naming #66.
- [ ] **Step 3:** Run in the container; the new tests fail only where fixtures are missing; record them (`python scripts/record-fixtures.py <source>`), and commit the fixtures with the tests.
- [ ] **Step 4:** All pass; `serve.py` ≥ 90% branch, or its ratchet entry raised to the new value with the reason in the pull request. Remove the entry if it reaches 90%.
- [ ] **Step 5:** Commit after approval: `test(api): the routes of serve.py`.

---

### Task 5: The method modules to 90%

**Files:**
- Create: `serve_api/test/unit/test_methods_<module>.py` for `core_web`, `core_json`, `core_xml`, `core_api`, `frbr_sru`, `eli`, `juriconnect`, `iou`, `operaton`, `roo`, `PublicationMethod`, `ReferenceMethod`, `ServiceRegister`, `OrganisationRegister`, `SerialisationMethod`
- Modify: `serve_api/coverage-ratchet.json`

- [ ] **Step 1: Failing tests per module:** URL building from the method configuration (asserted on `sources.requests`), parsing and transformation (specific triples), and each error branch through an error fixture. `frbr_sru`: a hit, no hit, an SRU error; `juriconnect`: the `latest` and dated forms with `today`.
- [ ] **Step 2:** Run; record missing fixtures; all pass.
- [ ] **Step 3:** Every module ≥ 90% leaves the ratchet. A module that cannot get there without testing dead code: delete the dead code in its own commit, or leave it listed with the reason.
- [ ] **Step 4:** Commit after approval: `test(api): the method modules`.

---

### Task 6: DSO

Starts when the owner's DSO fixtures (Task 2, Step 5) are committed.

**Files:** Create `serve_api/test/unit/test_methods_dso.py`, `test_methods_sttr.py`; modify `coverage-ratchet.json`.

- [ ] **Step 1: Failing tests:** a rule set and its STTR file through `/rules`, the 404 fixture, `x-api-key` passed to the source (Review Focus 3), `determin_output_of_object` and the service and organisation lookups.
- [ ] **Step 2:** All pass; `dso.py` and `sttr.py` leave the ratchet or stay with a reason.
- [ ] **Step 3:** Commit after approval: `test(api): DSO`.

---

### Task 7: The `e2e` check

**Files:**
- Create: `serve_api/test/shim/sitecustomize.py`, `serve_api/test/e2e/conftest.py`, `serve_api/test/e2e/test_stack.py`, `deployment/e2e/compose.override.yml`, `scripts/e2e-caddyfile.sh`, `scripts/test/e2e-caddyfile.bats`
- Modify: `.github/workflows/ci.yml` (`build` saves the image as an artifact; new job `e2e`)

**Interfaces:**
- `sitecustomize.py`: imports `test.sources.RecordedSources` from the mounted test folder and replaces `urllib.request.urlopen` with it for the whole process.
- `scripts/e2e-caddyfile.sh <tier Caddyfile>`: prints the `(app)` snippet and the `:80` block, without the host-name block (no certificate in CI). Fails when either is missing.
- `compose.override.yml`, used with `deployment/vm/<tier>/compose.yml`: `CPRMV_IMAGE=cprmv-api:ci`, `CPRMV_ENVIRONMENT=e2e`, the shim and fixtures mounted read-only with `PYTHONPATH`, the derived Caddyfile and a status folder with a test `deploy-status.json` mounted over the tier's paths.
- Job `e2e`: `needs: build`, `contents: read`; tier from `scripts/ci-tier.sh` for the base branch (pull request) or the pushed branch, `acc` on a manual run; `docker load`, `docker compose up --wait`, `pytest serve_api/test/e2e`, `docker compose logs` on failure, `down` always. The image artifact: `actions/upload-artifact`/`download-artifact` pinned as in `sbom.yml`, retention 1 day.

- [ ] **Step 1: Failing bats tests** for `e2e-caddyfile.sh` on both tiers' Caddyfiles (the host block gone, `(app)` and `:80` kept; missing `:80` fails).
- [ ] **Step 2: e2e tests** against `http://localhost` with `httpx`: `/health` (environment `e2e`), the routes of Task 4 at a coarse grain, `/0.4.3/methods/bwb` (Review Focus 5), Caddy's five security headers, `/mcp` answering, `/deploy-status.json` served from the status folder and not by the API, `x-api-key` not in any response header.
- [ ] **Step 3:** Implement; run the stack locally with the commands the job uses. Expected: the healthcheck turns healthy (loopback through the shim, Review Focus 4) and the suite passes.
- [ ] **Step 4:** Lint the workflow (zizmor, actionlint). Commit after approval: `ci(api): end-to-end tests of the image in its stack`.
- [ ] **Step 5:** After the push, `e2e` reports on the pull request. Adding it to `.github/rulesets/{acc,main}.json` is a follow-up step for the owner after merge (design, Rollout 2).

---

### Task 8: The `e2e-live` check

**Files:** Create `serve_api/test/live/test_acceptance.py`, `scripts/live-issue.sh` (or reuse the audit's issue step); modify `ci.yml`.

- [ ] **Step 1: Before anything else:** confirm on the acceptance VM's compose logs that neither uvicorn nor Caddy logs request headers; report it.
- [ ] **Step 2: Live tests:** a handful per source against `https://acc.cprmv.open-regels.nl` (status, content type, expected identifiers); DSO tests skipped with a reason when `DSO_API_KEY` is unset.
- [ ] **Step 3:** Job `e2e-live`: `needs: deploy`, push to `acc` only, `environment: acceptance`, `contents: read`, `issues: write`; the test step `continue-on-error: true`; one tracking issue ("Live end-to-end tests against acceptance failing") opened or updated on failure and closed on success.
- [ ] **Step 4:** Lint; commit after approval: `ci(api): live tests against acceptance after each deploy`. The owner adds `DSO_API_KEY` to the `acceptance` environment.

---

### Task 9: Documentation

**Files:** `README.md` (tests: unit with coverage, e2e locally, re-recording), `SECURITY-PIPELINE.md` (`e2e`, `e2e-live`, `DSO_API_KEY`, the floor and ratchet; checks table), `docs/superpowers/specs/2026-11-26-test-foundation-design.md` (current state as measured on 7 December: 50 tests, 52% total, `serve.py` 58%).

- [ ] **Step 1:** Write; check every command in it once.
- [ ] **Step 2:** Commit after approval: `docs: the API's tests`. Mark #29 ready for review.

---

## After the tasks

1. A fresh reviewer on the whole branch.
2. The pull request description: what the ratchet still lists and why, the issues filed (#66, any other defects), the revived and deleted tests, and the owner's follow-ups (`e2e` in the rulesets, `DSO_API_KEY`).
