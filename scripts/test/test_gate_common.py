"""Tests for scripts/gate_common.py. No network: every input is a string or a
file of this repository."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "gate_common.py"
spec = importlib.util.spec_from_file_location("gate_common", SCRIPT)
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

REPO = SCRIPT.parent.parent
LONG = "x" * 40


def test_normalise_pep503():
    assert G.normalise("Ruamel.YAML") == "ruamel-yaml"
    assert G.normalise("zope_interface") == "zope-interface"
    assert G.normalise("A-_.b") == "a-b"


def test_code_span():
    assert G.code("a`b\nc") == "`a'b c`"


def test_lock_file_per_group():
    assert G.lock_file("runtime") == "requirements.txt"
    assert G.lock_file("dev") == G.lock_file("tools") == "requirements-dev.txt"


def test_direct_groups_real_pyproject():
    # The shape of the real file, not its contents: a test that lists the
    # dependencies would fail every pull request that adds or removes one,
    # and this job is a required check.
    groups = G.direct_groups((REPO / "serve_api" / "pyproject.toml").read_text(encoding="utf-8"))
    assert set(groups) == {"runtime", "dev", "tools"}
    assert all(groups[g] for g in groups)
    names = set().union(*groups.values())
    assert all(n == G.normalise(n) and "[" not in n for n in names)
    assert "fastapi" in groups["runtime"]  # declared as fastapi[standard]


@pytest.mark.parametrize(
    "requirement",
    [
        "foo",
        "foo>=1",
        "foo >= 1.0, != 1.5",
        "foo (>=1.0,<2)",
        "foo[a,b]~=1.4.2",
        "foo==1.*",
        "foo===1.0",
        "foo; sys_platform == 'win32'",
        "foo[a] >=1 ; extra == 'x'",
    ],
)
def test_requirements_as_pep_508_writes_them(requirement):
    doc = f'[project]\nname = "x"\ndependencies = [{json.dumps(requirement)}]\n'
    assert G.direct_groups(doc) == {"runtime": {"foo"}}


@pytest.mark.parametrize(
    "requirement",
    ["foo @ https://example.org/foo.whl", "foo@git+https://x/y", "", "-r x", "foo bar"],
)
def test_requirement_that_is_not_a_name_with_limits_raises(requirement):
    with pytest.raises(G.InputError, match="not a package name with version limits"):
        G.direct_groups(f'[project]\nname = "x"\ndependencies = [{json.dumps(requirement)}]\n')


@pytest.mark.parametrize("key", ["dependencies", "optional-dependencies"])
def test_dynamic_dependencies_raise(key):
    with pytest.raises(G.InputError, match=f"{key} must be listed here"):
        G.direct_groups(f'[project]\nname = "x"\ndynamic = ["version", "{key}"]\n')


def test_other_dynamic_fields_are_fine():
    assert G.direct_groups('[project]\nname = "x"\ndynamic = ["version"]\n') == {}


def test_pyproject_without_project_table_raises():
    with pytest.raises(G.InputError, match=r"no \[project\] table"):
        G.direct_groups('[tool.poetry.dependencies]\nfoo = "1"\n')


def test_pyproject_without_a_project_name_raises():
    # pip-compile then asks the build backend for the dependencies.
    with pytest.raises(G.InputError, match="name"):
        G.direct_groups('[project]\ndependencies = ["a"]\n')


@pytest.mark.parametrize(
    "table",
    [
        "[tool.pip-tools]\nstrip-extras = true\n",
        "[tool.pip-tools]\n",
        "[tool.pip-tools.compile]\nall-build-deps = true\n",
        'tool."pip-tools".pre = true\n',
        "tool = 1\n",
    ],
)
def test_pip_tools_settings_raise(table):
    project = '[project]\nname = "x"\n'
    text = project + table if table.startswith("[") else table + project
    with pytest.raises(G.InputError, match="tool"):
        G.direct_groups(text)


def test_settings_of_other_tools_are_fine():
    text = '[project]\nname = "x"\n[tool.setuptools]\npackages = ["x"]\n'
    assert G.direct_groups(text) == {}


def test_an_extra_cannot_take_the_name_of_the_runtime_group():
    text = '[project]\nname = "x"\ndependencies = ["a"]\n[project.optional-dependencies]\nruntime = ["b"]\n'
    with pytest.raises(G.InputError, match="an extra cannot be named"):
        G.direct_groups(text)


def test_direct_groups_strips_extras_and_specifiers():
    text = '[project]\nname = "x"\ndependencies = ["Foo_Bar[x,y]>=1.0; python_version>\'3\'"]\n'
    assert G.direct_groups(text) == {"runtime": {"foo-bar"}}


def test_new_direct_moving_group():
    base = {"runtime": {"fastapi"}, "dev": {"httpx", "pytest"}}
    head = {"runtime": {"fastapi", "httpx"}, "dev": {"pytest"}}
    assert G.new_direct(base, head) == [("httpx", "runtime")]


def test_new_direct_new_group_and_none():
    assert G.new_direct({"runtime": {"a"}}, {"runtime": {"a"}}) == []
    assert G.new_direct({}, {"tools": {"b", "a"}}) == [("a", "tools"), ("b", "tools")]


def entry(**over):
    e = {
        "name": "Foo",
        "manifest": "runtime",
        "field": "dependencies",
        "status": "assessed",
        "assessed": {"version": "1.2.3"},
        "outcome": "keep",
        "licence": "MIT",
        "repository": "o/foo",
        "criteria": {
            n: {"holds": True, "why": LONG}
            for n in ("maintained", "maintainers", "licence", "releasePolicy", "footprint", "needed")
        },
    }
    e.update(over)
    return e


def reg(*entries, **extra):
    return json.dumps({"dependencies": list(entries), **extra})


def test_register_valid():
    r = G.parse_register(reg(entry()))
    assert len(r.dependencies) == 1
    assert r.cooldown_overrides == []


def test_register_not_json():
    with pytest.raises(G.InputError, match="not valid JSON"):
        G.parse_register("{")


def test_register_dependencies_must_be_list():
    with pytest.raises(G.InputError, match="dependencies"):
        G.parse_register("{}")


def test_register_duplicate_name_group():
    with pytest.raises(G.InputError, match="duplicate entry"):
        G.parse_register(reg(entry(), entry(name="foo")))


def test_register_same_name_other_group_ok():
    G.parse_register(reg(entry(), entry(manifest="dev")))


def test_register_replace_needs_follow_up():
    with pytest.raises(G.InputError, match='"Foo".*followUp'):
        G.parse_register(reg(entry(outcome="replace")))
    G.parse_register(reg(entry(outcome="replace", followUp=7)))


def test_register_missing_criterion():
    e = entry()
    del e["criteria"]["needed"]
    with pytest.raises(G.InputError, match="criteria.needed.holds"):
        G.parse_register(reg(e))


def test_register_null_repository_needs_reason():
    with pytest.raises(G.InputError, match="repositoryWhy"):
        G.parse_register(reg(entry(repository=None)))
    with pytest.raises(G.InputError, match="repositoryWhy"):
        G.parse_register(reg(entry(repository=None, repositoryWhy="too short")))
    G.parse_register(reg(entry(repository=None, repositoryWhy=LONG)))


def test_register_repository_shape():
    with pytest.raises(G.InputError, match="repository"):
        G.parse_register(reg(entry(repository="not a repo")))


def test_register_licence_must_be_text():
    with pytest.raises(G.InputError, match="licence"):
        G.parse_register(reg(entry(licence=3)))


def test_register_override_entry():
    e = {
        "name": "foo",
        "manifest": "dev",
        "field": "x",
        "status": "override",
        "override": {"reason": "urgent", "issue": 4},
    }
    G.parse_register(reg(e))
    e["override"]["issue"] = "4"
    with pytest.raises(G.InputError, match="override.issue"):
        G.parse_register(reg(e))


def test_register_cooldown_overrides():
    good = {"package": "a", "version": "1", "reason": "r", "issue": 3}
    assert G.parse_register(reg(cooldownOverrides=[good])).cooldown_overrides == [good]
    with pytest.raises(G.InputError, match="cooldownOverrides #1"):
        G.parse_register(reg(cooldownOverrides=[{"package": "a"}]))


def test_register_source_overrides():
    good = {"package": "a", "version": "1", "reason": "r", "issue": 3}
    assert G.parse_register(reg(sourceOverrides=[good])).source_overrides == [good]
    assert G.parse_register(reg()).source_overrides == []
    for bad in ({**good, "issue": "3"}, {**good, "reason": ""}, {"package": "a"}, 1):
        with pytest.raises(G.InputError, match="sourceOverrides #1"):
            G.parse_register(reg(sourceOverrides=[bad]))
    with pytest.raises(G.InputError, match='"sourceOverrides" must be a list'):
        G.parse_register(reg(sourceOverrides={}))


def test_policy_valid():
    p = G.parse_policy('{"minReleaseAgeDays": 14, "allowLicenses": ["MIT"]}')
    assert (p.min_release_age_days, p.allow_licenses) == (14, ["MIT"])


@pytest.mark.parametrize(
    "text",
    ['{"allowLicenses": ["MIT"]}', '{"minReleaseAgeDays": "14", "allowLicenses": []}', '{"minReleaseAgeDays": 14}', "["],
)
def test_policy_invalid(text):
    with pytest.raises(G.InputError):
        G.parse_policy(text)


def test_real_policy_file():
    p = G.parse_policy((REPO / "serve_api" / "lockfile-review.json").read_text(encoding="utf-8"))
    assert p.min_release_age_days == 14
    assert "MIT" in p.allow_licenses
