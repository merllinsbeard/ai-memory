-- Unified AI Memory schema for Claude Code + Codex
-- Idempotent: safe to run on existing DB (CREATE IF NOT EXISTS).

CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY,
  cwd TEXT UNIQUE NOT NULL,
  repo_name TEXT,
  git_remote TEXT,
  first_seen TEXT NOT NULL,
  last_seen TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  id INTEGER PRIMARY KEY,
  agent TEXT NOT NULL,
  source_id TEXT NOT NULL,
  project_id INTEGER REFERENCES projects(id),
  summary TEXT,
  first_prompt TEXT,
  git_branch TEXT,
  git_sha TEXT,
  model TEXT,
  message_count INTEGER,
  tokens_used INTEGER,
  started_at TEXT,
  ended_at TEXT,
  transcript_path TEXT,
  archived INTEGER DEFAULT 0,
  imported_at TEXT,
  UNIQUE(agent, source_id)
);

CREATE TABLE IF NOT EXISTS turns (
  id INTEGER PRIMARY KEY,
  session_id INTEGER REFERENCES sessions(id),
  ts TEXT NOT NULL,
  summary TEXT NOT NULL,
  files_touched TEXT,
  tools_used TEXT,
  git_diff_stat TEXT,
  duration_sec INTEGER,
  had_error INTEGER DEFAULT 0,
  provider TEXT
);

CREATE TABLE IF NOT EXISTS prompts (
  id INTEGER PRIMARY KEY,
  session_id INTEGER REFERENCES sessions(id),
  ts TEXT NOT NULL,
  text TEXT,
  cwd TEXT,
  agent TEXT
);

CREATE INDEX IF NOT EXISTS idx_sessions_project ON sessions(project_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_started ON sessions(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_turns_session ON turns(session_id, ts DESC);
CREATE INDEX IF NOT EXISTS idx_prompts_session ON prompts(session_id, ts DESC);
CREATE INDEX IF NOT EXISTS idx_prompts_ts ON prompts(ts DESC);

CREATE VIRTUAL TABLE IF NOT EXISTS sessions_fts USING fts5(
  summary, first_prompt,
  content='sessions', content_rowid='id'
);

CREATE VIRTUAL TABLE IF NOT EXISTS turns_fts USING fts5(
  summary,
  content='turns', content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS sessions_fts_ai AFTER INSERT ON sessions BEGIN
  INSERT INTO sessions_fts(rowid, summary, first_prompt)
  VALUES (new.id, COALESCE(new.summary,''), COALESCE(new.first_prompt,''));
END;

CREATE TRIGGER IF NOT EXISTS sessions_fts_au AFTER UPDATE ON sessions BEGIN
  UPDATE sessions_fts
  SET summary=COALESCE(new.summary,''), first_prompt=COALESCE(new.first_prompt,'')
  WHERE rowid=new.id;
END;

CREATE TRIGGER IF NOT EXISTS sessions_fts_ad AFTER DELETE ON sessions BEGIN
  DELETE FROM sessions_fts WHERE rowid=old.id;
END;

CREATE TRIGGER IF NOT EXISTS turns_fts_ai AFTER INSERT ON turns BEGIN
  INSERT INTO turns_fts(rowid, summary) VALUES (new.id, new.summary);
END;

CREATE TRIGGER IF NOT EXISTS turns_fts_au AFTER UPDATE ON turns BEGIN
  UPDATE turns_fts SET summary=new.summary WHERE rowid=new.id;
END;

CREATE TRIGGER IF NOT EXISTS turns_fts_ad AFTER DELETE ON turns BEGIN
  DELETE FROM turns_fts WHERE rowid=old.id;
END;
