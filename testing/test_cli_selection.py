import pytest
from click.testing import CliRunner
import pylon_analyzer.cli as cli
from pylon_analyzer.rules.registry import ALL_RULES, RULES_BY_ID


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "sample.py"
    path.write_text("import os\ntry:\n    pass\nexcept:\n    pass\n")
    return path


def test_select_one_rule(source):
    result = CliRunner().invoke(cli.check, [str(source), "--rule", "bare-except"])
    assert result.exit_code == 1, result.output
    assert "[bare-except]" in result.output
    assert "[unused-import]" not in result.output


@pytest.mark.parametrize("options", [
    ["--rule", "bare-except", "--rule", "unused-import"],
    ["--rule", " bare-except, unused-import "],
])
def test_select_multiple_rules(source, options):
    result = CliRunner().invoke(cli.check, [str(source), *options])
    assert result.exit_code == 1
    assert "[bare-except]" in result.output
    assert "[unused-import]" in result.output


def test_duplicate_rule_is_run_once(source):
    result = CliRunner().invoke(cli.check, [str(source), "--rule", "bare-except,bare-except"])
    assert result.output.count("[bare-except]") == 1


@pytest.mark.parametrize("rule_id", ["unknown", "", "bare-except,"])
def test_invalid_rule_fails_before_scanning_or_provider(source, monkeypatch, rule_id):
    def unexpected(*args):
        pytest.fail("invalid selection must fail before scanning or provider initialization")
    monkeypatch.setattr(cli, "find_python_files", unexpected)
    monkeypatch.setattr(cli, "get_provider", unexpected)
    result = CliRunner().invoke(cli.check, [str(source), "--rule", rule_id, "--explain"])
    assert result.exit_code == 2
    assert "Available rules:" in result.output
    for available in RULES_BY_ID:
        assert available in result.output


def test_omitted_selection_runs_all_rules(source):
    result = CliRunner().invoke(cli.check, [str(source)])
    assert "[bare-except]" in result.output
    assert "[unused-import]" in result.output


def test_registry_covers_all_rules():
    assert list(RULES_BY_ID.values()) == ALL_RULES
