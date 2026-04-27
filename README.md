<p align="center">
  <img src="docs/icon.jpg" alt="AI Memory icon — anime girl with headphones, navy + cream halftone, encircled by orbital data lines around a central database glyph" width="220">
</p>

# AI Memory

<p align="center">
  <img src="docs/hero@1200.jpg" alt="AI Memory hero — anime girl with headphones, navy blueprint grid with orbital data lines and database glyph" width="780">
</p>

> Unified SQLite memory store and macOS notification stack for **Claude Code** and **Codex CLI**.
> One database, two agents, native 3-line turn-end banners, automatic recall on session start.

**At a glance:**

- **What** — captures every turn from both agents into a single `memory.db`, then surfaces a 3-line summary banner the moment a turn ends.
- **Why** — so you can step away from the terminal without losing context, and so a fresh session can recall what you were doing yesterday.
- **How** — Claude/Codex hooks pipe stdin JSON into Python scripts that summarize via an LLM, persist into SQLite, and dispatch via `terminal-notifier`.

Works out of the box on a free OpenRouter signup — no paid keys required.

---

## Requirements

- **macOS 13+** (Linux/Windows: tracked for v2)
- [`uv`](https://github.com/astral-sh/uv) — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [`terminal-notifier`](https://github.com/julienXX/terminal-notifier) — `brew install terminal-notifier`
- Python 3.11+ (bundled via uv)
- At least one of: [Claude Code](https://www.claude.com/product/claude-code), [Codex CLI](https://github.com/openai/codex)

No LLM API key is mandatory for first-run if you have the Claude or Codex CLI logged in — `claude-haiku` and `codex-spark` providers use the subscription auth. A free OpenRouter key (recommended) or `ANTHROPIC_API_KEY` makes summaries 3-5× faster.

## Install

```bash
git clone https://github.com/<you>/ai-memory.git
cd ai-memory
./install                              # default bundle id: com.example.aimemory
./install --bundle-id com.you.aimemory # custom bundle id (recommended)
```

The installer:

- Symlinks `~/.ai-memory → ./` so existing hook paths keep working
- Renders a launchd plist with your `$HOME` substituted in
- Builds and registers `~/Applications/AI Memory.app` for notification identity
- Merges hook entries into `~/.claude/settings.json` and `~/.codex/hooks.json` (with `.bak` backups)
- Bootstraps a fresh empty `memory.db` from `bin/lib/schema.sql` (preserves existing if present)
- Loads the 5-minute launchd safety-net collector

Re-running `./install` is safe — it deduplicates hook entries and never overwrites your `memory.db`.

### Get a free OpenRouter key (recommended)

1. Sign up at https://openrouter.ai (no credit card needed)
2. Create a key and add to your shell:
   ```bash
   echo 'export OPENROUTER_API_KEY=sk-or-v1-...' >> ~/.zshrc
   source ~/.zshrc
   ```

That gets you ~50 free summaries/day via OpenRouter's `openrouter/free` meta-router. If you have an Anthropic key, set `ANTHROPIC_API_KEY` instead for ~1-2s direct-API summaries.

## Provider chain

Default order, first non-empty result wins:

```
openrouter-free → anthropic-direct → openrouter → claude-haiku
```

| Provider           | Latency | Needs                     | Role                                       |
| ------------------ | ------- | ------------------------- | ------------------------------------------ |
| `openrouter-free`  | ~2-4s   | Free `OPENROUTER_API_KEY` | **Default** — free meta-router, 50 req/day |
| `anthropic-direct` | ~1-2s   | `ANTHROPIC_API_KEY`       | Fastest, highest quality                   |
| `openrouter`       | ~1-3s   | Paid OR credit            | Paid fallback, custom model via config     |
| `claude-haiku`     | ~6-12s  | `claude` CLI (sub)        | Subscription-only safety net, no API key   |
| `codex-spark`      | ~3-6s   | Codex Pro / OpenAI key    | **Opt-in** — uncomment alternate chain     |

### Alternate chains

Subscription-only (no API keys, slower):

```toml
chain = ["claude-haiku", "openrouter-free", "anthropic-direct", "openrouter"]
```

Codex Pro user:

```toml
chain = ["codex-spark", "openrouter-free", "anthropic-direct", "openrouter", "claude-haiku"]
```

If a provider's model is missing from config and no `AI_MEMORY_<NAME>_MODEL` env var is set, the chain logs `provider-misconfigured` and skips ahead instead of sending a doomed request.

## Summary style

Summaries are pure past-tense reports of what the agent just did — three short phrases, no imperatives, no "next step" advice, no alarm prefixes. Phrase 1 is the headline action and renders as the bold notification subtitle; phrases 2 and 3 are detail and status and flow into the body.

Customize via `SYSTEM_PROMPT_RU` / `SYSTEM_PROMPT_EN` in `bin/notify-turn-end`.

### What the LLM sees

Each turn-end call sends the system prompt above plus a user payload built from:

| Field            | Source                                                  | Limit      |
| ---------------- | ------------------------------------------------------- | ---------- |
| `cwd`            | Working dir from hook event                             | full       |
| `repo`, `branch` | Basename of cwd, `git rev-parse --abbrev-ref HEAD`      | full       |
| `diff`           | `git diff --shortstat`                                  | full       |
| last user prompt | Hook event or transcript JSONL (Claude) / event (Codex) | 600 chars  |
| last assistant   | Same source                                             | 1800 chars |
| tools used       | Parsed from transcript                                  | 8 names    |

The full assistant transcript and the SQLite DB are **never** sent. Redaction goes through `bin/lib/redact.py` (strips API keys, `.env`-style tokens, AWS/GCP creds).

## Hook flow

| Event            | Claude                            | Codex                             |
| ---------------- | --------------------------------- | --------------------------------- |
| SessionStart     | recall + collect --quick          | recall + collect --quick          |
| UserPromptSubmit | log-prompt                        | log-prompt                        |
| Stop             | notify-turn-end (3-line summary)  | notify-turn-end (3-line summary)  |
| Notification     | notify-attention                  | —                                 |
| SessionEnd       | collect                           | —                                 |
| PostToolUse      | format-after-edit (`Write\|Edit`) | format-after-edit (`apply_patch`) |
| PreCompact       | prompt-only                       | —                                 |

Both Claude and Codex Stop hooks fire `notify-turn-end`. The script reads stdin JSON, picks the agent from `hook_event_name` (Claude) or `event` / `turn_id` (Codex), runs the provider chain with a 22s budget, writes a banner via `terminal-notifier -sender <bundle>`, persists the turn into `memory.db`, and always emits `{}` on stdout (Codex Stop hook contract).

## Configuration

Edit `~/.ai-memory/config.toml`:

| Key                                  | Effect                                                     |
| ------------------------------------ | ---------------------------------------------------------- |
| `[summary] language`                 | `"en"` (default) or `"ru"`. Per-shell: `AI_MEMORY_LANG=`   |
| `[summary] chain`                    | Reorder providers, or single-provider via `AI_MEMORY_LLM`  |
| `[summary] timeout_sec`              | Per-provider timeout (default 18s; total budget 22s)       |
| `[provider.<name>] model`            | Per-provider model override; env: `AI_MEMORY_<NAME>_MODEL` |
| `[notify] sender`                    | Bundle id used by `terminal-notifier`                      |
| `[notify] sound` / `attention_sound` | macOS notification sound names                             |
| `[notify] throttle_sec`              | Skip banner spam for the same session (default 30s)        |
| `[recall] recent_sessions`           | Recent sessions surfaced on SessionStart (default 3)       |
| `[recall] recent_turns`              | Recent turns per session (default 2)                       |
| `[recall] max_chars`                 | Hard cap on injected context size (default 1500)           |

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

Add `~/.ai-memory/bin` to your `$PATH` to call `mem` directly:

```bash
echo 'export PATH="$HOME/.ai-memory/bin:$PATH"' >> ~/.zshrc
```

## Notifications

`terminal-notifier` requires Notification Center permission once. After the first hook fires you'll see a system prompt — grant it via **System Settings → Notifications → AI Memory**.

The custom app bundle (`com.example.aimemory` by default; override at install time with `--bundle-id`) holds the icon. To swap the icon:

```bash
sips -s format icns my.png --out templates/AI\ Memory.app.template/Contents/Resources/AppIcon.icns
./install --bundle-id <same-id-as-before>     # re-renders bundle
touch ~/Applications/AI\ Memory.app           # bumps mtime
/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/LaunchServices.framework/Versions/A/Support/lsregister -f ~/Applications/AI\ Memory.app
```

> **Note:** on macOS 14+, `terminal-notifier -sender` reliably swaps the notification's displayed app name but the icon sometimes falls back to the calling binary (terminal-notifier or the parent shell). If your icon stays generic, embed `terminal-notifier` inside `AI Memory.app/Contents/MacOS/` and invoke it from there — tracked as a follow-up.

## Privacy

Everything stays local except the redacted snippet sent to the active LLM provider. The repo deliberately ignores:

- `memory.db` and WAL siblings (your session history)
- `state/` (throttle markers, summary cache)
- `logs/` (turn-end, collect, launchd output)

See [What the LLM sees](#what-the-llm-sees) above for the exact payload sent on each turn.

## Uninstall

```bash
./uninstall            # removes hooks, plist, app bundle. Preserves memory.db.
./uninstall --purge    # also wipes ~/.ai-memory (DESTRUCTIVE)
```

## Logs

| Log                      | What                                                       |
| ------------------------ | ---------------------------------------------------------- |
| `logs/turn-end.log`      | Provider chain, throttle, headless detection, schema warns |
| `logs/collect.log`       | Periodic recap syncs from Claude + Codex stores            |
| `logs/launchd.{out,err}` | Output of the 5-minute safety-net collector                |
| `logs/log-prompt.log`    | UserPromptSubmit traces                                    |

## Tests

```bash
uv run --with pytest pytest tests/
```

34+ tests cover the redactor, transcript parser, schema migration, `normalize_summary` edge cases, provider chain orchestration, and template rendering. CI runs the same suite plus `plutil -lint` on rendered templates and verifies no `*.db` file is staged.

## License

MIT — see [LICENSE](LICENSE).
