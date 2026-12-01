"""Validate a parsed ``.env`` file against a :class:`~envguard.schema.Schema`."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum

from envguard import secrets
from envguard.dotenv import EnvFile
from envguard.schema import Schema, VarSpec
from envguard.validators import FALSE_VALUES, TRUE_VALUES, validate


class Level(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class Issue:
    level: Level
    code: str
    key: str
    message: str
    line: int | None = None

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["level"] = str(self.level)
        return data


@dataclass(slots=True)
class Report:
    """The outcome of checking one env file."""

    source: str
    issues: list[Issue] = field(default_factory=list)
    checked: int = 0

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level is Level.ERROR]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level is Level.WARNING]

    def ok(self, strict: bool = False) -> bool:
        return not self.errors and not (strict and self.warnings)

    def to_dict(self, strict: bool = False) -> dict[str, object]:
        return {
            "source": self.source,
            "ok": self.ok(strict),
            "checked": self.checked,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "issues": [i.to_dict() for i in self.issues],
        }


def check(env: EnvFile, schema: Schema, *, scan_secrets: bool = True) -> Report:
    """Validate ``env`` against ``schema`` and return every problem found."""
    report = Report(source=env.path or "<env>")
    values = env.as_dict()

    for key, lines in env.duplicates().items():
        report.issues.append(
            Issue(
                Level.WARNING,
                "duplicate",
                key,
                f"defined {len(lines)} times (lines {', '.join(map(str, lines))}); last one wins",
                lines[-1],
            )
        )

    for key, names in env.unresolved.items():
        refs = ", ".join("${" + n + "}" for n in names)
        report.issues.append(
            Issue(
                Level.WARNING,
                "undefined-ref",
                key,
                f"references undefined {refs} (expanded to empty)",
                env.line_of(key),
            )
        )

    for name, spec in schema.vars.items():
        line = env.line_of(name)
        trigger = _required_trigger(spec, values)
        required = spec.required or trigger is not None
        because = f" because {trigger}" if trigger else ""
        if name not in values:
            if required:
                hint = f" ({spec.description})" if spec.description else ""
                report.issues.append(
                    Issue(
                        Level.ERROR,
                        "missing",
                        name,
                        f"required variable is missing{because}{hint}",
                    )
                )
            continue

        report.checked += 1
        value = values[name]
        if value == "" and required:
            report.issues.append(
                Issue(Level.ERROR, "empty", name, f"required variable is empty{because}", line)
            )
            continue
        if value == "":
            continue

        reason = validate(spec.type, value, spec.options)
        if reason:
            shown = secrets.mask(value) if spec.secret else None
            if shown is not None:
                reason = reason.replace(repr(value), repr(shown))
            report.issues.append(Issue(Level.ERROR, "invalid", name, reason, line))

    for key in env.names():
        if key in schema:
            continue
        level = Level.WARNING if schema.allow_extra else Level.ERROR
        report.issues.append(
            Issue(level, "unknown", key, "not declared in schema", env.line_of(key))
        )

    if scan_secrets:
        report.issues.extend(scan(env, schema))

    report.issues.sort(key=lambda i: (i.line is None, i.line or 0, i.key))
    return report


def _normalise(value: str) -> str:
    v = value.strip().lower()
    if v in TRUE_VALUES:
        return "true"
    if v in FALSE_VALUES:
        return "false"
    return value.strip()


def _required_trigger(spec: VarSpec, values: dict[str, str]) -> str | None:
    """Describe why a conditionally required variable is required, or return None."""
    if spec.required or not spec.required_if:
        return None
    for other, expected in spec.required_if.items():
        if other not in values or _normalise(values[other]) != _normalise(expected):
            return None
    return " and ".join(f"{k}={v}" for k, v in spec.required_if.items())


def scan(env: EnvFile, schema: Schema | None = None) -> list[Issue]:
    """Flag values that look like real credentials.

    Variables the schema marks ``secret = true`` are expected to hold secrets and
    are skipped, so a schema can document intent and silence known cases.
    """
    issues: list[Issue] = []
    for key, value in env.as_dict().items():
        if schema is not None and key in schema and schema.vars[key].secret:
            continue
        finding = secrets.detect(key, value)
        if finding:
            issues.append(Issue(Level.WARNING, "secret", key, finding.reason, env.line_of(key)))
    return issues
