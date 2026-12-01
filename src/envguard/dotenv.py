"""A small, dependency-free parser for ``.env`` files.

Supported syntax:

* ``KEY=value`` pairs, optionally prefixed with ``export``
* blank lines and ``#`` comments (full-line and trailing, for unquoted values)
* single-quoted values (taken literally)
* double-quoted values with ``\\n``, ``\\t``, ``\\"`` and ``\\\\`` escapes, which may span lines
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "$": "$"}
_DOLLAR_MARK = "\x00"
_REF_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def _interpolate(
    value: str, known: dict[str, str], environ: Mapping[str, str], missing: list[str]
) -> str:
    """Expand ``${VAR}`` and ``${VAR:-default}`` references.

    Variables defined earlier in the file win over the process environment.
    Unresolved names without a default expand to an empty string and are
    appended to ``missing``.
    """

    def replace(match: re.Match[str]) -> str:
        name, default = match.group(1), match.group(2)
        if name in known:
            found = known[name]
        elif name in environ:
            found = environ[name]
        else:
            found = ""
        if found == "" and default is not None:
            return default
        if found == "" and name not in known and name not in environ:
            missing.append(name)
        return found

    return _REF_RE.sub(replace, value).replace(_DOLLAR_MARK, "$")


class DotenvError(ValueError):
    """Raised when a ``.env`` file cannot be parsed."""

    def __init__(self, message: str, line: int, path: str | None = None) -> None:
        self.line = line
        self.path = path
        where = f"{path}:{line}" if path else f"line {line}"
        super().__init__(f"{where}: {message}")


@dataclass(frozen=True, slots=True)
class Entry:
    """A single ``KEY=value`` assignment and where it was found."""

    key: str
    value: str
    line: int


@dataclass(slots=True)
class EnvFile:
    """The parsed contents of a ``.env`` file."""

    entries: list[Entry]
    path: str | None = None
    unresolved: dict[str, list[str]] = field(default_factory=dict)
    """Keys whose values referenced undefined ``${VAR}`` names, mapped to those names."""

    def as_dict(self) -> dict[str, str]:
        """Return the values as a dict; later duplicates win, like most loaders."""
        return {e.key: e.value for e in self.entries}

    def names(self) -> list[str]:
        """Unique keys in first-seen order."""
        seen: dict[str, None] = {}
        for e in self.entries:
            seen.setdefault(e.key, None)
        return list(seen)

    def duplicates(self) -> dict[str, list[int]]:
        """Map each key defined more than once to the lines defining it."""
        lines: dict[str, list[int]] = {}
        for e in self.entries:
            lines.setdefault(e.key, []).append(e.line)
        return {k: v for k, v in lines.items() if len(v) > 1}

    def line_of(self, key: str) -> int | None:
        for e in reversed(self.entries):
            if e.key == key:
                return e.line
        return None


def _parse_double_quoted(text: str, start: int, line: int, path: str | None) -> tuple[str, int]:
    """Parse a double-quoted string beginning after the opening quote.

    Returns the decoded value and the index just past the closing quote.
    """
    out: list[str] = []
    i = start
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            # An escaped dollar must survive interpolation, so mark it for now.
            out.append(_DOLLAR_MARK if nxt == "$" else _ESCAPES.get(nxt, "\\" + nxt))
            i += 2
            continue
        if ch == '"':
            return "".join(out), i + 1
        out.append(ch)
        i += 1
    raise DotenvError("unterminated double-quoted value", line, path)


def parse(
    text: str,
    path: str | None = None,
    *,
    interpolate: bool = True,
    environ: Mapping[str, str] | None = None,
) -> EnvFile:
    """Parse ``.env`` text into an :class:`EnvFile`.

    With ``interpolate`` (the default), ``${VAR}`` and ``${VAR:-default}`` in unquoted
    and double-quoted values are expanded from earlier keys, then from ``environ``
    (default: ``os.environ``). Single-quoted values are always literal.
    """
    entries: list[Entry] = []
    known: dict[str, str] = {}
    unresolved: dict[str, list[str]] = {}
    env = os.environ if environ is None else environ

    def add(key: str, value: str, line: int, expand: bool) -> None:
        if expand and interpolate:
            missing: list[str] = []
            value = _interpolate(value, known, env, missing)
            if missing:
                unresolved[key] = missing
        else:
            value = value.replace(_DOLLAR_MARK, "$")
        known[key] = value
        entries.append(Entry(key, value, line))

    # Normalise newlines so offsets and line numbers are consistent.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text.startswith("\ufeff"):
        text = text[1:]

    pos = 0
    line_no = 1
    length = len(text)
    while pos < length:
        end = text.find("\n", pos)
        if end == -1:
            end = length
        raw = text[pos:end]
        stripped = raw.strip()
        start_line = line_no

        if not stripped or stripped.startswith("#"):
            pos = end + 1
            line_no += 1
            continue

        if stripped.startswith("export ") or stripped.startswith("export\t"):
            stripped = stripped[len("export") :].lstrip()

        if "=" not in stripped:
            raise DotenvError(f"expected KEY=value, got {stripped!r}", start_line, path)

        key, _, rest = stripped.partition("=")
        key = key.strip()
        if not _KEY_RE.match(key):
            raise DotenvError(f"invalid key {key!r}", start_line, path)

        rest = rest.lstrip()
        if rest.startswith('"'):
            # A double-quoted value may span multiple physical lines.
            offset_in_text = pos + raw.index("=") + 1
            offset_in_text = text.index('"', offset_in_text) + 1
            value, after = _parse_double_quoted(text, offset_in_text, start_line, path)
            tail_end = text.find("\n", after)
            if tail_end == -1:
                tail_end = length
            tail = text[after:tail_end].strip()
            if tail and not tail.startswith("#"):
                raise DotenvError(f"unexpected text after quoted value: {tail!r}", start_line, path)
            line_no += text.count("\n", pos, tail_end)
            pos = tail_end + 1
            line_no += 1
            add(key, value, start_line, expand=True)
            continue

        if rest.startswith("'"):
            close = rest.find("'", 1)
            if close == -1:
                raise DotenvError("unterminated single-quoted value", start_line, path)
            value = rest[1:close]
            expand = False
            tail = rest[close + 1 :].strip()
            if tail and not tail.startswith("#"):
                raise DotenvError(f"unexpected text after quoted value: {tail!r}", start_line, path)
        else:
            # Unquoted: a '#' preceded by whitespace starts a comment.
            value = re.split(r"\s+#", rest, maxsplit=1)[0].strip()
            expand = True

        add(key, value, start_line, expand)
        pos = end + 1
        line_no += 1

    return EnvFile(entries, path, unresolved)


def load(path: str | Path, *, interpolate: bool = True) -> EnvFile:
    """Read and parse a ``.env`` file from disk."""
    p = Path(path)
    return parse(p.read_text(encoding="utf-8"), str(p), interpolate=interpolate)
