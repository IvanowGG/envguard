"""SARIF 2.1.0 output so findings show up in GitHub code scanning."""

from __future__ import annotations

from pathlib import PurePath
from typing import Any

from envguard import __version__
from envguard.checker import Level, Report

SCHEMA_URI = "https://json.schemastore.org/sarif-2.1.0.json"
INFO_URI = "https://github.com/IvanowGG/envguard"

RULES: dict[str, str] = {
    "missing": "A required variable is not defined.",
    "empty": "A required variable is defined but empty.",
    "invalid": "A value does not match its declared type or constraints.",
    "unknown": "A variable is not declared in the schema.",
    "duplicate": "A variable is defined more than once.",
    "secret": "A value looks like a real credential.",
    "undefined-ref": "A ${VAR} reference points to an undefined variable.",
}


def _uri(source: str) -> str:
    return PurePath(source).as_posix()


def to_sarif(reports: list[Report]) -> dict[str, Any]:
    """Convert one or more reports into a SARIF log."""
    used = sorted({i.code for r in reports for i in r.issues})
    rules = [
        {
            "id": code,
            "name": code.replace("-", " ").title().replace(" ", ""),
            "shortDescription": {"text": RULES.get(code, code)},
            "helpUri": f"{INFO_URI}#configuration",
        }
        for code in used
    ]
    results = []
    for report in reports:
        for issue in report.issues:
            location: dict[str, Any] = {"artifactLocation": {"uri": _uri(report.source)}}
            # Missing variables have no line; point at the top of the file.
            location["region"] = {"startLine": issue.line or 1}
            results.append(
                {
                    "ruleId": issue.code,
                    "ruleIndex": used.index(issue.code),
                    "level": "error" if issue.level is Level.ERROR else "warning",
                    "message": {"text": f"{issue.key}: {issue.message}"},
                    "locations": [{"physicalLocation": location}],
                }
            )
    return {
        "$schema": SCHEMA_URI,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "envguard",
                        "version": __version__,
                        "informationUri": INFO_URI,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
