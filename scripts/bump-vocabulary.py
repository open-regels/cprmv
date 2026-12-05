#!/usr/bin/env python3
"""Moves CPRMV to a new vocabulary version: python scripts/bump-vocabulary.py 0.4.5

A released vocabulary is frozen; new work goes into a new version (issue #59).
From the repository root, this:

1. reads the version in every place it is written (the API's in
   serve_api/pyproject.toml, the specification's in html/package.json, and the
   rest below) and stops unless they all agree, the new version is higher,
   rdf/<new>/ does not exist yet, serve_api/data/ is what rdf/<old>/ defines, and
   the generator can run (rdflib);
2. copies rdf/<old>/ to rdf/<new>/ and replaces the old version with the new one
   in every text file there, as static files (whole versions only: 0.4.30 and
   10.4.3012 stay as they are). macOS .DS_Store files are not copied;
3. freezes the old version's method knowledge in serve_api/data/<old>/, so that
   its method IRIs keep resolving (serve_api/src/serve.py, FROZEN_METHODS), and
   sets the new version in every place; in html/js/config.js the old version
   and its publishDate become the previous publication;
4. regenerates serve_api/data/ from rdf/<new>/, as `make methods` does, and the
   specification's Markdown and diagrams (html/shaclgen.py).

Every check is made before anything is written; if the generator fails after
all, the script says what was written and how to finish or undo it. Left by
hand: publishDate in html/js/config.js and the ReSpec build, at publication, and
the CHANGELOG.md entry at the release.

Standard library only: the requirements-review job tests it with nothing else
installed. shaclgen.py, which it runs, needs rdflib.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

# MAJOR.MINOR.PATCH without leading zeros, so a version has one spelling.
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
METHOD_FILES = ("cprmvmethods.ttl", "cprmv.ttl")
CONFIG_JS = "html/js/config.js"

# Where a version is written: (file, what, pattern whose group 1 is the version,
# required). The first match in the file is the one read and set.
PLACES = (
    ("serve_api/pyproject.toml", "version", r'^version = "([^"\n]*)"', True),
    ("html/package.json", "version", r'^\s*"version":\s*"([^"\n]*)"', True),
    ("html/package.json", "main", r'^\s*"main":\s*"([^"\n]*)"', True),
    (CONFIG_JS, "publishVersion", r'\bpublishVersion:\s*"([^"\n]*)"', True),
    ("html/js/organisation-config.js", "link to the standard",
     r'standaarden\.open-regels\.nl/standards/cprmv/([^/"\n]*)/', True),
    # Removed by the container build (#41); set while it exists.
    ("html/full-package.json", "version", r'^\s*"version":\s*"([^"\n]*)"', False),
    ("html/full-package.json", "main", r'^\s*"main":\s*"([^"\n]*)"', False),
)
# Files in which every whole version is replaced, as in the vocabulary.
RENUMBERED = ("serve_api/test/cprmvmethods.test.ttl",)


class Refused(Exception):
    """A check failed; nothing has been written."""


def as_tuple(version):
    return tuple(int(part) for part in version.split("."))


def replace_version(text, old, new):
    """text with every whole old version replaced by new.

    Whole means: not part of a longer number, so not preceded by a digit or a '.',
    and not followed by a digit or by '.' and a digit.
    """
    return re.sub(r"(?<![0-9.])" + re.escape(old) + r"(?![0-9]|\.[0-9])", new, text)


def current_versions(repo):
    """The version in each place, and the highest rdf/<version>/; None where there is none."""
    versions = {}
    for path, what, pattern, required in PLACES:
        file = repo / path
        if not file.exists():
            if required:
                versions[f"{path} ({what})"] = None
            continue
        match = re.search(pattern, file.read_text(encoding="utf-8"), re.MULTILINE)
        versions[f"{path} ({what})"] = match.group(1) if match else None
    folders = [p.name for p in (repo / "rdf").iterdir() if p.is_dir() and VERSION.fullmatch(p.name)]
    versions["rdf/ (latest folder)"] = max(folders, key=as_tuple) if folders else None
    return versions


def lf(content):
    """content with CRLF line endings as LF (a Windows checkout has CRLF)."""
    return content.replace(b"\r\n", b"\n")


def same_text(a, b):
    """Equal apart from line endings."""
    return lf(a.read_bytes()) == lf(b.read_bytes())


def built_data(repo, version):
    """What the Makefile's methods target makes from rdf/<version>/: {file name: content}.

    cprmv.ttl; cprmvmethods.ttl followed by every methods/*/method.ttl in folder
    order, concatenated as cat does; and every methods/*/*.xsl.
    """
    source = repo / "rdf" / version
    methods = b"".join(p.read_bytes() for p in sorted((source / "methods").glob("*/method.ttl")))
    built = {
        "cprmv.ttl": (source / "cprmv.ttl").read_bytes(),
        "cprmvmethods.ttl": (source / "cprmvmethods.ttl").read_bytes() + methods,
    }
    for xsl in sorted((source / "methods").glob("*/*.xsl")):
        built[xsl.name] = xsl.read_bytes()
    return built


def data_matches_vocabulary(repo, version):
    """True if serve_api/data/ holds the method knowledge rdf/<version>/ defines."""
    data = repo / "serve_api/data"
    built = built_data(repo, version)
    return all((data / f).exists() and lf((data / f).read_bytes()) == lf(built[f]) for f in METHOD_FILES)


def generator_can_run(run):
    """True if the interpreter can import rdflib, which html/shaclgen.py needs."""
    try:
        run([sys.executable, "-c", "import rdflib"], check=True, capture_output=True)
    except (subprocess.CalledProcessError, OSError):
        return False
    return True


def frozen_copy_matches(repo, old):
    """True if serve_api/data/<old>/ exists and holds the current method knowledge."""
    data = repo / "serve_api/data"
    return all((data / old / f).exists() and same_text(data / old / f, data / f) for f in METHOD_FILES)


def check(repo, new, run):
    """The current version, after every check; raises Refused."""
    if not VERSION.fullmatch(new):
        raise Refused(f"{new!r} is not a version MAJOR.MINOR.PATCH")
    versions = current_versions(repo)
    found = set(versions.values())
    if len(found) != 1 or None in found:
        lines = "\n".join(f"  {place}: {version or 'not found'}" for place, version in versions.items())
        raise Refused(f"the version places do not agree:\n{lines}")
    old = found.pop()
    if as_tuple(new) <= as_tuple(old):
        raise Refused(f"{new} is not higher than the current version {old}")
    if (repo / "rdf" / new).exists():
        raise Refused(f"rdf/{new}/ exists already")
    # The frozen copy is serve_api/data/ as it is, so it must be what rdf/<old>/ defines.
    if not data_matches_vocabulary(repo, old):
        raise Refused(
            f"serve_api/data/ is not what rdf/{old}/ defines; run make methods in serve_api/ "
            "(or regenerate it otherwise), commit it, and bump again"
        )
    if (repo / "serve_api/data" / old).exists() and not frozen_copy_matches(repo, old):
        raise Refused(f"serve_api/data/{old}/ exists and differs from the current method knowledge")
    if not generator_can_run(run):
        raise Refused(f"{sys.executable} cannot import rdflib, which html/shaclgen.py needs")
    return old


def copy_vocabulary(repo, old, new):
    """rdf/<old>/ copied to rdf/<new>/ and renumbered; returns the files that changed."""
    source, target = repo / "rdf" / old, repo / "rdf" / new
    changed = []
    for file in sorted(source.rglob("*")):
        if not file.is_file() or file.name.endswith(".DS_Store"):
            continue
        destination = target / file.relative_to(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = file.read_bytes()
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            shutil.copy2(file, destination)
            continue
        renumbered = replace_version(text, old, new)
        destination.write_bytes(renumbered.encode("utf-8"))
        if renumbered != text:
            changed.append(destination)
    return changed


def freeze_methods(repo, old):
    """The current method knowledge copied to serve_api/data/<old>/, unless it is there."""
    data = repo / "serve_api/data"
    if frozen_copy_matches(repo, old):
        return
    if (data / old).exists():
        raise Refused(f"serve_api/data/{old}/ exists and differs from the current method knowledge")
    (data / old).mkdir()
    for f in METHOD_FILES:
        shutil.copy2(data / f, data / old / f)


def set_versions(repo, old, new):
    """The new version in every place, and in the renumbered files."""
    for path, _, pattern, _ in PLACES:
        file = repo / path
        if not file.exists():
            continue
        text = file.read_bytes().decode("utf-8")
        match = re.search(pattern, text, re.MULTILINE)
        if match and match.group(1) == old:
            text = text[: match.start(1)] + new + text[match.end(1):]
            file.write_bytes(text.encode("utf-8"))
    for path in RENUMBERED:
        file = repo / path
        if file.exists():
            file.write_bytes(replace_version(file.read_bytes().decode("utf-8"), old, new).encode("utf-8"))
    set_previous_publication(repo / CONFIG_JS, old)


def set_previous_publication(config, old):
    """In the ReSpec configuration, the old version becomes the previous publication.

    previousPublishVersion becomes old, and previousPublishDate the publishDate of
    old. publishDate itself is left: it is set when the new version is published.
    """
    if not config.exists():
        return
    text = config.read_bytes().decode("utf-8")
    published = re.search(r'\bpublishDate:\s*"([^"\n]*)"', text)
    if not published:
        return
    for name, value in (("previousPublishVersion", old), ("previousPublishDate", published.group(1))):
        match = re.search(rf'\b{name}:\s*"([^"\n]*)"', text)
        if match:
            text = text[: match.start(1)] + value + text[match.end(1):]
    config.write_bytes(text.encode("utf-8"))


def regenerate_data(repo, version):
    """serve_api/data/ from rdf/<version>/, as the Makefile's methods target does."""
    data = repo / "serve_api/data"
    data.mkdir(parents=True, exist_ok=True)
    for name, content in built_data(repo, version).items():
        (data / name).write_bytes(content)


