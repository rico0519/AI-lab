import json
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lectures (
    id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL REFERENCES courses(id),
    title TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('zh', 'en', 'auto')),
    source_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK(status IN ('queued', 'processing', 'ready', 'failed')),
    progress INTEGER NOT NULL DEFAULT 0 CHECK(progress BETWEEN 0 AND 100),
    duration_ms INTEGER NOT NULL DEFAULT 0 CHECK(duration_ms >= 0),
    processing_ms INTEGER NOT NULL DEFAULT 0 CHECK(processing_ms >= 0),
    published INTEGER NOT NULL DEFAULT 0 CHECK(published IN (0, 1)),
    error TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE IF NOT EXISTS segments (
    id TEXT PRIMARY KEY,
    lecture_id TEXT NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    start_ms INTEGER NOT NULL CHECK(start_ms >= 0),
    end_ms INTEGER NOT NULL CHECK(end_ms > start_ms),
    original TEXT NOT NULL,
    text TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    embedding TEXT,
    UNIQUE(lecture_id, position)
);
CREATE TABLE IF NOT EXISTS edits (
    id INTEGER PRIMARY KEY,
    segment_id TEXT NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    old_text TEXT NOT NULL,
    new_text TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS lectures_scope ON lectures(course_id, published, status);
"""


@contextmanager
def connect():
    db = sqlite3.connect(config.DATA / "listenlab.sqlite3", timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    config.DATA.mkdir(parents=True, exist_ok=True)
    (config.DATA / "media").mkdir(exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        db.execute(
            "INSERT OR IGNORE INTO courses(id, title) VALUES (?, ?)",
            (config.DEMO_COURSE, "神經網路與應用"),
        )


def lecture_dir(lecture_id):
    return config.DATA / "media" / lecture_id


def insert_segments(db, lecture_id, entries):
    rows = [
        (
            f"{lecture_id}:{position:04d}",
            lecture_id,
            position,
            start_ms,
            end_ms,
            text,
            text,
            json.dumps(vector, separators=(",", ":")) if vector else None,
        )
        for position, (start_ms, end_ms, text, vector) in enumerate(entries, start=1)
    ]
    db.executemany(
        """INSERT INTO segments(id, lecture_id, position, start_ms, end_ms, original, text, embedding)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
