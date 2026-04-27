"""Read Claude Code jsonl transcripts and extract last assistant/user turn,
tools used, and files touched. Codex rollouts are also jsonl-ish; we treat
them best-effort but mostly rely on Codex Stop hook payload directly."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _iter_records(path: str | Path):
    p = Path(path)
    if not p.exists():
        return
    with p.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def extract_last_turn(path: str | Path) -> dict[str, Any]:
    """Return last assistant text, last user text, tools used in last turn,
    files touched in last turn. Walks records in reverse to find the most
    recent assistant message and counts tool_use blocks back to the previous
    user message.
    """
    records = list(_iter_records(path))
    last_assistant_text = ""
    last_user_text = ""
    tools: list[str] = []
    files: list[str] = []
    found_assistant = False

    for rec in reversed(records):
        rtype = rec.get("type")
        msg = rec.get("message") or {}
        content = msg.get("content")

        if rtype == "assistant" and not found_assistant:
            if isinstance(content, list):
                texts = [
                    b.get("text", "") for b in content
                    if isinstance(b, dict) and b.get("type") == "text"
                ]
                last_assistant_text = "\n".join(t for t in texts if t).strip()
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        name = b.get("name", "")
                        if name:
                            tools.append(name)
                        inp = b.get("input") or {}
                        for key in ("file_path", "filePath", "path"):
                            v = inp.get(key)
                            if isinstance(v, str):
                                files.append(v)
            found_assistant = True
            continue

        if rtype == "assistant" and found_assistant:
            if isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        name = b.get("name", "")
                        if name:
                            tools.append(name)

        if rtype == "user" and found_assistant:
            if isinstance(content, str):
                last_user_text = content
            elif isinstance(content, list):
                texts = [
                    b.get("text", "") for b in content
                    if isinstance(b, dict) and b.get("type") == "text"
                ]
                last_user_text = "\n".join(t for t in texts if t).strip()
            if last_user_text:
                break

    return {
        "assistant": last_assistant_text[:4000],
        "user": last_user_text[:2000],
        "tools": list(dict.fromkeys(tools)),
        "files": list(dict.fromkeys(files)),
    }


def first_prompt(path: str | Path) -> str:
    """First user message text from a transcript (truncated)."""
    for rec in _iter_records(path):
        if rec.get("type") != "user":
            continue
        content = (rec.get("message") or {}).get("content")
        if isinstance(content, str):
            return content[:500]
        if isinstance(content, list):
            for b in content:
                if isinstance(b, dict) and b.get("type") == "text":
                    return (b.get("text") or "")[:500]
    return ""
