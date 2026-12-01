"""Loading and validating ``env.schema.toml`` files.

Example schema::

    [settings]
    allow_extra = false        # unknown keys in .env are errors (default: warning)

    [vars.DATABASE_URL]
    type = "url"
    schemes = ["postgres", "postgresql"]
    description = "Primary database"

    [vars.PORT]
    type = "port"
    required = false
    default = 8000

    [vars.LOG_LEVEL]
    type = "enum"
    choices = ["debug", "info", "warning", "error"]
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from envguard.validators import SCALAR_TYPES, TYPE_NAMES

_COMMON_KEYS = {
    "type",
    "required",
    "required_if",
    "default",
    "description",
    "secret",
    "min_length",
    "max_length",
}
_TYPE_KEYS: dict[str, set[str]] = {
    "str": set(),
    "int": {"min", "max"},
    "float": {"min", "max"},
    "bool": set(),
    "url": {"schemes"},
    "email": set(),
    "enum": {"choices", "case_sensitive"},
    "regex": {"pattern"},
    "port": set(),
}
# A list accepts its own options plus any option of its item type.
_TYPE_KEYS["list"] = {"separator", "item_type", "min_items", "max_items"} | set().union(
    *_TYPE_KEYS.values()
)


class SchemaError(ValueError):
    """Raised when a schema file is malformed."""


@dataclass(frozen=True, slots=True)
class VarSpec:
    """The rules for one environment variable."""

    name: str
    type: str = "str"
    required: bool = True
    default: Any = None
    description: str = ""
    secret: bool = False
    options: dict[str, Any] = field(default_factory=dict)
    required_if: dict[str, str] = field(default_factory=dict)
    """Variable becomes required when every listed variable has the given value."""


@dataclass(slots=True)
class Schema:
    """A full schema: variable specs plus global settings."""

    vars: dict[str, VarSpec]
    allow_extra: bool = True
    path: str | None = None

    def __contains__(self, name: str) -> bool:
        return name in self.vars


def _spec_from_table(name: str, table: dict[str, Any]) -> VarSpec:
    if not isinstance(table, dict):
        raise SchemaError(f"vars.{name}: expected a table, got {type(table).__name__}")

    type_name = table.get("type", "str")
    if type_name not in TYPE_NAMES:
        raise SchemaError(
            f"vars.{name}: unknown type {type_name!r} (expected one of {', '.join(TYPE_NAMES)})"
        )

    allowed = _COMMON_KEYS | _TYPE_KEYS[type_name]
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise SchemaError(f"vars.{name}: unknown option(s) for type {type_name!r}: {unknown}")

    item_type = table.get("item_type", "str") if type_name == "list" else type_name
    if type_name == "list" and item_type not in SCALAR_TYPES:
        raise SchemaError(
            f"vars.{name}: invalid item_type {item_type!r} "
            f"(expected one of {', '.join(SCALAR_TYPES)})"
        )
    if type_name == "list" and not isinstance(table.get("separator", ","), str):
        raise SchemaError(f"vars.{name}: separator must be a string")

    if item_type == "enum":
        choices = table.get("choices")
        if not isinstance(choices, list) or not choices:
            raise SchemaError(f"vars.{name}: enum needs a non-empty 'choices' list")
    if item_type == "regex":
        pattern = table.get("pattern")
        if not isinstance(pattern, str):
            raise SchemaError(f"vars.{name}: regex needs a 'pattern' string")
        try:
            re.compile(pattern)
        except re.error as exc:
            raise SchemaError(f"vars.{name}: invalid regex {pattern!r}: {exc}") from exc

    required_if = table.get("required_if", {})
    if not isinstance(required_if, dict) or not all(
        isinstance(v, str | bool | int) for v in required_if.values()
    ):
        raise SchemaError(
            f'vars.{name}.required_if: expected a table like {{ APP_ENV = "production" }}'
        )

    for key in ("required", "secret", "case_sensitive"):
        if key in table and not isinstance(table[key], bool):
            raise SchemaError(f"vars.{name}.{key}: expected true or false")

    options = {k: v for k, v in table.items() if k not in _COMMON_KEYS}
    for key in ("min_length", "max_length"):
        if key in table:
            options[key] = table[key]

    has_default = "default" in table
    return VarSpec(
        name=name,
        type=type_name,
        # A variable with a default is optional unless explicitly marked required.
        required=table.get("required", not has_default),
        default=table.get("default"),
        description=str(table.get("description", "")),
        secret=table.get("secret", False),
        required_if={k: _as_env_string(v) for k, v in required_if.items()},
        options=options,
    )


def _as_env_string(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def parse_schema(text: str, path: str | None = None) -> Schema:
    """Parse schema TOML text."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise SchemaError(f"{path or 'schema'}: invalid TOML: {exc}") from exc

    unknown_top = sorted(set(data) - {"vars", "settings"})
    if unknown_top:
        raise SchemaError(f"unknown top-level table(s): {unknown_top}")

    settings = data.get("settings", {})
    allow_extra = settings.get("allow_extra", True)
    if not isinstance(allow_extra, bool):
        raise SchemaError("settings.allow_extra: expected true or false")

    raw_vars = data.get("vars", {})
    specs = {name: _spec_from_table(name, table) for name, table in raw_vars.items()}
    return Schema(vars=specs, allow_extra=allow_extra, path=path)


def load_schema(path: str | Path) -> Schema:
    """Read and parse a schema file from disk."""
    p = Path(path)
    return parse_schema(p.read_text(encoding="utf-8"), str(p))
