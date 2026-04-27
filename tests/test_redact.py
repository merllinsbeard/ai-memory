import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "bin" / "lib"))
from redact import redact  # type: ignore


def test_anthropic_key():
    s = "use sk-ant-api03-AAAA1234567890bbbbccccddddeeee for tests"
    out = redact(s)
    assert "sk-ant-api03" not in out
    assert "[REDACTED:anthropic-key]" in out


def test_github_pat():
    s = "token=ghp_" + "a" * 36
    assert "[REDACTED:github-pat]" in redact(s)


def test_aws_key():
    assert "[REDACTED:aws-akid]" in redact("AKIA1234567890ABCDEF foo")


def test_jwt():
    s = "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTYifQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    out = redact(s)
    assert "[REDACTED:" in out


def test_openai_sk():
    out = redact("OPENAI=sk-AAAAAAAAAAAAAAAAAAAA")
    assert "[REDACTED:openai-key]" in out


def test_no_false_positive_normal_text():
    s = "Implemented Stop hook for Claude Code"
    assert redact(s) == s


def test_empty():
    assert redact(None) == ""
    assert redact("") == ""
