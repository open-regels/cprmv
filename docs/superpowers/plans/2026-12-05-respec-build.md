# The specification built in a pinned container — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Anyone with Docker builds the specification with one command, CI checks that the committed specification is what the sources produce, the four known output bugs are fixed in 0.4.4, the 0.4.4 specification is built for the first time, and the ReSpec toolchain has no known advisories. Nothing published for 0.4.3 or earlier changes.

**Architecture:** First the generator's output fixes, which need only Python. Then one build image and a POSIX build script, run by `scripts/build-spec.sh`. Then the first 0.4.4 build, made once in that image and committed. Then a `spec` workflow that rebuilds and compares, and the daily `npm audit` from `chore/npm-audit`.

**Tech Stack:** Python 3.14 and rdflib (from `serve_api/requirements.txt`), Node 26 with respec 37 and Debian Chromium, OpenJDK and PlantUML, pandoc 3.8.3 with TeX Live, Docker, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-27-respec-build-design.md`

## Before Task 1

The branch `feat/respec-build` is behind `acc`: it lacks #56 (the generator's tests and refactor), #60 and #61 (vocabulary 0.4.4). **#61 must be merged first.** Then `acc` is merged into this branch, which needs the owner's explicit go-ahead. Expected conflicts: none in code (this branch only changed the design document), possibly that document.

## Global Constraints

- Pins, as measured on 5 December 2026:
  - base `node:26-bookworm@sha256:9f86aa4ebc43c4d83c6c53ed61ec5b969a5204c6c59af9ff36a1d566b9b6218f`;
  - `pandoc-3.8.3-1-amd64.deb`, SHA-256 `d7fac78b58b8c8da39254955eff321233ab97d74e8b2d461c0f0719a1fb5f357`;
  - `plantuml-epl-1.2026.2.jar`, SHA-256 `263240cea1166eebc404dc6f8f5bb868ae0b74cc45f5a3aada3df6e764bfa92b`;
  - `respec` `^37.6.0` (the newest release at least 14 days old on 5 December), `engines.node` `>=26`.
- The lockfile is made with `npm install --package-lock-only --ignore-scripts --before=<date 14 days ago>`.
- Debian packages on the pinned base are not version-pinned (as the design says).
- **Frozen, never written:** `rdf/0.4.0` to `rdf/0.4.3`, `serve_api/data/0.4.3/`, `html/public/0.4.0` to `0.4.3`, `serve_api/respec/0.4.0` to `0.4.3`. Before every commit: `git diff --stat acc -- rdf/0.4.[0-3] serve_api/data/0.4.3 html/public/0.4.[0-3] serve_api/respec/0.4.[0-3]` is empty.
- `hasPart` points to `Rule` only, in `rdf/0.4.4/cprmv.ttl`. `serve_api/data/` stays what `rdf/0.4.4/` defines (`scripts/bump-vocabulary.py`'s check), so the change reaches the API image for 0.4.4 only.
- Workflow rules as elsewhere: actions pinned by commit hash, `persist-credentials: false`, a read-only token, values through `env:`.
- `spec` is not a required check in this pull request.
- `test` and `build` keep their names.
- No `CHANGELOG.md` entry: 0.4.4's is written at the release.
- Every commit needs the owner's approval first: stage, report, hand over the check and its expected result, and wait. No attribution lines. Never bypass a hook.
- Never run the build or `shaclgen.py` in the checkout outside the step that says so. Experiments go in a scratch copy.

**The checks** (from the repository root):

- generator and scripts: `python -m pytest html/test scripts/test -q`
- API: `cd serve_api && pytest -q` (Linux only: in `python:3.14-bookworm` on Windows), 50 at the start
- shell: `bats scripts/test` (in a Linux container on Windows), and shellcheck on every `*.sh`

## Review Focus

1. Nothing published for 0.4.3 or earlier changes: the folders in the Global Constraints, and `/0.4.3/methods/...` from the API. Every task.
2. The build runs as a user whose files are not owned by root, on Linux and in Git Bash on Windows: no file in the checkout ends up owned by root, and no path is mangled by MSYS. Task 2.
3. The Logius profile, fetched during the render, has changed: `spec` fails with a message that says to rebuild and commit, not with a bare diff. Task 4.
4. A pull request that touches only `serve_api/` outside its data and requirements: `spec` does not run. Task 4.
5. Two builds in the same image give the same PNGs: if not, the PNGs move to "must build" and the design says so. Task 3.
6. `scripts/build-spec.sh` with a dirty `html/public/` or a stale `node_modules` from a macOS install: the build gives the same result as on a clean checkout. Task 2.

---

### Task 1: The generator's output fixes

**Files:**
- Modify: `rdf/0.4.4/cprmv.ttl` (`rdfs:range` of `cprmv:hasPart`); `serve_api/data/cprmv.ttl` copied from it with the Makefile's `methods` logic (`scripts/bump-vocabulary.py`'s `regenerate_data`), not edited separately
- Modify: `html/shaclgen.py` (`read_properties`, `render_diagram`, `module_readme`)
- Modify: `html/test/test_shaclgen.py`, `html/test/test_shaclgen_output.py`, `html/README.md`, `README.md` (the restore-the-arrows note from #61, if any is left)
- Delete: `html/test/expected/`, the 25 leftover `html/puml/class.*.puml`
- Regenerate: `html/puml/*.puml`, `html/ch03.md`, `html/modules.md` (with `python shaclgen.py` in `html/`)

**Interfaces:**
- Produces: `ReadRules.ranges_outside_classes` removed; `rdfs:range` counts when it is one of the classes read, or outside them and not from OWL, but only for a property that the shapes give neither a class nor a datatype.
- Produces: `property_name(uri: URIRef) -> str`, the fragment or else the last path segment.

- [ ] **Step 1: Write the failing tests**

```python
def test_rdfs_range_is_used_when_the_shapes_give_no_class(shaclgen): ...
    # cprmv:p rdfs:range cprmv:B, a shape on A without sh:class -> ranges == [B]
def test_a_shape_class_wins_over_rdfs_range(shaclgen): ...
    # cprmv:p rdfs:range cprmv:A ; shape sh:class cprmv:B -> ranges == [B]  (isBasedOn's case)
def test_a_datatype_wins_over_rdfs_range(shaclgen): ...
    # shape sh:datatype xsd:string -> ranges == []
def test_a_method_property_has_its_name_in_the_diagram(shaclgen): ...
    # https://cprmv.open-regels.nl/<v>/methods/hasX on class A -> "        hasX" in the lines
def test_a_module_readme_is_found_for_a_name_with_dashes(shaclgen, tmp_path): ...
    # module "open-regels.nl" -> rdf/<v>/methods/open-regels.nl/README.md is read
```

In `test_shaclgen_output.py`, a test that `class.Rule.puml`, `class.RuleSet.puml` and `overview.puml` as **generated** hold `Rule --> "0..*" Rule : hasPart` and `RuleSet --> "0..*" Rule : hasPart`, and that `overview.puml` has no `isBasedOn` arrow between `Rule` and `RuleSet`.

- [ ] **Step 2: Run the generator check.** Expected: the new tests fail; the existing ones pass.

- [ ] **Step 3: Implement and regenerate**

- the range rule in `read_properties`/`read_shapes`, `property_name` in `render_diagram`, and `module_readme` that tries the folder name as given before the `-` to `.` form;
- `cprmv:hasPart rdfs:range cprmv:Rule` in `rdf/0.4.4/cprmv.ttl`; then `serve_api/data/` regenerated from `rdf/0.4.4/` (byte-equal to `make methods`);
- delete `html/test/expected/`, the 25 leftovers, `NOT_AS_COMMITTED`, `LEFTOVERS`, `PINNED`, `test_the_diagrams_with_hand_made_arrows_are_as_expected` and the arrow-count test (the new generated-arrow test replaces it); `REGENERATE` and `html/README.md` say "run `sh scripts/build-spec.sh`";
- run `python shaclgen.py` in `html/` once, in the checkout.

- [ ] **Step 4: Check what changed**

Run: `git diff --stat -- html/puml html/*.md rdf serve_api/data` and read `git diff -- html/ch03.md html/modules.md rdf serve_api/data/cprmv.ttl`.
Expected:
- `rdf/0.4.4/cprmv.ttl` and `serve_api/data/cprmv.ttl`: only the `hasPart` range; nothing under `rdf/0.4.3` or `serve_api/data/0.4.3`;
- `ch03.md`: only the two `hasPart` rows (range `Rule`, `0..*`);
- `modules.md`: only the README text of `open-regels.nl` added;
- `.puml`: the three `hasPart` files, the 11 method diagrams with names, and the 25 deletions. Anything else is a finding: stop and rule.

Run: all checks. Expected: generator and scripts tests pass (counts in the ledger, including `test_vocabulary_version.py`), API 50 passed (with `/0.4.3/methods/...` unchanged).

- [ ] **Step 5: Stage, hand over, commit after approval**

```
fix(spec): hasPart is an arrow to Rule, method properties have names
```

---

### Task 2: The build image and the build script

**Files:**
- Create: `html/build.Dockerfile`, `html/build.sh`, `scripts/build-spec.sh`, `.dockerignore` entries if the build context needs them
- Modify: `html/package.json` (`build` is `sh build.sh`; remove `get-plantuml` and `config`; `respec` `^37.6.0`; `engines`), `html/package-lock.json`
- Modify: `scripts/bump-vocabulary.py` (closing message and docstring: the ReSpec build is `sh scripts/build-spec.sh`) and its test, if the test names the message
- Delete: `html/full-package.json`, and its entry in `scripts/bump-vocabulary.py`'s `PLACES`
- Modify: `renovate.json` only if the Dockerfile's base digest is not picked up by the existing `docker:pinDigests` setup (check, do not assume)

**Interfaces:**
- Produces: image tag `cprmv-spec-build:local`; `sh scripts/build-spec.sh` exits 0 and writes only under `html/` and `serve_api/respec/`, never in the frozen folders.

- [ ] **Step 1: The lockfile**

In `html/`: set the `respec` range and `engines`, then `npm install --package-lock-only --ignore-scripts --before=2026-11-21`.
Run: `npm audit --package-lock-only` in `html/`. Expected: `found 0 vulnerabilities`. If not, stop and report: the expected fix of #21 does not hold.

- [ ] **Step 2: The Dockerfile**

The tools in the Global Constraints. pandoc and the jar are fetched with `curl -fsSL` and checked with `sha256sum -c` in the same `RUN`. rdflib: `pip install --require-hashes -r serve_api/requirements.txt` into `/opt/venv`. `npm ci` runs in the build script, not in the image, because `node_modules` lives in the mounted checkout; the image sets `PUPPETEER_SKIP_DOWNLOAD=1` and `PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium`. A non-root user is not baked in: `build-spec.sh` passes `--user`.

- [ ] **Step 3: `html/build.sh`**

The seven steps of the design, `set -eu`, POSIX. Step 2 removes `puml/*.puml`, `media/class.*.png` and the four generated Markdown files first. `npm ci --no-audit --no-fund` runs first, so a macOS `node_modules` is replaced. The version is read from `package.json` and validated as in the design. It writes `public/<version>/` and `serve_api/respec/<version>/` and the top level of `serve_api/respec/` only. Shellcheck clean.

- [ ] **Step 4: `scripts/build-spec.sh`**

`docker build -f html/build.Dockerfile -t cprmv-spec-build:local .` and then `docker run --rm --user "$(id -u):$(id -g)" -v "<repo>:/w" -w /w/html -e HOME=/tmp cprmv-spec-build:local sh build.sh`. On Git Bash it sets `MSYS_NO_PATHCONV=1` and uses `pwd -W`. Shellcheck clean.

- [ ] **Step 5: Build in a scratch copy, twice**

Run `sh scripts/build-spec.sh` in a scratch clone of this branch. Then run it again.
Expected:
- exit 0 both times;
- no file owned by root (`find . -user 0` in the copy, on Linux; on Windows check that nothing is left that cannot be deleted);
- the frozen folders unchanged (`git status --porcelain` lists nothing under them);
- `git status --porcelain` after the second run equals that after the first (excluding `*.pdf`).
Record in the ledger whether the PNGs of run 1 and run 2 are byte-identical.

- [ ] **Step 6: Check the render**

In the scratch copy, compare `html/public/0.4.4/index.html` with the committed `html/public/0.4.3/index.html`, with `0.4.3` replaced by `0.4.4` in the latter.
Expected: differences only in the dates (`publishDate`, `previousPublishVersion`/`previousPublishDate`), the `hasPart` rows, the method property names, the `open-regels.nl` text, and nothing from the respec upgrade. Any other difference: stop and report it with the lines.

- [ ] **Step 7: Stage (without the build output), hand over, commit after approval**

```
build(spec): build the specification in a pinned container
```

---

### Task 3: The first 0.4.4 build

**Files:**
- Create: `html/public/0.4.4/`, `serve_api/respec/0.4.4/`
- Regenerate: `html/media/*.png` (generated ones), `serve_api/respec/` (top level, now 0.4.4)
- Delete: the PNGs of the 25 leftovers in `html/media/` and `serve_api/respec/media/` (top level), not in any versioned folder

- [ ] **Step 1: Build in the checkout**

Run: `sh scripts/build-spec.sh`. Expected: exit 0.

- [ ] **Step 2: Check what changed**

Run: `git status --porcelain` and `git diff --stat`.
Expected: changes only under `html/media/`, `html/public/0.4.4/`, `serve_api/respec/0.4.4/` and the top level of `serve_api/respec/`; the frozen-folders check is empty. HTML as in Task 2, Step 6.

- [ ] **Step 3: The API still serves the specification**

Run: the API check. Expected: 50 passed. `/respec/` now shows 0.4.4.

- [ ] **Step 4: Ask the owner to look**

Hand over: open `html/public/0.4.4/index.html` and `cprmv.pdf`, and look at the `Rule`, `RuleSet` and overview diagrams and one method diagram. Wait for the answer.

- [ ] **Step 5: Stage, hand over, commit after approval**

```
docs(spec): the first build of the 0.4.4 specification
```

---

### Task 4: The `spec` check

**Files:**
- Create: `.github/workflows/spec.yml`
- Modify: `.github/workflows/ci.yml` (shellcheck covers the new scripts; check the existing `git ls-files` glob first)

**Interfaces:**
- Consumes: `scripts/build-spec.sh`.

- [ ] **Step 1: The workflow**

Name "Specification", job `spec`. On `pull_request` and `push` to `acc` and `main` with `paths`: `html/**`, `rdf/**`, `serve_api/data/**`, `serve_api/respec/**`, `serve_api/requirements.txt`, `scripts/build-spec.sh`, `.github/workflows/spec.yml`; and `workflow_dispatch`.

Steps:
1. checkout (pinned, `persist-credentials: false`);
2. `docker/setup-buildx-action` and `docker/build-push-action` with `load: true`, `push: false`, `cache-from/to: type=gha` (pinned by commit, as in `ci.yml`), tag `cprmv-spec-build:local`;
3. run the image as `build-spec.sh` does (or call the script with an option that skips `docker build`);
4. compare: `git status --porcelain -- . ':!*.pdf'` must be empty. On failure, print the list and the message: "The committed specification differs from what the sources build. Run `sh scripts/build-spec.sh` and commit the result. If you changed nothing in html/ or rdf/, the Logius ReSpec profile may have changed." A change under a frozen folder gets its own message: "the build wrote the published specification of an earlier version";
5. the PDF exists and is larger than 100 kB;
6. upload `html/public/<version>/` (version from `html/package.json`) as artifact `specification`, retention 30 days (`actions/upload-artifact` pinned).

`permissions: contents: read`. `timeout-minutes: 30`.

- [ ] **Step 2: Lint**

Run zizmor and actionlint as the repository does for workflows (`zizmor.yml`). Expected: no findings.

- [ ] **Step 3: Stage, hand over, commit after approval, and push**

```
ci(spec): check that the committed specification is what the sources build
```

After the push: the `spec` run on the pull request is green, and its artifact is there. If the PNGs differ between the runner and the local build, that is Review Focus 5: record it, make PNGs "must build", and update the design.

---

### Task 5: The daily `npm audit`, `publishDate` at the release, and the documentation

**Files:**
- Bring in: the commit of `chore/npm-audit` (479e6bb), with `git cherry-pick`; resolve against current `acc`
- Modify: `.claude/commands/bump-release.md` step 2 (a new vocabulary version: set `publishDate` to the release date, `sh scripts/build-spec.sh`, commit on the release branch)
- Modify: `README.md` ("Building the specification"; "Raising the vocabulary version" names the build), `html/README.md` (the toolchain list goes), `SECURITY-PIPELINE.md` (pin register: base digest, pandoc and PlantUML with checksums, Node 26 for the build; checks table: `spec`; the remaining #21 item; the daily audit covers `html/package-lock.json`)

- [ ] **Step 1: Cherry-pick and test**

Run: `bats scripts/test` and `sh scripts/audit-npm-lock.sh html html`. Expected: bats green; the audit exits 0 on the new lockfile.

- [ ] **Step 2: The documentation and `/bump-release`**

As in the design's "Docs" and "Vocabulary 0.4.4".

- [ ] **Step 3: All checks.** Expected: all green, the frozen-folders check empty.

- [ ] **Step 4: Stage, hand over, commit after approval, push, and mark #41 ready for review**

```
ci(audit): audit the ReSpec build lockfile daily
docs: building the specification
```

---

### After the tasks

1. A fresh reviewer on the whole branch, with the Review Focus.
2. The pull request description: closes #24 and #21; the `hasPart` correction in 0.4.4 and that it reaches the API image for 0.4.4 only; 0.4.3 untouched; the deleted leftovers; how to look at the artifact; `publishDate` set at the release; and that `spec` can join the rulesets after a release.
3. After the merge: Semgrep's Supply Chain findings on `acc` are checked (33 expected to close; the Brotli finding on puppeteer may stay).
