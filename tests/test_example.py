from pathlib import Path

from envguard.checker import check
from envguard.dotenv import parse
from envguard.example import render_example
from envguard.schema import load_schema, parse_schema

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_render_example_documents_each_variable():
    schema = load_schema(EXAMPLES / "env.schema.toml")
    text = render_example(schema)
    assert "# Deployment environment" in text
    assert "# (enum, one of: development, staging, production, required)" in text
    assert "APP_ENV=development" in text
    assert "PORT=8000" in text
    assert "DATABASE_URL=postgres://localhost" in text
    assert "# (int, range 1..32, optional)" in text
    assert "WORKERS=1\n" in text  # placeholder respects min
    assert "SECRET_KEY=\n" in text
    assert "secret, never commit a real value" in text


def test_rendered_example_parses_back():
    schema = parse_schema(
        '[vars.GREETING]\ndefault = "hello # world"\n'
        '[vars.FLAG]\ntype = "bool"\ndefault = true\n'
        '[vars.CODE]\ntype = "regex"\npattern = "[A-Z]{3}"\nrequired = false\n'
    )
    env = parse(render_example(schema))
    assert env.as_dict() == {"GREETING": "hello # world", "FLAG": "true", "CODE": ""}
    assert check(env, schema, scan_secrets=False).ok()
