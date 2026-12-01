import json

from typer.testing import CliRunner

from envguard.checker import check
from envguard.cli import app
from envguard.dotenv import parse
from envguard.sarif import to_sarif
from envguard.schema import parse_schema

SCHEMA = parse_schema('[vars.PORT]\ntype = "port"\n[vars.NAME]\ntype = "str"\n')


def test_sarif_structure():
    report = check(parse("PORT=99999\nEXTRA=1\n", path="config/.env"), SCHEMA)
    log = to_sarif([report])
    assert log["version"] == "2.1.0"
    run = log["runs"][0]
    assert run["tool"]["driver"]["name"] == "envguard"
    rule_ids = [r["id"] for r in run["tool"]["driver"]["rules"]]
    assert rule_ids == ["invalid", "missing", "unknown"]

    results = {r["ruleId"]: r for r in run["results"]}
    invalid = results["invalid"]
    assert invalid["level"] == "error"
    assert invalid["message"]["text"].startswith("PORT: ")
    loc = invalid["locations"][0]["physicalLocation"]
    assert loc["artifactLocation"]["uri"] == "config/.env"
    assert loc["region"]["startLine"] == 1
    assert results["unknown"]["level"] == "warning"
    assert results["missing"]["locations"][0]["physicalLocation"]["region"]["startLine"] == 1
    for r in run["results"]:
        assert rule_ids[r["ruleIndex"]] == r["ruleId"]


def test_cli_writes_sarif(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "env.schema.toml").write_text('[vars.PORT]\ntype = "port"\n', "utf-8")
    (tmp_path / ".env").write_text("PORT=abc\n", "utf-8")
    result = CliRunner().invoke(app, ["check", "--sarif", "out.sarif"])
    assert result.exit_code == 1
    log = json.loads((tmp_path / "out.sarif").read_text("utf-8"))
    assert [r["ruleId"] for r in log["runs"][0]["results"]] == ["invalid"]
