import sqlite3
import tempfile
from pathlib import Path


def test_schema_idempotent():
    schema = (Path(__file__).parent.parent / "bin" / "lib" / "schema.sql").read_text()
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    conn = sqlite3.connect(path)
    conn.executescript(schema)
    # Apply twice — should not error
    conn.executescript(schema)
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    names = {r[0] for r in rows}
    assert {"projects", "sessions", "turns", "prompts"} <= names
    # FTS round-trip
    conn.execute("INSERT INTO projects(cwd, repo_name, first_seen, last_seen) VALUES('/tmp/x', 'x', '2026-01-01', '2026-01-01')")
    conn.execute(
        "INSERT INTO sessions(agent, source_id, project_id, summary, first_prompt, started_at) "
        "VALUES('claude', 's1', 1, 'hello kwork', 'first prompt', '2026-01-01')"
    )
    conn.commit()
    rows = conn.execute("SELECT rowid FROM sessions_fts WHERE sessions_fts MATCH 'kwork'").fetchall()
    assert rows
    conn.close()
