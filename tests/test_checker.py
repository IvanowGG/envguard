from envguard.checker import Level, check, scan
from envguard.dotenv import parse
from envguard.schema import parse_schema

SCHEMA = parse_schema(
    """
[vars.DATABASE_URL]
type = "url"
description = "Primary DB"

[vars.PORT]
type = "port"
default = 8000

[vars.LOG_LEVEL]
type = "enum"
choices = ["debug", "info"]

[vars.API_KEY]
secret = true
min_length = 10
"""
)


def codes(report):
    return sorted((i.code, i.key) for i in report.issues)


def test_valid_env_passes():
    env = parse("DATABASE_URL=https://db.local\nLOG_LEVEL=info\nAPI_KEY=0123456789\n")
    report = check(env, SCHEMA)
    assert report.ok()
    assert report.issues == []
    assert report.checked == 3


def test_missing_required_and_optional_default():
    report = check(parse("LOG_LEVEL=info\n"), SCHEMA)
    assert codes(report) == [("missing", "API_KEY"), ("missing", "DATABASE_URL")]
    missing_db = next(i for i in report.issues if i.key == "DATABASE_URL")
    assert "Primary DB" in missing_db.message
    assert not report.ok()


def test_invalid_values_have_line_numbers():
    env = parse("DATABASE_URL=nope\nPORT=99999\nLOG_LEVEL=trace\nAPI_KEY=0123456789\n")
    report = check(env, SCHEMA)
    assert codes(report) == [
        ("invalid", "DATABASE_URL"),
        ("invalid", "LOG_LEVEL"),
        ("invalid", "PORT"),
    ]
    assert [i.line for i in report.issues] == [1, 2, 3]


def test_empty_required_value_is_error():
    env = parse("DATABASE_URL=\nLOG_LEVEL=info\nAPI_KEY=0123456789\n")
    assert codes(check(env, SCHEMA)) == [("empty", "DATABASE_URL")]


def test_secret_values_are_masked_in_messages():
    env = parse("DATABASE_URL=https://x\nLOG_LEVEL=info\nAPI_KEY=short\n")
    issue = check(env, SCHEMA).issues[0]
    assert issue.key == "API_KEY"
    assert "short" not in issue.message


def test_unknown_keys_warn_or_error():
    env = parse("DATABASE_URL=https://x\nLOG_LEVEL=info\nAPI_KEY=0123456789\nEXTRA=1\n")
    report = check(env, SCHEMA)
    assert [(i.code, i.level) for i in report.issues] == [("unknown", Level.WARNING)]
    assert report.ok()
    assert not report.ok(strict=True)

    strict_schema = parse_schema('[settings]\nallow_extra = false\n[vars.A]\ntype="int"\n')
    report = check(parse("A=1\nB=2\n"), strict_schema)
    assert [(i.code, i.level) for i in report.issues] == [("unknown", Level.ERROR)]


def test_duplicates_warn():
    env = parse("DATABASE_URL=https://x\nLOG_LEVEL=info\nLOG_LEVEL=debug\nAPI_KEY=0123456789\n")
    report = check(env, SCHEMA)
    assert codes(report) == [("duplicate", "LOG_LEVEL")]


def test_secret_scan_respects_schema_secret_flag():
    env = parse("API_KEY=q8Zr4Lk2Vx9Pm3Ty7Wn1Bc6\nOTHER=q8Zr4Lk2Vx9Pm3Ty7Wn1Bc6\n")
    issues = scan(env, SCHEMA)
    assert [i.key for i in issues] == ["OTHER"]
    assert [i.key for i in scan(env)] == ["API_KEY", "OTHER"]


def test_scan_can_be_disabled():
    env = parse(
        "DATABASE_URL=https://x\nLOG_LEVEL=info\nAPI_KEY=0123456789\n"
        "STRAY=q8Zr4Lk2Vx9Pm3Ty7Wn1Bc6\n"
    )
    assert "secret" in [i.code for i in check(env, SCHEMA).issues]
    assert "secret" not in [i.code for i in check(env, SCHEMA, scan_secrets=False).issues]


def test_report_to_dict():
    data = check(parse("LOG_LEVEL=info\n"), SCHEMA).to_dict()
    assert data["ok"] is False
    assert data["errors"] == 2
    assert data["issues"][0]["level"] == "error"
