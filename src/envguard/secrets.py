"""Heuristics for spotting secrets that probably should not be in a committed file."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

# (name, pattern) pairs for well-known credential formats.
KNOWN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS access key ID", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{60,}\b")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe live key", re.compile(r"\b(sk|rk)_live_[A-Za-z0-9]{16,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("OpenAI-style API key", re.compile(r"\bsk-(proj-)?[A-Za-z0-9_\-]{32,}\b")),
    ("SendGrid API key", re.compile(r"\bSG\.[A-Za-z0-9_\-]{22}\.[A-Za-z0-9_\-]{43}\b")),
    ("Private key block", re.compile(r"-----BEGIN ([A-Z]+ )?PRIVATE KEY-----")),
    (
        "JSON Web Token",
        re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]+"),
    ),
)

_SENSITIVE_NAME = re.compile(r"(SECRET|TOKEN|PASSWORD|PASSWD|PRIVATE|API_?KEY|CREDENTIAL)", re.I)
_PLACEHOLDER = re.compile(
    r"^(|changeme|change[-_]me|example|placeholder|xxx+|\*+|<[^>]*>|\$\{[^}]*\}|your[-_].*|replace[-_]?me.*|todo)$",
    re.I,
)

ENTROPY_THRESHOLD = 4.0
MIN_ENTROPY_LENGTH = 20


@dataclass(frozen=True, slots=True)
class SecretFinding:
    key: str
    reason: str


def shannon_entropy(value: str) -> float:
    """Bits of entropy per character of ``value``."""
    if not value:
        return 0.0
    counts = Counter(value)
    total = len(value)
    return -sum((n / total) * math.log2(n / total) for n in counts.values())


def looks_sensitive_name(key: str) -> bool:
    """True when a variable name suggests it holds a credential."""
    return bool(_SENSITIVE_NAME.search(key))


def is_placeholder(value: str) -> bool:
    return bool(_PLACEHOLDER.match(value.strip()))


def detect(key: str, value: str) -> SecretFinding | None:
    """Return a finding if ``value`` looks like a real secret."""
    if is_placeholder(value):
        return None
    for name, pattern in KNOWN_PATTERNS:
        if pattern.search(value):
            return SecretFinding(key, f"looks like a {name}")
    # URLs with embedded passwords, e.g. postgres://user:pass@host/db
    if re.search(r"://[^/\s:@]+:[^/\s@]+@", value):
        return SecretFinding(key, "URL contains embedded credentials")
    compact = value.strip()
    # URLs are naturally high-entropy; credentials inside them are caught above.
    is_url = "://" in compact
    if len(compact) >= MIN_ENTROPY_LENGTH and " " not in compact and not is_url:
        entropy = shannon_entropy(compact)
        if entropy >= ENTROPY_THRESHOLD:
            return SecretFinding(key, f"high-entropy value ({entropy:.1f} bits/char)")
    if looks_sensitive_name(key) and len(compact) >= 8:
        return SecretFinding(key, "non-placeholder value for a credential-like name")
    return None


def mask(value: str) -> str:
    """Mask a secret for display, keeping a short prefix for recognisability."""
    if len(value) <= 4:
        return "*" * len(value)
    return value[:4] + "*" * min(len(value) - 4, 12)
