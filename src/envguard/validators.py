"""Type validators for environment variable values.

Each validator receives the raw string value plus the variable's spec options
and returns ``None`` when the value is valid, or a human-readable reason when not.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urlparse

Validator = Callable[[str, Mapping[str, Any]], str | None]

TRUE_VALUES = frozenset({"true", "1", "yes", "on"})
FALSE_VALUES = frozenset({"false", "0", "no", "off"})

_INT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
# Pragmatic email check: one @, no spaces, a dot in the domain, sane label characters.
_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")


def _check_length(value: str, opts: Mapping[str, Any]) -> str | None:
    min_len = opts.get("min_length")
    max_len = opts.get("max_length")
    if min_len is not None and len(value) < min_len:
        return f"must be at least {min_len} characters (got {len(value)})"
    if max_len is not None and len(value) > max_len:
        return f"must be at most {max_len} characters (got {len(value)})"
    return None


def _check_range(number: float, opts: Mapping[str, Any]) -> str | None:
    lo = opts.get("min")
    hi = opts.get("max")
    if lo is not None and number < lo:
        return f"must be >= {lo}"
    if hi is not None and number > hi:
        return f"must be <= {hi}"
    return None


def validate_str(value: str, opts: Mapping[str, Any]) -> str | None:
    return _check_length(value, opts)


def validate_int(value: str, opts: Mapping[str, Any]) -> str | None:
    if not _INT_RE.match(value.strip()):
        return f"expected an integer, got {value!r}"
    return _check_range(int(value), opts)


def validate_float(value: str, opts: Mapping[str, Any]) -> str | None:
    if not _FLOAT_RE.match(value.strip()):
        return f"expected a number, got {value!r}"
    return _check_range(float(value), opts)


def validate_bool(value: str, opts: Mapping[str, Any]) -> str | None:
    if value.strip().lower() in TRUE_VALUES | FALSE_VALUES:
        return None
    return f"expected a boolean (true/false/1/0/yes/no/on/off), got {value!r}"


def validate_port(value: str, opts: Mapping[str, Any]) -> str | None:
    if not _INT_RE.match(value.strip()):
        return f"expected a port number, got {value!r}"
    port = int(value)
    if not 1 <= port <= 65535:
        return f"port must be between 1 and 65535, got {port}"
    return None


def validate_url(value: str, opts: Mapping[str, Any]) -> str | None:
    parsed = urlparse(value.strip())
    if not parsed.scheme:
        return f"expected a URL with a scheme, got {value!r}"
    if parsed.scheme in {"http", "https"} and not parsed.netloc:
        return f"expected a URL with a host, got {value!r}"
    if not (parsed.netloc or parsed.path):
        return f"expected a URL with a host or path, got {value!r}"
    schemes = opts.get("schemes")
    if schemes and parsed.scheme.lower() not in {s.lower() for s in schemes}:
        allowed = ", ".join(schemes)
        return f"URL scheme must be one of [{allowed}], got {parsed.scheme!r}"
    return None


def validate_email(value: str, opts: Mapping[str, Any]) -> str | None:
    if _EMAIL_RE.match(value.strip()):
        return None
    return f"expected an email address, got {value!r}"


def validate_enum(value: str, opts: Mapping[str, Any]) -> str | None:
    choices = [str(c) for c in opts.get("choices", [])]
    if opts.get("case_sensitive", True):
        ok = value in choices
    else:
        ok = value.lower() in {c.lower() for c in choices}
    if ok:
        return None
    return f"must be one of [{', '.join(choices)}], got {value!r}"


def validate_regex(value: str, opts: Mapping[str, Any]) -> str | None:
    pattern = opts["pattern"]
    if re.fullmatch(pattern, value):
        return None
    return f"does not match pattern {pattern!r}"


VALIDATORS: dict[str, Validator] = {
    "str": validate_str,
    "int": validate_int,
    "float": validate_float,
    "bool": validate_bool,
    "url": validate_url,
    "email": validate_email,
    "enum": validate_enum,
    "regex": validate_regex,
    "port": validate_port,
}

TYPE_NAMES = tuple(VALIDATORS)


def validate(type_name: str, value: str, opts: Mapping[str, Any]) -> str | None:
    """Validate ``value`` as ``type_name``; length limits apply to every type."""
    reason = VALIDATORS[type_name](value, opts)
    if reason is None and type_name != "str":
        reason = _check_length(value, opts)
    return reason
