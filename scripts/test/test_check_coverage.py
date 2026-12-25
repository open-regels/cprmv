"""Tests for scripts/check-coverage.py, on small coverage.py JSON reports."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "check-coverage.py"
spec = importlib.util.spec_from_file_location("check_coverage", SCRIPT)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def report(**files):
    """A coverage.py JSON report: file name (with / for __) -> percent_covered."""
    return {"files": {name.replace("__", "/") + ".py": {"summary": {"percent_covered": p}}
                      for name, p in files.items()}}


def test_every_file_at_the_floor_passes():
    assert C.check(report(src__serve=90.0, methods__eli=100.0), {}) == []


def test_a_file_below_the_floor_and_not_listed_fails():
    assert C.check(report(methods__dso=72.48), {}) == ["methods/dso.py: 72.4% is below 90%"]


def test_a_listed_file_may_not_fall_below_its_ratchet():
    assert C.check(report(src__serve=51.0), {"src/serve.py": 58.3}) == [
        "src/serve.py: 51.0% is below its ratchet 58.3%"]


def test_a_listed_file_at_its_ratchet_or_above_passes():
    assert C.check(report(src__serve=58.36), {"src/serve.py": 58.3}) == []
    assert C.check(report(src__serve=70.0), {"src/serve.py": 58.3}) == []


def test_a_listed_file_that_reaches_the_floor_must_leave_the_ratchet():
    assert C.check(report(src__serve=91.2), {"src/serve.py": 58.3}) == [
        "src/serve.py: 91.2% reaches 90%; remove it from the ratchet"]


def test_a_listed_file_that_is_no_longer_measured_must_leave_the_ratchet():
    assert C.check(report(), {"methods/gone.py": 10.0}) == [
        "methods/gone.py: listed in the ratchet but not measured"]


@pytest.mark.parametrize("percent, shown", [(89.99, "89.9"), (58.36, "58.3"), (14.0, "14.0")])
def test_percentages_are_rounded_down_to_one_decimal(percent, shown):
    assert C.check(report(methods__x=percent), {}) == [f"methods/x.py: {shown}% is below 90%"]


def test_the_cli_fails_with_the_messages(tmp_path, capsys):
    (tmp_path / "coverage.json").write_text(json.dumps(report(methods__dso=20.0)))
    (tmp_path / "ratchet.json").write_text("{}")
    assert C.main([str(tmp_path / "coverage.json"), str(tmp_path / "ratchet.json")]) == 1
    assert "methods/dso.py: 20.0% is below 90%" in capsys.readouterr().err


def test_the_cli_passes_quietly_enough(tmp_path, capsys):
    (tmp_path / "coverage.json").write_text(json.dumps(report(methods__dso=95.0)))
    (tmp_path / "ratchet.json").write_text("{}")
    assert C.main([str(tmp_path / "coverage.json"), str(tmp_path / "ratchet.json")]) == 0
    assert "90%" in capsys.readouterr().out


def test_the_cli_needs_two_arguments(capsys):
    assert C.main([]) == 2
