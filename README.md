<p align="center">
  <img src="docs/icon.jpg" alt="AI Memory icon — anime girl with headphones, navy + cream halftone, encircled by orbital data lines around a central database glyph" width="220">
</p>

# AI Memory

<p align="center">
  <img src="docs/hero@1200.jpg" alt="AI Memory hero — anime girl with headphones, navy blueprint grid with orbital data lines and database glyph" width="780">
</p>

Unified SQLite-backed memory store and macOS notification stack for Claude Code
and Codex. One database, two agents, native 3-line notifications with
LLM-generated turn summaries, automatic recall on session start.

Works out of the box on a free OpenRouter signup — no paid keys required.

## Requirements

- **macOS 13+** (Linux/Windows: tracked for v2)
- [`uv`](https://github.com/astral-sh/uv) — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [`terminal-notifier`](https://github.com/julienXX/terminal-notifier) — `brew install terminal-notifier`
- Python 3.11+ (bundled with macOS or via uv)
- At least one of: [Claude Code](https://www.claude.com/product/claude-code), [Codex CLI](https://github.com/openai/codex)

## Install

```bash
git clone https://github.com/<you>/ai-memory.git
cd ai-memory
./install
```

The installer:

- Symlinks `~/.ai-memory → ./` so existing hook paths keep working
- Renders a launchd plist with your `$HOME` substituted in
- Builds and registers `~/Applications/AI Memory.app` for notification identity
- Merges hook entries into `~/.claude/settings.json` and `~/.codex/hooks.json` (with `.bak` backups)
- Bootstraps a fresh empty `memory.db` from `bin/lib/schema.sql` (preserves existing if present)
- Loads the 5-minute launchd safety-net collector

Re-running `./install` is safe — it doesn't duplicate hook entries and never overwrites your `memory.db`.

## Get a free OpenRouter key (optional but recommended)

1. Sign up at https://openrouter.ai (no credit card needed)
2. Create a key and add to your shell:
   ```bash
   echo 'export OPENROUTER_API_KEY=sk-or-v1-...' >> ~/.zshrc
   source ~/.zshrc
   ```

That gets you 50 free summaries/day via OpenRouter's `openrouter/free` meta-router. If you have an Anthropic key, set `ANTHROPIC_API_KEY` instead for ~1-2s direct-API summaries.

## How it works

### Provider chain

Default order, first non-empty result wins:

```
openrouter-free → anthropic-direct → openrouter → claude-haiku
```

| Provider           | Latency | Needs                     | Notes                                 |
| ------------------ | ------- | ------------------------- | ------------------------------------- |
| `openrouter-free`  | ~2-4s   | Free `OPENROUTER_API_KEY` | Default. Free signup, 50 req/day.     |
| `anthropic-direct` | ~1-2s   | `ANTHROPIC_API_KEY`       | Highest quality.                      |
| `openrouter`       | ~1-3s   | Paid OR credit            | Custom model via config.              |
| `claude-haiku`     | ~6-12s  | `claude` CLI (sub)        | Last resort. Slow, no API key needed. |

`codex-spark` is available but **not in the default chain** — it requires a Codex Pro / OpenAI API key. To enable, uncomment the alternate chain in `config.toml`.

If a provider's model is missing from config and no `AI_MEMORY_<NAME>_MODEL` env var is set, the chain logs `provider-misconfigured` and skips ahead instead of sending a doomed request.

### Hook flow

| Event            | Claude                           | Codex                           |
| ---------------- | -------------------------------- | ------------------------------- |
| SessionStart     | recall + collect --quick         | same                            |
| UserPromptSubmit | log-prompt                       | log-prompt                      |
| Stop             | notify-turn-end (3-line summary) | notify-turn-end                 |
| Notification     | notify-attention                 | —                               |
| SessionEnd       | collect                          | —                               |
| PostToolUse      | format-after-edit (Write\|Edit)  | format-after-edit (apply_patch) |
| PreCompact       | prompt-only                      | —                               |

The Stop hook reads stdin JSON, dedups the agent (Claude vs Codex) from explicit `hook_event_name` / `event` fields when present, runs the provider chain with a 22s budget, dispatches a banner via `terminal-notifier -sender <bundle>`, and persists the turn into `memory.db`.

## Configuration

Edit `~/.ai-memory/config.toml`:

- **Language** — set `[summary] language = "en"` (default) or `"ru"`. Override per-shell with `AI_MEMORY_LANG=en`.
- **Chain** — reorder providers, or restrict to a single one with `AI_MEMORY_LLM=<provider>`.
- **Per-provider model** — `[provider.<name>] model = "..."`, or env override `AI_MEMORY_<NAME>_MODEL=...`.
- **Throttle** — `[notify] throttle_sec = 30` skips banner spam for the same session.
- **Recall** — `[recall] recent_sessions`, `recent_turns`, `max_chars` shape the SessionStart context.

## CLI

```bash
mem recent [-n 20]      # most recent sessions across both agents
mem search "stop hook"  # FTS over summaries + first prompts
mem project [path]      # sessions tied to a project (cwd)
mem session <id>        # one session in detail
mem stats               # row counts, db size, providers used
mem export --since 7d   # ndjson dump
mem provider [name]     # show / set provider override
```

## Notifications

`terminal-notifier` requires Notification Center permission once. After the first hook fires you'll see a system prompt; grant it via System Settings → Notifications → AI Memory. The custom app bundle (`com.example.aimemory` by default — set via `--bundle-id` in `./install`) holds the icon — swap it by replacing `templates/AI Memory.app.template/Contents/Resources/AppIcon.icns` and re-running `./install`.

## Privacy

Everything stays local. The repo deliberately ignores:

- `memory.db` and WAL siblings (your session history)
- `state/` (throttle markers, summary cache)
- `logs/` (turn-end, collect, launchd output)

LLM provider calls send the last user prompt and assistant reply (truncated, secret-redacted via `bin/lib/redact.py`) to whichever provider runs first. They do not see your full DB. To verify: read `bin/notify-turn-end` `summarize()` call site.

## Uninstall

```bash
./uninstall            # removes hooks, plist, app bundle. Preserves memory.db.
./uninstall --purge    # also wipes ~/.ai-memory (DESTRUCTIVE)
```

## Logs

- `logs/turn-end.log` — provider chain, throttle, headless detection, schema warnings
- `logs/collect.log` — periodic recap syncs from Claude + Codex stores
- `logs/launchd.{out,err}` — output of the 5-minute safety-net collector
- `logs/log-prompt.log` — UserPromptSubmit traces

## Tests

```bash
uv run --with pytest pytest tests/
```

34+ tests cover the redactor, transcript parser, schema migration, normalize_summary edge cases, provider chain orchestration, and template rendering. CI runs the same suite plus `plutil -lint` on rendered templates and verifies no `*.db` file is staged.

## License

MIT — see [LICENSE](LICENSE).
