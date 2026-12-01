"""Keep the README honest: its configuration example must be a valid schema."""

import re
from pathlib import Path

from envguard.schema import parse_schema

README = Path(__file__).resolve().parent.parent / "README.md"


def test_readme_schema_example_is_valid():
    text = README.read_text(encoding="utf-8")
    block = re.search(r"```toml\n(.*?)```", text, re.S)
    assert block, "README should contain a TOML schema example"
    schema = parse_schema(block.group(1))
    assert schema.allow_extra is False
    assert schema.vars["LOG_LEVEL"].options["case_sensitive"] is False
