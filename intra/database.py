import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config
from .fixtures import CUSTOMERS, GRANTS, SOURCES
from .retrieval import embed

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customer_access (
    role TEXT NOT NULL CHECK(role IN ('agent_a', 'agent_b')),
    customer_id TEXT NOT NULL REFERENCES customers(id),
    PRIMARY KEY(role, customer_id)
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    series TEXT NOT NULL,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    ticket_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK(version > 0),
    state TEXT NOT NULL CHECK(state IN ('draft', 'published', 'archived')),
    title TEXT NOT NULL,
    prompt TEXT NOT NULL,
    tags TEXT NOT NULL,
    body TEXT NOT NULL,
    reference TEXT NOT NULL,
    record_at TEXT NOT NULL,
    vector TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    published_at TEXT,
    UNIQUE(series, version),
    UNIQUE(customer_id, ticket_id, version)
);
CREATE UNIQUE INDEX IF NOT EXISTS source_live ON sources(series) WHERE state='published';
CREATE UNIQUE INDEX IF NOT EXISTS source_draft ON sources(series) WHERE state='draft';
CREATE INDEX IF NOT EXISTS customer_source ON sources(customer_id, state);
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY,
    role TEXT NOT NULL CHECK(role IN ('agent_a', 'agent_b', 'supervisor', 'it')),
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY,
    action TEXT NOT NULL,
    role TEXT NOT NULL,
    subject TEXT NOT NULL,
    at TEXT NOT NULL
);
"""

CITATION_COLUMNS = "id, title, reference, version, published_at, customer_id, ticket_id, record_at"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    db = sqlite3.connect(config.DATA / "enterprise.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def encode_source(item):
    text = " ".join([item["title"], item["prompt"], " ".join(item["tags"]), item["body"]])
    vector = embed(text)
    return json.dumps(vector) if vector else None


def initialize():
    config.DATA.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        if not config.DEMO or db.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone():
            return
        vectors = [encode_source(source) for source in SOURCES]
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone():
            return
        moment = now()
        db.executemany("INSERT INTO customers VALUES (?,?)", CUSTOMERS)
        db.executemany("INSERT INTO customer_access VALUES (?,?)", GRANTS)
        for source, vector in zip(SOURCES, vectors, strict=True):
            db.execute(
                """INSERT INTO sources(series, customer_id, ticket_id, version, state,
                   title, prompt, tags, body, reference, record_at, vector, created_at, published_at)
                   VALUES (:series,:customer_id,:ticket_id,:version,:state,:title,:prompt,:tags,
                           :body,:reference,:record_at,:vector,:created_at,:published_at)""",
                {**source, "tags": json.dumps(source["tags"], ensure_ascii=False), "vector": vector,
                 "created_at": moment, "published_at": moment if source["state"] == "published" else None},
            )
        db.execute("INSERT INTO settings VALUES ('demo_seeded', '1')")


def source_row(row, include_vector=False):
    result = dict(row)
    result["tags"] = json.loads(result["tags"])
    vector = result.pop("vector", None)
    if include_vector:
        result["vector"] = json.loads(vector) if vector else None
    return result


def customer_ids(db, role):
    return [row["customer_id"] for row in db.execute(
        "SELECT customer_id FROM customer_access WHERE role=? ORDER BY customer_id", (role,)
    )]


def readable_sources(db, role):
    rows = db.execute(
        """SELECT sources.* FROM sources
           JOIN customer_access ON customer_access.customer_id=sources.customer_id
           WHERE customer_access.role=? AND state='published' ORDER BY id""", (role,)
    )
    return [source_row(row, include_vector=True) for row in rows]
