"""Provider chain mechanics: order, budget, missing-model graceful skip.

We don't mock the upstream APIs (per project policy); we replace the dispatch
table with stubs that record their calls. That tests the orchestration logic
in summarize() without sending real network traffic.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "bin" / "lib"))
import providers  # type: ignore


def make_stub(name, *, returns=None, sleeps=0.0, calls=None):
    def fn(cfg, system, user, timeout):
        if calls is not None:
            calls.append({"name": name, "timeout": timeout, "t": time.monotonic()})
        if sleeps:
            time.sleep(sleeps)
        return returns
    fn.__name__ = f"stub_{name}"
    return fn


def with_dispatch(monkeypatch, table):
    monkeypatch.setattr(providers, "_DISPATCH", table)
    monkeypatch.setattr(providers, "load_config", lambda: {})


def test_chain_returns_first_success(monkeypatch):
    calls = []
    with_dispatch(monkeypatch, {
        "openrouter-free": make_stub("free", returns="from-free", calls=calls),
        "anthropic-direct": make_stub("anthropic", returns="from-anthropic", calls=calls),
    })
    monkeypatch.setattr(providers, "load_config", lambda: {
        "summary": {"chain": ["openrouter-free", "anthropic-direct"]},
    })
    res = providers.summarize("sys", "user")
    assert res is not None
    assert res.text == "from-free"
    assert res.provider == "openrouter-free"
    assert len(calls) == 1, "second provider should not be called when first succeeds"


def test_chain_falls_through_on_none(monkeypatch):
    calls = []
    with_dispatch(monkeypatch, {
        "first": make_stub("first", returns=None, calls=calls),
        "second": make_stub("second", returns="hit", calls=calls),
    })
    monkeypatch.setattr(providers, "load_config", lambda: {
        "summary": {"chain": ["first", "second"]},
    })
    res = providers.summarize("sys", "user")
    assert res.text == "hit"
    assert res.provider == "second"
    assert [c["name"] for c in calls] == ["first", "second"]


def test_unknown_provider_in_chain_is_skipped(monkeypatch):
    calls = []
    with_dispatch(monkeypatch, {
        "real": make_stub("real", returns="ok", calls=calls),
    })
    monkeypatch.setattr(providers, "load_config", lambda: {
        "summary": {"chain": ["does-not-exist", "real"]},
    })
    res = providers.summarize("sys", "user")
    assert res.text == "ok"


def test_budget_cuts_chain_short(monkeypatch):
    calls = []
    # Each provider sleeps 1s and returns None; chain has 5 of them.
    with_dispatch(monkeypatch, {
        f"slow-{i}": make_stub(f"slow-{i}", returns=None, sleeps=1.0, calls=calls)
        for i in range(5)
    })
    monkeypatch.setattr(providers, "load_config", lambda: {
        "summary": {"chain": [f"slow-{i}" for i in range(5)], "timeout_sec": 5},
    })
    t0 = time.monotonic()
    res = providers.summarize("sys", "user", budget_sec=2)
    elapsed = time.monotonic() - t0
    assert res is None
    # Should stop after ~2s, not run all 5 (which would be ~5s)
    assert elapsed < 4.0, f"budget should cap total time, got {elapsed:.2f}s"


def test_resolve_model_uses_config_first(monkeypatch):
    monkeypatch.delenv("AI_MEMORY_FOO_MODEL", raising=False)
    assert providers._resolve_model("foo", {"model": "from-config"}) == "from-config"


def test_resolve_model_falls_back_to_env(monkeypatch):
    monkeypatch.setenv("AI_MEMORY_FOO_MODEL", "from-env")
    assert providers._resolve_model("foo", {}) == "from-env"


def test_resolve_model_returns_none_when_unset(monkeypatch, tmp_path):
    monkeypatch.delenv("AI_MEMORY_FOO_MODEL", raising=False)
    # Redirect log to a tmp path so we don't pollute the user's logs/turn-end.log
    monkeypatch.setattr(providers, "LOG_PATH", tmp_path / "turn-end.log")
    assert providers._resolve_model("foo", {}) is None
    log_text = (tmp_path / "turn-end.log").read_text()
    assert "provider-misconfigured" in log_text
    assert "foo" in log_text


def test_dash_in_provider_name_to_env_upper(monkeypatch):
    """openrouter-free → AI_MEMORY_OPENROUTER_FREE_MODEL"""
    monkeypatch.setenv("AI_MEMORY_OPENROUTER_FREE_MODEL", "openrouter/free")
    assert providers._resolve_model("openrouter-free", {}) == "openrouter/free"


def test_override_uses_single_provider(monkeypatch):
    calls = []
    with_dispatch(monkeypatch, {
        "a": make_stub("a", returns="a-out", calls=calls),
        "b": make_stub("b", returns="b-out", calls=calls),
    })
    monkeypatch.setattr(providers, "load_config", lambda: {
        "summary": {"chain": ["a", "b"]},
    })
    res = providers.summarize("sys", "user", override="b")
    assert res.text == "b-out"
    assert [c["name"] for c in calls] == ["b"]
