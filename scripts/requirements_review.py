#!/usr/bin/env python3
"""requirements_review.py — what a change to the requirements files contains.

A dependency pull request shows its reviewer the direct change. What moves is
`serve_api/requirements.txt` and `requirements-dev.txt`, which pip-compile
writes and nobody reads: a new transitive pin, a downgrade, a pin that lost
its hashes, a package from somewhere other than PyPI. This compares the base
and head copies of both files as data and says which of those happened, the
Python counterpart of linked-data-explorer's scripts/lockfile-diff.mjs (spec
§4.1, docs/superpowers/specs/2026-11-28-dependency-register-gate-design.md).
It runs before scripts/dependency_gate.py, which compares the hashes with PyPI.

Blocking, over the whole head files (a bad line fails however it arrived):

- a line that is not one pip-compile writes for a package from PyPI: an option
  (`option`, or `source` when it changes where pip installs from), a direct
  reference, URL or path (`source`), a version that is not exact (`pin`), a
  pin without a sha256 `--hash` (`hashes`). The forms are listed below, and any
  other line is refused, so this check and pip cannot read a line differently;
- a package that is in a file twice (`twice`);
- a direct dependency of pyproject.toml without a pin (`manifest`).

Every pin that is added or changed is looked up on PyPI (the version endpoint).
A licence off the allow-list or none resolvable (added pins only; the precedence
of pypi_evidence.resolve_licence), no wheel for the image, a yanked version and an
environment marker are listed for the reviewer. They never block here;
dependency_gate.py refuses a version without a wheel.

Usage:
  python scripts/requirements_review.py <base-dir> <head-dir>
    [--config serve_api/lockfile-review.json] [--out review.md]
Each dir holds pyproject.toml, requirements.txt and requirements-dev.txt (a
serve_api/ layout).

Exit: 0 nothing blocking, 1 a blocking finding, 2 a file, the config or PyPI
could not be used, which must never read as clean. That includes a requirements
file that is not plain text or is cut off (see read_source and read_requirements)
and a pyproject.toml with settings for pip-compile (see gate_common.direct_groups).

Standard library only.
"""

import re
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_common as G  # noqa: E402
import pypi_evidence as E  # noqa: E402

FILES = (G.SHIPPED, G.DEV)
TITLE = "Requirements diff"


# --- scanning --------------------------------------------------------------


@dataclass
class Problem:
    rule: str
    file: str
    key: str
    detail: str


@dataclass
class Scan:
    pins: dict[str, G.Pin] = field(default_factory=dict)
    problems: list[Problem] = field(default_factory=list)


# The lines pip-compile writes with --generate-hashes and --strip-extras:
#
#     name==1.2.3 ; python_version < "3.15" \
#         --hash=sha256:<64 hex digits> \
#         --hash=sha256:<64 hex digits>
#         # via other
#
# The marker is optional, and extras are allowed. Spaces are spaces, not \s, and the
# text is ASCII (see read_source).
_PIN = re.compile(
    rf"({G._NAME})(?:\[[A-Za-z0-9._, -]*\])?==([A-Za-z0-9][A-Za-z0-9.!+_-]*)"
    r"(?: ; ([A-Za-z0-9 ._'\"<>=!~(),*+-]+?))?( \\)?"
)
_HASH = re.compile(r"    --hash=(sha256:[0-9a-f]{64})( \\)?")
_COMMENT = re.compile(r" *(?:#.*)?")

_SOURCE_OPTIONS = {
    "--index-url": "an index other than PyPI",
    "-i": "an index other than PyPI",
    "--extra-index-url": "an extra index",
    "--find-links": "a find-links location",
    "-f": "a find-links location",
    "--trusted-host": "a host trusted without TLS checks",
    "--editable": "an editable install",
    "-e": "an editable install",
    "--requirement": "another requirements file, which this review does not read",
    "-r": "another requirements file, which this review does not read",
    "--constraint": "a constraints file, which this review does not read",
    "-c": "a constraints file, which this review does not read",
}
_DIRECT_REF = re.compile(rf"({G._NAME})\s*(?:\[[^\]]*\])?\s*@\s*(\S+)")
_ARCHIVE = re.compile(r"\.(?:whl|zip|tar\.gz|tar\.bz2|tgz)$", re.I)


