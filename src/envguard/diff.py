"""Compare two ``.env`` files, e.g. a local ``.env`` and the committed ``.env.example``."""

from __future__ import annotations

from dataclasses import dataclass, field

from envguard.dotenv import EnvFile


@dataclass(slots=True)
class EnvDiff:
    left: str
    right: str
    missing: list[str] = field(default_factory=list)
    """Keys present in ``right`` but not in ``left``."""
    extra: list[str] = field(default_factory=list)
    """Keys present in ``left`` but not in ``right``."""
    changed: list[str] = field(default_factory=list)
    """Keys in both files whose values differ."""
    common: int = 0

    @property
    def in_sync(self) -> bool:
        return not self.missing and not self.extra

    def to_dict(self) -> dict[str, object]:
        return {
            "left": self.left,
            "right": self.right,
            "in_sync": self.in_sync,
            "missing": self.missing,
            "extra": self.extra,
            "changed": self.changed,
            "common": self.common,
        }


def diff(left: EnvFile, right: EnvFile) -> EnvDiff:
    """Diff the key sets (and values) of two env files, preserving file order."""
    lvals, rvals = left.as_dict(), right.as_dict()
    result = EnvDiff(left=left.path or "left", right=right.path or "right")
    result.missing = [k for k in right.names() if k not in lvals]
    result.extra = [k for k in left.names() if k not in rvals]
    shared = [k for k in left.names() if k in rvals]
    result.common = len(shared)
    result.changed = [k for k in shared if lvals[k] != rvals[k]]
    return result
