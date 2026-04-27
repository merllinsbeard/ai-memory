# Contributing

Thanks for your interest. ai-memory is a small focused tool — keep changes
minimal, well-tested, and aligned with the project's "boil the lake, not the
ocean" stance.

## Running tests

```bash
uv run --with pytest pytest tests/
```

All 34+ tests should pass before sending a PR. Tests are hermetic — they use
`tmp_path` fixtures and don't touch your real `~/.ai-memory/`.

## Code style

- Match what's there. No autoformatters, no linters enforced in CI.
- Python 3.11+. Use `uv run --with <pkg> python ...` for ad-hoc deps.
- Bash scripts: `set -euo pipefail`, `bash -n` should pass.
- Don't mock to make tests pass — see CLAUDE.md.

## Adding a provider

`bin/lib/providers.py` has the dispatch table. Each provider is a function
`(cfg, system, user, timeout) -> str | None`. Returning `None` skips to the
next provider in the chain. Use `_resolve_model(name, p_cfg)` to look up
model ids consistently — never hardcode dated model snapshots.

After adding the function, register it in `_DISPATCH` and add a
`[provider.<name>]` block to `config.toml` with at minimum: `endpoint`,
`api_key_env`, `model`. Document rate limits / cost in a comment.

## Testing hook changes

Hook payloads come from Claude Code and Codex via stdin. To dry-run the
Stop hook locally:

```bash
echo '{"session_id":"test","cwd":"'$PWD'","last_assistant_message":"test message"}' \
  | bin/notify-turn-end
```

Check `~/.ai-memory/logs/turn-end.log` for the result.

## Reporting issues

Open an issue at https://github.com/<your-fork>/ai-memory/issues with:

- macOS version
- `uv --version`, `terminal-notifier --version`
- Last 20 lines of `~/.ai-memory/logs/turn-end.log`
- Whether `claude` or `codex` CLI is installed (`which claude codex`)

Do NOT attach `memory.db` — it contains your session history.