def main(argv, repo, run=subprocess.run):
    if len(argv) != 1:
        print("usage: python scripts/bump-vocabulary.py <new version>", file=sys.stderr)
        return 2
    new = argv[0]
    try:
        old = check(repo, new, run)
    except Refused as e:
        print(f"bump-vocabulary: {e}; nothing was changed", file=sys.stderr)
        return 1
    changed = copy_vocabulary(repo, old, new)
    freeze_methods(repo, old)
    set_versions(repo, old, new)
    regenerate_data(repo, new)
    try:
        run([sys.executable, "shaclgen.py"], cwd=repo / "html", check=True)
    except (subprocess.CalledProcessError, OSError) as e:
        print(
            f"bump-vocabulary: the bump to {new} is incomplete: html/shaclgen.py failed ({e}).\n"
            f"Everything else is written: rdf/{new}/, serve_api/data/{old}/, the version places "
            "and serve_api/data/. A rerun is refused, because the version is already set.\n"
            "To finish: fix the cause, then run python shaclgen.py in html/.\n"
            "To undo (this also discards other uncommitted changes in those folders):\n"
            f"  git restore -- serve_api html && git clean -fd -- rdf/{new} serve_api/data/{old}",
            file=sys.stderr,
        )
        return 1
    print(f"Vocabulary {old} -> {new}:")
    print(f"  rdf/{new}/ copied from rdf/{old}/, {len(changed)} files renumbered")
    print(f"  serve_api/data/{old}/ holds the method knowledge of {old}")
    print("  the version set in " + ", ".join(dict.fromkeys(p for p, *_ in PLACES if (repo / p).exists())))
    print("  serve_api/data/ and the specification's Markdown and diagrams regenerated")
    print(f"  in {CONFIG_JS}, {old} is now the previous publication")
    print(f"Left by hand: publishDate in {CONFIG_JS} and the ReSpec build of {new}, at publication;")
    print("and the CHANGELOG.md entry at the release.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], Path(__file__).resolve().parent.parent))
