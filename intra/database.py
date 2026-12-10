import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config
from .fixtures import SOURCES
from .retrieval import embed

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS issues (
    id INTEGER PRIMARY KEY,
    question TEXT NOT NULL,
    normalized TEXT NOT NULL UNIQUE,
    count INTEGER NOT NULL DEFAULT 1 CHECK(count >= 1),
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open', 'resolved')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    series TEXT NOT NULL,
    version INTEGER NOT NULL CHECK(version > 0),
    state TEXT NOT NULL CHECK(state IN ('draft', 'published', 'archived')),
    title TEXT NOT NULL,
    prompt TEXT NOT NULL,
    tags TEXT NOT NULL,
    body TEXT NOT NULL,
    reference TEXT NOT NULL,
    vector TEXT,
    issue_id INTEGER REFERENCES issues(id),
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    published_at TEXT,
    UNIQUE(series, version)
);
CREATE UNIQUE INDEX IF NOT EXISTS source_live ON sources(series) WHERE state='published';
CREATE UNIQUE INDEX IF NOT EXISTS source_draft ON sources(series) WHERE state='draft';
CREATE UNIQUE INDEX IF NOT EXISTS issue_draft ON sources(issue_id) WHERE state='draft' AND issue_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY,
    role TEXT NOT NULL CHECK(role IN ('assistant', 'teacher')),
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY,
    action TEXT NOT NULL,
    role TEXT NOT NULL,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    at TEXT NOT NULL
);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    db = sqlite3.connect(config.DATA / "intra.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def encode_source(item):
    return embed(" ".join([item["title"], item["prompt"], " ".join(item["tags"]), item["body"]]))


def initialize():
    config.DATA.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        if not config.DEMO or db.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone():
            return
        encoded = [(item, encode_source(item)) for item in SOURCES]
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone():
            return
        at = now()
        for item, vec in encoded:
            db.execute(
                """INSERT INTO sources(series, version, state, title, prompt, tags, body,
                   reference, vector, created_at, published_at)
                   VALUES (?,1,'published',?,?,?,?,?,?,?,?)""",
                (item["series"], item["title"], item["prompt"], json.dumps(item["tags"], ensure_ascii=False),
                 item["body"], item["reference"], json.dumps(vec) if vec else None, at, at),
            )
        db.execute("INSERT INTO settings VALUES ('demo_seeded', '1')")


def source_row(row, include_vector=False):
    result = dict(row)
    result["tags"] = json.loads(result["tags"])
    vector = result.pop("vector", None)
    if include_vector:
        result["vector"] = json.loads(vector) if vector else None
    return result


def active_sources(db):
    return [
        source_row(row, include_vector=True)
        for row in db.execute("SELECT * FROM sources WHERE state='published' ORDER BY id")
    ]