def _option(token: str) -> str:
    if token.startswith("--"):
        return token.split("=", 1)[0]
    return token[:2]


def _refused(line: str, file: str) -> Problem:
    """Why a line that is no pin, hash or comment is refused."""
    line = line.strip()
    first = line.split()[0]
    if first.startswith("--hash"):
        return Problem("hashes", file, line, "a --hash that is not part of a pin")
    if first.startswith("-"):
        what = _SOURCE_OPTIONS.get(_option(first))
        if what:
            return Problem("source", file, line, f"installs from {what}")
        return Problem("option", file, line, "an option, which changes how pip installs")
    ref = _DIRECT_REF.match(line)
    if ref:
        detail = f"direct reference to {G.code(ref.group(2))}"
        return Problem("source", file, G.normalise(ref.group(1)), detail)
    if "://" in line or first.startswith((".", "/", "~")) or _ARCHIVE.search(first):
        return Problem("source", file, first, "a URL or path, not a PyPI pin")
    return Problem("pin", file, line, "not name==version as pip-compile writes it")


def scan_requirements(text: str, file: str) -> Scan:
    """Every `name==version` pin of a requirements file, keyed by its normalised
    name, and every line that is not in one of the forms above. Never raises on
    content: a bad line is a finding (exit 1), not an unreadable file (exit 2)."""
    scan = Scan()
    pin: G.Pin | None = None
    more = False  # the previous line ended in "\", so a hash must follow

    def close():
        if pin and not pin.hashes:
            scan.problems.append(Problem("hashes", file, pin.name, "no --hash"))

    for line in text.splitlines():
        if more:
            m = _HASH.fullmatch(line)
            if m:
                pin.hashes.append(m.group(1))
                more = bool(m.group(2))
                continue
            detail = f"{G.code(line.strip())} where a sha256 --hash must follow"
            scan.problems.append(Problem("hashes", file, pin.name, detail))
            more = False
        if _COMMENT.fullmatch(line):
            continue
        m = _PIN.fullmatch(line)
        if not m:
            if line.strip():
                scan.problems.append(_refused(line, file))
            continue
        close()
        pin = G.Pin(G.normalise(m.group(1)), m.group(2), [], m.group(3))
        more = bool(m.group(4))
        if pin.name in scan.pins:
            scan.problems.append(Problem("twice", file, pin.name, "in the file twice"))
        else:
            scan.pins[pin.name] = pin
    close()
    return scan


# --- versions --------------------------------------------------------------

_VERSION = re.compile(
    r"^(?:(\d+)!)?(\d+(?:\.\d+)*)(?:[-_.]?(a|b|c|rc|alpha|beta|pre|preview)[-_.]?(\d*))?"
    r"(?:[-_.]?(?:post|rev|r)[-_.]?(\d*))?(?:[-_.]?dev[-_.]?(\d*))?(?:\+.*)?$",
    re.I,
)
_PRE = {"a": 0, "alpha": 0, "b": 1, "beta": 1, "c": 2, "rc": 2, "pre": 2, "preview": 2}


