CREATE TABLE IF NOT EXISTS agent_runs (
    run_id TEXT PRIMARY KEY,
    scenario TEXT NOT NULL,
    status TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    token_count INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tool_calls (
    call_id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    outcome TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    FOREIGN KEY (run_id) REFERENCES agent_runs(run_id)
);

INSERT OR IGNORE INTO agent_runs VALUES
    ('demo-run-001', 'web-research', 'success', 12460, 3460, '2026-07-29T09:00:00Z'),
    ('demo-run-002', 'incident-analysis', 'error', 9800, 2190, '2026-07-29T10:00:00Z'),
    ('demo-run-003', 'report-generation', 'success', 15120, 4210, '2026-07-29T11:00:00Z');

INSERT OR IGNORE INTO tool_calls VALUES
    (1, 'demo-run-001', 'web_search', 'success', 2150),
    (2, 'demo-run-001', 'fetch_url', 'success', 3120),
    (3, 'demo-run-002', 'bash', 'error', 420),
    (4, 'demo-run-003', 'write_file', 'success', 180);
