import json
from click.testing import CliRunner
import pylon_analyzer.cli as cli
from pylon_analyzer.rules.base import Finding


def test_json_reports_real_findings(tmp_path):
    path = tmp_path / "sample.py"
    path.write_text("try:\n    pass\nexcept:\n    pass\n")
    result = CliRunner().invoke(cli.check, [str(path), "--format", "json"])
    assert result.exit_code == 1, result.output
    data = json.loads(result.stdout)
    assert data["files_scanned"] == 1
    finding = next(f for f in data["findings"] if f["rule_id"] == "bare-except")
    assert finding["file"] == str(path)
    assert finding["line"] == 3
    assert finding["message"]
    assert len(finding["id"]) == 8


def test_json_empty_directory_is_parseable(tmp_path):
    result = CliRunner().invoke(cli.check, [str(tmp_path), "--format", "json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"files_scanned": 0, "findings": []}


def test_json_clean_file_is_parseable(tmp_path):
    path = tmp_path / "clean.py"
    path.write_text("x = 1\n")
    result = CliRunner().invoke(cli.check, [str(path), "--format", "json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"files_scanned": 1, "findings": []}


def test_json_explanation_is_in_record(tmp_path, monkeypatch):
    path = tmp_path / "sample.py"
    path.write_text("x = 1\n")
    finding = Finding("example", "quoted \"message\"\nnext line", 1)
    monkeypatch.setattr(cli, "ALL_RULES", [lambda path: [finding]])
    monkeypatch.setattr(cli, "get_provider", lambda name: object())
    monkeypatch.setattr(cli, "explain_finding", lambda *args: "A useful explanation")
    result = CliRunner().invoke(cli.check, [str(path), "--format", "json", "--explain"])
    assert result.exit_code == 1
    record = json.loads(result.stdout)["findings"][0]
    assert record["message"] == finding.message
    assert record["explanation"] == "A useful explanation"


def test_json_missing_path_keeps_stdout_valid(tmp_path):
    result = CliRunner().invoke(cli.check, [str(tmp_path / "missing"), "--format", "json"])
    assert json.loads(result.stdout)["findings"] == []
    assert "not a valid directory" in result.stderr


def test_unknown_format_is_rejected(tmp_path):
    result = CliRunner().invoke(cli.check, [str(tmp_path), "--format", "xml"])
    assert result.exit_code == 2
