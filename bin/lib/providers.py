"""LLM provider chain for turn-end summaries.

Providers implement summarize(system, user, timeout) -> str | None.
Returns None on failure so the chain can fall through.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import shutil
import subprocess
import tomllib
import urllib.request
import urllib.error
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CONFIG_PATH = Path.home() / ".ai-memory" / "config.toml"
LOG_PATH = Path.home() / ".ai-memory" / "logs" / "turn-end.log"


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    with CONFIG_PATH.open("rb") as fh:
        return tomllib.load(fh)


def _log(msg: str) -> None:
    """Append a tab-separated event to logs/turn-end.log. Best-effort."""
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(f"{_dt.datetime.now().isoformat(timespec='seconds')}\t{msg}\n")
    except Exception:
        pass


def _resolve_model(provider_name: str, p_cfg: dict[str, Any]) -> str | None:
    """Look up a model id for `provider_name`. Order: config > env > None.

    Env var convention: AI_MEMORY_<UPPER_SNAKE>_MODEL. Returns None and logs
    if both are unset so the chain skips this provider instead of sending
    an empty/doomed request to the upstream API.
    """
    model = p_cfg.get("model")
    if model:
        return str(model)
    env_var = f"AI_MEMORY_{provider_name.upper().replace('-', '_')}_MODEL"
    env_value = os.environ.get(env_var)
    if env_value:
        return env_value
    _log(f"provider-misconfigured\t{provider_name}\tno model in config or {env_var}")
    return None


@dataclass
class ProviderResult:
    text: str
    provider: str


def _run_cmd(cmd: list[str], stdin_text: str, timeout: int) -> str | None:
    try:
        out = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if out.returncode != 0:
            return None
        body = (out.stdout or "").strip()
        return body or None
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None


def _provider_codex_spark(cfg: dict[str, Any], system: str, user: str, timeout: int) -> str | None:
    p = cfg.get("provider", {}).get("codex-spark") or {}
    cmd_name = p.get("command", "codex")
    if not shutil.which(cmd_name):
        return None
    # No safe default args — if config is missing them, signal misconfigured
    # rather than guessing a model name that may have been deprecated.
    args = p.get("args")
    if not args:
        _log("provider-misconfigured\tcodex-spark\tno args in config")
        return None
    payload = f"<system>\n{system}\n</system>\n\n<task>\n{user}\n</task>"
    return _run_cmd([cmd_name, *list(args)], payload, timeout)


def _provider_claude_haiku(cfg: dict[str, Any], system: str, user: str, timeout: int) -> str | None:
    p = cfg.get("provider", {}).get("claude-haiku") or {}
    cmd_name = p.get("command", "claude")
    if not shutil.which(cmd_name):
        return None
    base_args = p.get("args")
    if not base_args:
        _log("provider-misconfigured\tclaude-haiku\tno args in config")
        return None
    # --system-prompt fully replaces Claude's default system prompt so the
    # model actually follows the strict 3-line format instead of being
    # nudged by the long Claude Code system prompt.
    args = [cmd_name, *list(base_args), "--system-prompt", system]
    return _run_cmd(args, user, timeout)


def _openrouter_call(cfg: dict[str, Any], provider_name: str, system: str, user: str, timeout: int) -> str | None:
    """Shared OpenRouter implementation. Used for both paid and free variants."""
    p = cfg.get("provider", {}).get(provider_name) or {}
    api_env = p.get("api_key_env", "OPENROUTER_API_KEY")
    api_key = os.environ.get(api_env, "")
    if not api_key:
        return None
    endpoint = p.get("endpoint", "https://openrouter.ai/api/v1/chat/completions")
    model = _resolve_model(provider_name, p)
    if not model:
        return None
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": 220,
        "temperature": 0.4,
    }).encode()
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://ai-memory.local",
            "X-Title": "ai-memory turn-end summarizer",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        choices = data.get("choices") or []
        if not choices:
            return None
        msg = (choices[0].get("message") or {}).get("content") or ""
        return msg.strip() or None
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError,
            json.JSONDecodeError, OSError, AttributeError):
        return None


def _provider_openrouter(cfg, system, user, timeout):
    return _openrouter_call(cfg, "openrouter", system, user, timeout)


def _provider_openrouter_free(cfg, system, user, timeout):
    return _openrouter_call(cfg, "openrouter-free", system, user, timeout)


def _provider_anthropic_direct(cfg: dict[str, Any], system: str, user: str, timeout: int) -> str | None:
    p = cfg.get("provider", {}).get("anthropic-direct") or {}
    api_env = p.get("api_key_env", "ANTHROPIC_API_KEY")
    api_key = os.environ.get(api_env, "")
    if not api_key:
        return None
    endpoint = p.get("endpoint", "https://api.anthropic.com/v1/messages")
    model = _resolve_model("anthropic-direct", p)
    if not model:
        return None
    max_tokens = int(p.get("max_tokens", 220))
    body = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        blocks = data.get("content") or []
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        return text or None
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, OSError):
        return None


_DISPATCH = {
    "anthropic-direct": _provider_anthropic_direct,
    "codex-spark": _provider_codex_spark,
    "claude-haiku": _provider_claude_haiku,
    "openrouter": _provider_openrouter,
    "openrouter-free": _provider_openrouter_free,
}


def summarize(system: str, user: str, *, override: str | None = None,
              budget_sec: int | None = None) -> ProviderResult | None:
    """Walk the configured provider chain. Return first non-empty result.

    `budget_sec` caps total time spent across all providers. If exceeded,
    remaining providers are skipped and the caller falls back.
    """
    import time as _t
    cfg = load_config()
    summary_cfg = cfg.get("summary") or {}
    per_timeout = int(summary_cfg.get("timeout_sec", 6))
    chain: list[str]
    if override:
        chain = [override]
    else:
        chain = list(summary_cfg.get("chain") or [
            "openrouter-free", "anthropic-direct", "openrouter", "claude-haiku",
        ])

    deadline = (_t.monotonic() + budget_sec) if budget_sec else None
    for name in chain:
        if deadline is not None and _t.monotonic() >= deadline:
            break
        fn = _DISPATCH.get(name)
        if not fn:
            continue
        # Effective per-call timeout: min of per_timeout and remaining budget.
        eff = per_timeout
        if deadline is not None:
            remain = max(1, int(deadline - _t.monotonic()))
            eff = min(per_timeout, remain)
        text = fn(cfg, system, user, eff)
        if text:
            return ProviderResult(text=text, provider=name)
    return None
