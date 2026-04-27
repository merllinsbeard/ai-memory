"""Mask common secret patterns before persisting prompts/summaries."""
from __future__ import annotations

import re

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("anthropic-key", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("openai-key",    re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("github-pat",    re.compile(r"ghp_[A-Za-z0-9]{36}")),
    ("github-fine",   re.compile(r"github_pat_[A-Za-z0-9_]{60,}")),
    ("aws-akid",      re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack-bot",     re.compile(r"xox[abpr]-[A-Za-z0-9-]{10,}")),
    ("jwt",           re.compile(r"eyJ[A-Za-z0-9_=-]{8,}\.[A-Za-z0-9_=-]{8,}\.[A-Za-z0-9_./+=-]{8,}")),
    ("gen-bearer",    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{20,}")),
]


def redact(text: str | None) -> str:
    if not text:
        return ""
    out = text
    for label, pat in PATTERNS:
        out = pat.sub(f"[REDACTED:{label}]", out)
    return out


if __name__ == "__main__":
    import sys
    print(redact(sys.stdin.read()))
