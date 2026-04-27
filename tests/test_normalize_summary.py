"""Verify normalize_summary handles real newlines, literal \\n, /n, and <br>.

The LLM occasionally emits a literal backslash-n instead of a real newline;
without normalization that ends up rendered verbatim in the macOS notification
banner. See bin/notify-turn-end normalize_summary().
"""
import importlib.util
import importlib.machinery
import sys
import types
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "bin" / "lib"))

# notify-turn-end is a uv-script with a hyphenated filename; use SourceFileLoader
# explicitly because spec_from_file_location won't auto-detect the loader for
# files without a recognized extension.
_loader = importlib.machinery.SourceFileLoader(
    "notify_turn_end", str(ROOT / "bin" / "notify-turn-end")
)
_spec = importlib.util.spec_from_loader("notify_turn_end", _loader)
_module = importlib.util.module_from_spec(_spec)
sys.modules["notify_turn_end"] = _module
_loader.exec_module(_module)
normalize_summary = _module.normalize_summary


def test_real_newlines():
    out = normalize_summary("phrase one\nphrase two\nphrase three")
    assert out == ("phrase one", "phrase two", "phrase three")


def test_literal_backslash_n():
    # The exact failure mode the user spotted in the wild
    text = "Custom app-bundle registered, Claude icon.\\nNext — verify in real session."
    line1, line2, line3 = normalize_summary(text)
    assert line1 == "Custom app-bundle registered, Claude icon."
    assert line2 == "Next — verify in real session."
    assert line3 == ""


def test_br_tag():
    out = normalize_summary("first<br>second<br>third")
    assert out == ("first", "second", "third")

    out = normalize_summary("first<br/>second<br />third")
    assert out == ("first", "second", "third")


def test_slash_n():
    out = normalize_summary("a/nb/nc")
    assert out == ("a", "b", "c")


def test_strips_phrase_prefix():
    out = normalize_summary("Phrase 1: did the thing\nPhrase 2: ok\nPhrase 3: next")
    # Russian "Фраза" prefix is also stripped per code in normalize_summary
    assert out[0] == "did the thing"
    assert out[1] == "ok"
    assert out[2] == "next"


def test_strips_russian_prefix():
    out = normalize_summary("Фраза 1: сделал X\nФраза 2: чисто\nФраза 3: дальше Y")
    assert out[0] == "сделал X"
    assert out[1] == "чисто"
    assert out[2] == "дальше Y"


def test_pads_short_input():
    out = normalize_summary("only one phrase")
    assert out == ("only one phrase", "", "")


def test_strips_quotes():
    out = normalize_summary('"phrase one"\n"phrase two"\n"phrase three"')
    assert out == ("phrase one", "phrase two", "phrase three")