def _version_key(v: str):
    m = _VERSION.match(v.strip().lower().lstrip("v"))
    if not m:
        return None
    epoch, release, pre, pre_n, post, dev = m.groups()
    parts = [int(x) for x in release.split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    inf = float("inf")
    if pre:
        pre_key = (0, _PRE[pre], int(pre_n or 0))
    elif post is None and dev is not None:
        pre_key = (-1,)  # 1.0.dev1 sorts before 1.0a1
    else:
        pre_key = (1,)
    post_key = int(post or 0) if post is not None else -1
    dev_key = int(dev or 0) if dev is not None else inf
    return (int(epoch or 0), tuple(parts), pre_key, post_key, dev_key)


def compare_versions(a: str, b: str) -> int:
    """PEP 440 order for the forms pip-compile writes; text order for
    anything else."""
    ka, kb = _version_key(a), _version_key(b)
    if ka is None or kb is None:
        ka, kb = a, b
    return (ka > kb) - (ka < kb)


# --- the diff --------------------------------------------------------------


@dataclass
class Update:
    name: str
    old: str
    new: str
    downgrade: bool


@dataclass
class Diff:
    added: list[G.Pin]
    removed: list[G.Pin]
    updated: list[Update]
    rehashed: list[G.Pin]  # the same version with other hashes
    remarked: list[G.Pin]  # another environment marker
    changed: list[G.Pin]  # added, updated or rehashed: what may install other files

    @property
    def downgrades(self) -> list[Update]:
        return [u for u in self.updated if u.downgrade]


def diff_pins(base: dict[str, G.Pin], head: dict[str, G.Pin]) -> Diff:
    both = [(base[n], head[n]) for n in sorted(head) if n in base]
    added = [head[n] for n in sorted(head) if n not in base]
    moved = [(b, h) for b, h in both if b.version != h.version]
    rehashed = [h for b, h in both if b.version == h.version and set(b.hashes) != set(h.hashes)]
    return Diff(
        added=added,
        removed=[base[n] for n in sorted(base) if n not in head],
        updated=[
            Update(
                h.name,
                b.version,
                h.version,
                compare_versions(h.version, b.version) < 0,
            )
            for b, h in moved
        ],
        rehashed=rehashed,
        remarked=[h for b, h in both if b.marker != h.marker],
        changed=[*added, *(h for _, h in moved), *rehashed],
    )


# --- reading the files -----------------------------------------------------


def read_text(directory: Path, name: str, side: str) -> str:
    path = Path(directory) / name
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as err:
        why = getattr(err, "strerror", None) or err
        raise G.InputError(f"cannot read {name} in {side} ({path}): {why}") from err


# Control characters, without the line end \n.
_CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")
# What pip takes for the declaration of an encoding (PEP 263). pip looks for it in the
# first two lines that end in \n; here it is refused anywhere.
_DECLARATION = re.compile(rb"coding[:=]\s*[-\w.]")


def read_source(directory: Path, name: str, side: str) -> str:
    """A file that pip or pip-compile reads. The bytes are checked before anything
    decodes them or changes a line end, so there is one way to read the text.

    pip decodes a requirements file by its byte order mark, by an encoding declared in
    a comment, as UTF-8, or by the locale, and splits it on more characters than \\n.
    So such a file must be ASCII, with \\n or \\r\\n and no other control character, and
    must not declare an encoding, because not every encoding reads ASCII bytes as ASCII.
    pyproject.toml is always UTF-8, and may have tabs and characters outside ASCII."""
    path = Path(directory) / name
    toml = name == G.PYPROJECT
    try:
        data = path.read_bytes()
    except OSError as err:
        why = err.strerror or err
        raise G.InputError(f"cannot read {name} in {side} ({path}): {why}") from err
    try:
        text = data.decode("utf-8" if toml else "ascii").replace("\r\n", "\n")
        plain = not _CONTROL.search(text.replace("\t", "") if toml else text)
    except UnicodeDecodeError:
        plain = False
    if not plain or text.startswith("\ufeff"):
        what = (
            "UTF-8 text without a byte order mark or control characters"
            if toml
            else "only plain ASCII text with the line ends LF or CRLF"
        )
        raise G.InputError(f"{name} in {side} must be {what}")
    if not toml and _DECLARATION.search(data):
        raise G.InputError(f"{name} in {side} declares an encoding (coding: or coding=)")
    return text


def read_requirements(directory: Path, name: str, side: str) -> Scan:
    text = read_source(directory, name, side)
    lines = text.splitlines()
    if not text.endswith("\n") or lines[-1].endswith("\\"):
        raise G.InputError(f"{name} in {side} ends in the middle of a line or entry")
    scan = scan_requirements(text, name)
    if not scan.pins:
        raise G.InputError(f"{name} in {side} has no pinned package")
    return scan


@dataclass
class Side:
    """One side of the comparison: direct dependencies and pins."""

    groups: dict[str, set[str]]
    scans: dict[str, Scan]


def read_side(directory: Path, side: str) -> Side:
    groups = G.direct_groups(read_source(directory, G.PYPROJECT, side))
    return Side(groups, {f: read_requirements(directory, f, side) for f in FILES})


# pip-compile runs on Linux and leaves such a dependency out.
RECOMPILE = (
    "compile the requirements again. If that does not add it, its environment marker "
    'is false on Linux (such as sys_platform == "win32"): remove it, because the image '
    "never installs it"
)


def unpinned_direct(head: Side) -> list[Problem]:
    """Direct dependencies the compiled files do not have. The reverse, a pin that
    nothing asks for, is for the audit job: it recompiles, which drops such a pin."""
    why = f"in {G.PYPROJECT}, but not pinned: {RECOMPILE}"
    return [
        Problem("manifest", G.lock_file(group), name, why)
        for group, names in head.groups.items()
        for name in sorted(names)
        if name not in head.scans[G.lock_file(group)].pins
    ]


# --- PyPI lookups of changed pins ------------------------------------------


@dataclass
class PinFacts:
    licence: str | None
    licence_source: str | None
    wheel: str  # what the report says about wheels
    builds_from_source: bool
    yanked: bool = False


def pin_facts(name: str, version: str, *, fetch, sleep) -> PinFacts:
    release = E.fetch_release(name, version, fetch=fetch, sleep=sleep)
    if release is None:
        # scripts/dependency_gate.py blocks it.
        return PinFacts(None, None, "not on PyPI", False)
    licence, source = E.resolve_licence(release.info)
    target = release.target_wheel
    if any(E.is_pure(f.name) for f in release.files):
        wheel = "pure wheel"
    elif target:
        wheel = f"wheel {G.code(target)}"
    else:
        wheel = "no wheel for the image: builds from source"
    return PinFacts(licence, source, wheel, target is None, release.yanked)


# --- the report ------------------------------------------------------------


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _details(summary: str, lines: list[str]) -> list[str]:
    if not lines:
        return []
    return [
        "<details>",
        f"<summary>{summary}</summary>",
        "",
        *lines,
        "",
        "</details>",
        "",
    ]


def _section(title: str, lines: list[str]) -> list[str]:
    return [f"##### {title}", "", *lines, ""] if lines else []


def _merge(per_file: dict[str, list], key) -> list[tuple[object, list[str]]]:
    """One line per change across both files: runtime pins sit in both."""
    merged: dict = {}
    for file, items in per_file.items():
        for item in items:
            merged.setdefault(key(item), (item, []))[1].append(file)
    return sorted(merged.values(), key=lambda x: key(x[0]))


def render(problems: list[Problem], diffs: dict[str, Diff], facts: dict, allow: list[str]) -> str:
    verdict = (
        f"**✗ {_plural(len(problems), 'blocking finding')}** — the check fails."
        if problems
        else "**✓ No blocking findings.**"
    )
    counts = [
        f"- {G.code(f)}: {len(d.added)} added · {len(d.removed)} removed · "
        f"{len(d.updated)} updated · {len(d.downgrades)} downgraded"
        for f, d in diffs.items()
    ]
    added = _merge({f: d.added for f, d in diffs.items()}, lambda p: (p.name, p.version))
    removed = _merge({f: d.removed for f, d in diffs.items()}, lambda p: (p.name, p.version))
    updated = _merge({f: d.updated for f, d in diffs.items()}, lambda u: (u.name, u.old, u.new))

    def where(files):
        return ", ".join(files)

    def licence_text(x: PinFacts):
        return f"{G.code(x.licence)} ({x.licence_source})" if x.licence else "_none resolvable_"

    def pin_line(pin, files):
        return f"- {G.code(pin.name)} {G.code(pin.version)} — {where(files)}"

    def pins_of(field: str):
        return _merge(
            {f: getattr(d, field) for f, d in diffs.items()},
            lambda p: (p.name, p.version),
        )

    changed = pins_of("changed")
    from_source = [pin_line(p, f) for p, f in changed if facts[(p.name, p.version)].builds_from_source]
    yanked = [pin_line(p, f) for p, f in changed if facts[(p.name, p.version)].yanked]
    markers = [
        f"{pin_line(p, f)} — {G.code(p.marker or 'no marker')}"
        for p, f in [*(x for x in added if x[0].marker), *pins_of("remarked")]
    ]
    rehashed = [pin_line(p, f) for p, f in pins_of("rehashed")]

    off_list, added_lines = [], []
    for pin, files in added:
        x = facts[(pin.name, pin.version)]
        head = f"- {G.code(pin.name)} {G.code(pin.version)}"
        if x.licence is None or not E.licence_allowed(x.licence, allow):
            off_list.append(f"{head} — {licence_text(x)} — {where(files)}")
        added_lines.append(f"{head} — {where(files)} — {licence_text(x)} — {x.wheel}")

    def update_line(u, files):
        return f"- {G.code(u.name)} {G.code(u.old)} → {G.code(u.new)} — {where(files)}" + (
            " — **downgrade**" if u.downgrade else ""
        )

    lines = [
        f"#### {TITLE}",
        "",
        verdict,
        "",
        *counts,
        "",
        *_section(
            "Blocking",
            [f"- **{p.rule}** {G.code(p.file)} {G.code(p.key)}: {p.detail}" for p in problems],
        ),
        *_section(
            "Downgrades",
            [f"- {G.code(u.name)} {G.code(u.old)} → {G.code(u.new)} — {where(f)}" for u, f in updated if u.downgrade],
        ),
        *_section("New pins without a licence on the allow-list", off_list),
        *_section(
            f"No wheel for {E.TARGET}: pip runs the package's own build code",
            from_source,
        ),
        *_section("Withdrawn (yanked) by the maintainers", yanked),
        *_section("Only installed where a condition holds", markers),
        *_details(f"Added ({len(added)})", added_lines),
        *_details(
            f"Removed ({len(removed)})",
            [f"- {G.code(p.name)} {G.code(p.version)} — {where(f)}" for p, f in removed],
        ),
        *_details(f"Updated ({len(updated)})", [update_line(u, f) for u, f in updated]),
        *_details(f"Same version, other hashes ({len(rehashed)})", rehashed),
    ]
    return "\n".join(lines).rstrip() + "\n"


def render_failure(message: str) -> str:
    return "\n".join(
        [
            f"#### {TITLE}",
            "",
            "**✗ The requirements review could not run** — the check fails.",
            "",
            G.code(message),
            "",
        ]
    )


# --- the command line ------------------------------------------------------


def option(args: list[str], name: str) -> str | None:
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            raise G.InputError(f"{name} needs a value")
        return args[i + 1]
    return None


def positionals(args: list[str]) -> list[str]:
    return [a for i, a in enumerate(args) if not a.startswith("--") and not (i > 0 and args[i - 1].startswith("--"))]


def run(args: list[str], *, fetch=E.urllib_fetch, sleep=time.sleep) -> tuple[int, str]:
    pos = positionals(args)
    if len(pos) != 2:
        raise G.InputError("usage: requirements_review.py <base-dir> <head-dir> [--config file] [--out file]")
    base_dir, head_dir = (Path(p) for p in pos)
    config = Path(option(args, "--config") or head_dir / "lockfile-review.json")
    policy = G.parse_policy(read_text(config.parent, config.name, "config"), str(config))
    base, head = read_side(base_dir, "base"), read_side(head_dir, "head")
    diffs = {f: diff_pins(base.scans[f].pins, head.scans[f].pins) for f in FILES}
    problems = [p for f in FILES for p in head.scans[f].problems]
    problems += unpinned_direct(head)
    facts = {
        key: pin_facts(*key, fetch=fetch, sleep=sleep)
        for key in sorted({(p.name, p.version) for d in diffs.values() for p in d.changed})
    }
    report = render(problems, diffs, facts, policy.allow_licenses)
    return (1 if problems else 0), report


def describe(err: BaseException) -> str:
    if isinstance(err, (G.InputError, E.FetchError)):
        return str(err)
    return f"{type(err).__name__}: {err}"


def main(argv: list[str], *, fetch=E.urllib_fetch, sleep=time.sleep) -> int:
    out = None
    try:
        out = option(argv, "--out")
        status, report = run(argv, fetch=fetch, sleep=sleep)
    except Exception as err:
        # Anything unexpected is exit 2 too: a crash must not read as clean.
        if not isinstance(err, (G.InputError, E.FetchError)):
            traceback.print_exc()
        print(f"requirements_review: {describe(err)}", file=sys.stderr)
        report, status = render_failure(describe(err)), 2
    if out:
        Path(out).write_text(report, encoding="utf-8")
    else:
        sys.stdout.write(report)
    return status


if __name__ == "__main__":
    # Windows gives a pipe an encoding without the characters of the report.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
