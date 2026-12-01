import tomllib

import pytest

from envguard.checker import check
from envguard.diff import diff
from envguard.dotenv import parse
from envguard.infer import generate_schema, infer_type
from envguard.schema import parse_schema


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("DEBUG", "true", "bool"),
        ("FLAG", "Off", "bool"),
        ("WORKERS", "4", "int"),
        ("PORT", "8080", "port"),
        ("DB_PORT", "99999", "int"),
        ("RATIO", "0.75", "float"),
        ("URL", "https://example.com", "url"),
        ("ADMIN", "ops@example.com", "email"),
        ("NAME", "my app", "str"),
        ("EMPTY", "", "str"),
    ],
)
def test_infer_type(key, value, expected):
    assert infer_type(key, value) == expected


ENV = """\
APP_NAME="demo app"
PORT=8080
DEBUG=false
DATABASE_URL=postgres://db:5432/app
API_TOKEN=abc123def456
"""


def test_generated_schema_is_valid_and_matches_source():
    env = parse(ENV, path=".env")
    text = generate_schema(env)
    data = tomllib.loads(text)
    assert data["vars"]["PORT"] == {"type": "port"}
    assert data["vars"]["DATABASE_URL"] == {"type": "url", "schemes": ["postgres"]}
    assert data["vars"]["API_TOKEN"]["secret"] is True

    schema = parse_schema(text)
    assert check(env, schema, scan_secrets=False).ok(strict=True)


def test_generated_defaults_skip_secrets():
    data = tomllib.loads(generate_schema(parse(ENV), with_defaults=True))
    assert data["vars"]["PORT"]["default"] == 8080
    assert data["vars"]["DEBUG"]["default"] is False
    assert data["vars"]["APP_NAME"]["default"] == "demo app"
    assert "default" not in data["vars"]["API_TOKEN"]


def test_diff_reports_missing_extra_changed():
    left = parse("A=1\nB=2\nLOCAL_ONLY=x\n", path=".env")
    right = parse("A=1\nB=3\nNEW_KEY=\n", path=".env.example")
    result = diff(left, right)
    assert result.missing == ["NEW_KEY"]
    assert result.extra == ["LOCAL_ONLY"]
    assert result.changed == ["B"]
    assert result.common == 2
    assert not result.in_sync
    assert result.to_dict()["right"] == ".env.example"


def test_diff_in_sync():
    assert diff(parse("A=1\n"), parse("A=2\n")).in_sync
