"""Automated public-repository hygiene checks (no secrets or internal links)."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "dist", "__pycache__", ".terraform", ".local_data"}

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("hardcoded_google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("internal_corp_domain", re.compile(r"\.corp\.google\.com\b|googleplex\.com\b", re.IGNORECASE)),
    ("internal_shortlink", re.compile(r"\bgo/[a-z0-9_-]{3,}\b")),
    ("internal_google_email", re.compile(r"\b[A-Za-z0-9._%+-]+@google\.com\b", re.IGNORECASE)),
    ("internal_repo_path", re.compile(r"//depot/google3/|/google/src/")),
]


def test_no_secrets_or_internal_references() -> None:
    findings: list[str] = []
    for path in REPO_ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts) or not path.is_file():
            continue
        if path.name in {"test_security_hygiene.py", ".env"} or path.name.endswith(".tfvars"):
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in FORBIDDEN_PATTERNS:
            if pattern.search(content):
                findings.append(f"{label} in {path.relative_to(REPO_ROOT)}")
    assert not findings, f"Hygiene violations found: {findings}"
