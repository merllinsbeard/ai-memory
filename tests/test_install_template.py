"""Validate that templates render to syntactically correct files.

Catches regressions in the template syntax (e.g., a stray ${...} placeholder
that doesn't get substituted, or invalid plist/JSON structure).
"""
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
TEMPLATES = ROOT / "templates"

SUBS = {
    "AI_MEMORY_ROOT": "/tmp/ai-memory-test-root",
    "HOME": "/Users/testuser",
    "BUNDLE_ID": "com.example.test",
}


def render(template_path: Path) -> str:
    text = template_path.read_text()
    for k, v in SUBS.items():
        text = text.replace("${" + k + "}", v)
    return text


def test_launchd_plist_template_renders_to_valid_plist(tmp_path):
    rendered = render(TEMPLATES / "launchd.plist.template")
    out = tmp_path / "rendered.plist"
    out.write_text(rendered)
    result = subprocess.run(["plutil", "-lint", str(out)], capture_output=True, text=True)
    assert result.returncode == 0, f"plutil -lint failed: {result.stdout} {result.stderr}"
    # All placeholders must be substituted
    assert "${" not in rendered, f"Unsubstituted placeholder in rendered plist:\n{rendered}"
    # Bundle id appears as the Label
    assert SUBS["BUNDLE_ID"] in rendered


def test_app_info_plist_template_renders_to_valid_plist(tmp_path):
    rendered = render(TEMPLATES / "AI Memory.app.template" / "Contents" / "Info.plist")
    out = tmp_path / "Info.plist"
    out.write_text(rendered)
    result = subprocess.run(["plutil", "-lint", str(out)], capture_output=True, text=True)
    assert result.returncode == 0
    assert "${" not in rendered
    assert f"<string>{SUBS['BUNDLE_ID']}</string>" in rendered


@pytest.mark.parametrize("name", ["claude-hooks.json.fragment", "codex-hooks.json.fragment"])
def test_hook_fragment_renders_to_valid_json(name):
    rendered = render(TEMPLATES / name)
    assert "${" not in rendered, f"Unsubstituted placeholder in {name}:\n{rendered}"
    parsed = json.loads(rendered)
    assert isinstance(parsed, dict)
    # Every hook command path should reference our runtime root
    for event, blocks in parsed.items():
        assert isinstance(blocks, list), f"{name}: {event} not a list"
        for block in blocks:
            for hook in block.get("hooks", []):
                assert hook.get("type") == "command"
                assert SUBS["AI_MEMORY_ROOT"] in hook["command"]


def test_no_committed_db_files():
    """The repo must never include a memory.db or its WAL siblings."""
    # Skip if not in a git repo (e.g., running from a tarball)
    git_dir = ROOT / ".git"
    if not git_dir.exists():
        pytest.skip("not a git repo")
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    tracked = set(result.stdout.splitlines())
    forbidden = {"memory.db", "memory.db-shm", "memory.db-wal"}
    bad = tracked & forbidden
    assert not bad, f"Forbidden DB files tracked in repo: {bad}"
    # Also: no .db files anywhere in tracked files (catches accidents)
    db_files = [f for f in tracked if f.endswith(".db")]
    assert not db_files, f"Tracked .db files: {db_files}"
