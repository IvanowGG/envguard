import pytest

from envguard.checker import check
from envguard.dotenv import parse
from envguard.schema import SchemaError, parse_schema
from envguard.validators import validate


@pytest.mark.parametrize(
    ("value", "opts", "fragment"),
    [
        ("a,b,c", {}, None),
        ("", {}, None),
        ("1, 2, 3", {"item_type": "int", "max": 5}, None),
        ("1,9", {"item_type": "int", "max": 5}, "item 2 ('9'): must be <= 5"),
        ("info;debug", {"item_type": "enum", "choices": ["info", "debug"], "separator": ";"}, None),
        ("a,,b", {}, "empty item"),
        ("a", {"min_items": 2}, "at least 2 item(s)"),
        ("a,b,c", {"max_items": 2}, "at most 2 item(s)"),
        ("https://a.io,ftp://b", {"item_type": "url", "schemes": ["https"]}, "item 2"),
    ],
)
def test_list_validator(value, opts, fragment):
    reason = validate("list", value, opts)
    if fragment is None:
        assert reason is None
    else:
        assert reason is not None
        assert fragment in reason


def test_list_schema_and_check():
    schema = parse_schema(
        '[vars.ALLOWED_HOSTS]\ntype = "list"\nitem_type = "str"\nmin_items = 1\n'
        '[vars.WORKER_PORTS]\ntype = "list"\nitem_type = "port"\nrequired = false\n'
    )
    assert check(parse("ALLOWED_HOSTS=a.com,b.com\nWORKER_PORTS=8001,8002\n"), schema).ok()
    report = check(parse("ALLOWED_HOSTS=a.com\nWORKER_PORTS=8001,99999\n"), schema)
    assert [i.key for i in report.errors] == ["WORKER_PORTS"]


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ('[vars.A]\ntype = "list"\nitem_type = "list"\n', "invalid item_type"),
        ('[vars.A]\ntype = "list"\nitem_type = "enum"\n', "non-empty 'choices'"),
        ('[vars.A]\ntype = "list"\nseparator = 1\n', "separator must be a string"),
        ('[vars.A]\nrequired_if = "x"\n', "required_if"),
    ],
)
def test_schema_errors_for_new_options(text, fragment):
    with pytest.raises(SchemaError, match=fragment):
        parse_schema(text)


SCHEMA = parse_schema(
    """
[vars.APP_ENV]
type = "enum"
choices = ["development", "production"]

[vars.TLS]
type = "bool"
required = false

[vars.SENTRY_DSN]
type = "url"
required = false
required_if = { APP_ENV = "production" }

[vars.TLS_CERT]
required = false
required_if = { TLS = true }
"""
)


def test_required_if_triggers_only_when_condition_matches():
    assert check(parse("APP_ENV=development\n"), SCHEMA).ok()

    report = check(parse("APP_ENV=production\n"), SCHEMA)
    assert [(i.code, i.key) for i in report.errors] == [("missing", "SENTRY_DSN")]
    assert "because APP_ENV=production" in report.errors[0].message

    # Booleans compare by meaning: "yes" satisfies TLS = true.
    report = check(parse("APP_ENV=development\nTLS=yes\nTLS_CERT=\n"), SCHEMA)
    assert [(i.code, i.key) for i in report.errors] == [("empty", "TLS_CERT")]
    assert "because TLS=true" in report.errors[0].message

    assert check(parse("APP_ENV=development\nTLS=off\n"), SCHEMA).ok()


def test_example_documents_list_and_required_if():
    from envguard.example import render_example

    schema = parse_schema(
        '[vars.HOSTS]\ntype = "list"\nitem_type = "url"\nseparator = ";"\n'
        '[vars.DSN]\nrequired = false\nrequired_if = { APP_ENV = "production" }\n'
    )
    text = render_example(schema)
    assert "# (list of url separated by ';', required)" in text
    assert "# (str, required if APP_ENV=production)" in text


def test_interpolation_from_file_and_environment():
    text = (
        "HOST=db.local\n"
        "PORT=5432\n"
        'URL="postgres://${HOST}:${PORT}/app"\n'
        "HOME_DIR=${USER_HOME}/data\n"
        "LEVEL=${LOG_LEVEL:-info}\n"
        "LITERAL='${HOST}'\n"
        'ESCAPED="cost: \\$${PORT}"\n'
        "MISSING=${NOPE}x\n"
    )
    env = parse(text, environ={"USER_HOME": "/home/me"})
    values = env.as_dict()
    assert values["URL"] == "postgres://db.local:5432/app"
    assert values["HOME_DIR"] == "/home/me/data"
    assert values["LEVEL"] == "info"
    assert values["LITERAL"] == "${HOST}"
    assert values["ESCAPED"] == "cost: $5432"
    assert values["MISSING"] == "x"
    assert env.unresolved == {"MISSING": ["NOPE"]}


def test_interpolation_can_be_disabled():
    env = parse("A=1\nB=${A}\n", interpolate=False)
    assert env.as_dict()["B"] == "${A}"


def test_undefined_reference_is_a_warning():
    schema = parse_schema('[vars.URL]\ntype = "str"\n')
    report = check(parse("URL=http://${UNSET_HOST_XYZ}/\n", environ={}), schema)
    assert report.ok()
    assert [(i.code, i.key, i.line) for i in report.warnings] == [("undefined-ref", "URL", 1)]
    assert "${UNSET_HOST_XYZ}" in report.warnings[0].message
