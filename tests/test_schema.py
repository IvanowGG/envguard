import pytest

from envguard.schema import SchemaError, load_schema, parse_schema

SCHEMA = """
[settings]
allow_extra = false

[vars.DATABASE_URL]
type = "url"
schemes = ["postgres"]
description = "Primary DB"

[vars.PORT]
type = "port"
default = 8000

[vars.DEBUG]
type = "bool"
required = false

[vars.API_KEY]
secret = true
min_length = 10
"""


def test_parse_full_schema():
    schema = parse_schema(SCHEMA)
    assert schema.allow_extra is False
    assert set(schema.vars) == {"DATABASE_URL", "PORT", "DEBUG", "API_KEY"}

    db = schema.vars["DATABASE_URL"]
    assert db.type == "url"
    assert db.required is True
    assert db.options == {"schemes": ["postgres"]}
    assert db.description == "Primary DB"

    port = schema.vars["PORT"]
    assert port.required is False
    assert port.default == 8000

    key = schema.vars["API_KEY"]
    assert key.type == "str"
    assert key.secret is True
    assert key.options == {"min_length": 10}
    assert "API_KEY" in schema


def test_defaults_when_settings_missing():
    schema = parse_schema('[vars.A]\ntype = "int"\n')
    assert schema.allow_extra is True
    assert schema.vars["A"].required is True


def test_load_from_disk(tmp_path):
    path = tmp_path / "env.schema.toml"
    path.write_text(SCHEMA, encoding="utf-8")
    assert load_schema(path).path == str(path)


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ('[vars.A]\ntype = "uuid"\n', "unknown type"),
        ('[vars.A]\ntype = "enum"\n', "non-empty 'choices'"),
        ('[vars.A]\ntype = "regex"\n', "needs a 'pattern'"),
        ('[vars.A]\ntype = "regex"\npattern = "("\n', "invalid regex"),
        ('[vars.A]\ntype = "int"\nchoices = [1]\n', "unknown option"),
        ('[vars.A]\nrequired = "yes"\n', "expected true or false"),
        ("[vars]\nA = 1\n", "expected a table"),
        ("[other]\n", "unknown top-level"),
        ("[settings]\nallow_extra = 1\n", "allow_extra"),
        ("not toml [", "invalid TOML"),
    ],
)
def test_schema_errors(text, fragment):
    with pytest.raises(SchemaError, match=fragment):
        parse_schema(text)
