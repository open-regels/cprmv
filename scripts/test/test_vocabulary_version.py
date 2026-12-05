"""The vocabulary version is the same in every place it is written (issue #59)."""
import importlib.util
import re
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "bump-vocabulary.py"
spec = importlib.util.spec_from_file_location("bump_vocabulary", SCRIPT)
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

REPO = SCRIPT.parent.parent


def test_the_version_places_agree():
    versions = B.current_versions(REPO)
    assert None not in versions.values(), versions
    assert len(set(versions.values())) == 1, (
        f"the version places disagree: {versions}. "
        "Change the version with python scripts/bump-vocabulary.py <version>."
    )


def test_every_frozen_methods_folder_is_a_released_version():
    current = B.current_versions(REPO)["serve_api/pyproject.toml (version)"]
    data = REPO / "serve_api/data"
    frozen = [p for p in data.iterdir() if p.is_dir() and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", p.name)]
    assert frozen, "serve_api/data/ holds no frozen version; 0.4.3 at least"
    for folder in frozen:
        assert (REPO / "rdf" / folder.name).is_dir(), f"{folder} has no rdf/{folder.name}/"
        assert B.as_tuple(folder.name) <= B.as_tuple(current), f"{folder} is newer than {current}"
        assert sorted(p.name for p in folder.iterdir()) == sorted(B.METHOD_FILES), folder
