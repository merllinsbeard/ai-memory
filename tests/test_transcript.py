import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "bin" / "lib"))
from transcript import extract_last_turn, first_prompt  # type: ignore


def _write_jsonl(records):
    f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
    for r in records:
        f.write(json.dumps(r) + "\n")
    f.close()
    return Path(f.name)


def test_extract_last_assistant_text():
    p = _write_jsonl([
        {"type": "user", "message": {"content": "do thing"}},
        {"type": "assistant", "message": {"content": [
            {"type": "text", "text": "Done thing."},
        ]}},
    ])
    res = extract_last_turn(p)
    assert res["assistant"] == "Done thing."
    assert res["user"] == "do thing"


def test_extract_tools_and_files():
    p = _write_jsonl([
        {"type": "user", "message": {"content": "edit file"}},
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "/tmp/a.py"}},
            {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
            {"type": "text", "text": "Edited."},
        ]}},
    ])
    res = extract_last_turn(p)
    assert "Edit" in res["tools"]
    assert "Bash" in res["tools"]
    assert "/tmp/a.py" in res["files"]


def test_first_prompt():
    p = _write_jsonl([
        {"type": "user", "message": {"content": "hello world"}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "hi"}]}},
    ])
    assert first_prompt(p).startswith("hello world")


def test_missing_file_returns_empty():
    res = extract_last_turn("/nonexistent/path.jsonl")
    assert res["assistant"] == ""
    assert res["user"] == ""
