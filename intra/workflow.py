import json
import sqlite3
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator

from .database import active_sources, connect, encode_source, now, source_row
from .retrieval import best_source, compact, split_questions


class Draft(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    prompt: str = Field(min_length=2, max_length=250)
    body: str = Field(min_length=5, max_length=3000)
    reference: str = Field(min_length=2, max_length=160)
    tags: list[str] = Field(min_length=1, max_length=12)
    issue_id: int | None = Field(default=None, ge=1)
    source_id: int | None = Field(default=None, ge=1)

    @field_validator("title", "prompt", "body", "reference", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("tags")
    @classmethod
    def valid_tags(cls, tags):
        cleaned = list(dict.fromkeys(tag.strip() for tag in tags if compact(tag)))
        if not cleaned or any(len(tag) > 35 for tag in cleaned):
            raise ValueError("至少一個搜尋詞，每個最多 35 字。")
        return cleaned


class DraftEdit(Draft):
    revision: int = Field(ge=1)


class Publish(BaseModel):
    revision: int = Field(ge=1)


def get_source(db, source_id):
    result = db.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
    if not result:
        raise HTTPException(404, "找不到這份課程資料。")
    return source_row(result, include_vector=True)


def draft_values(payload):
    encoded = encode_source(payload.model_dump())
    return (
        payload.title, payload.prompt, json.dumps(payload.tags, ensure_ascii=False),
        payload.body, payload.reference, json.dumps(encoded) if encoded else None,
    )


def submit_issue(question):
    parts = split_questions(question)
    if len(parts) != 1:
        raise HTTPException(422, "請從查詢結果選一題送助教確認。")
    question = parts[0]
    normalized = compact(question)
    if not normalized:
        raise HTTPException(422, "請輸入要確認的問題。")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if best_source(question, active_sources(db)):
            raise HTTPException(409, "這題已有可搜尋的正式資料。請重新查詢。")
        at = now()
        row = db.execute(
            """INSERT INTO issues(question, normalized, created_at, updated_at) VALUES (?, ?, ?, ?)
               ON CONFLICT(normalized) DO UPDATE SET count=count+1, updated_at=excluded.updated_at,
               status='open' RETURNING id, question, count, status""",
            (question, normalized, at, at),
        ).fetchone()
        return dict(row)


def create_draft(payload, role):
    values = draft_values(payload)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if payload.source_id:
            base = get_source(db, payload.source_id)
            if base["state"] != "published":
                raise HTTPException(409, "請從生效中的版本建立新版。")
            series, version = base["series"], base["version"] + 1
        else:
            series, version = uuid4().hex, 1
        if payload.issue_id:
            issue = db.execute("SELECT status FROM issues WHERE id=?", (payload.issue_id,)).fetchone()
            if issue is None or issue["status"] != "open":
                raise HTTPException(409, "找不到尚待處理的問題。")
        at = now()
        try:
            record = db.execute(
                """INSERT INTO sources(series, version, state, title, prompt, tags, body, reference,
                   vector, issue_id, created_at) VALUES (?,?,'draft',?,?,?,?,?,?,?,?) RETURNING id""",
                (series, version, *values, payload.issue_id, at),
            ).fetchone()
        except sqlite3.IntegrityError as error:
            raise HTTPException(409, "已經有一份草稿，請在待發布清單中編輯。") from error
        db.execute("INSERT INTO audit(action, role, source_id, at) VALUES ('drafted',?,?,?)",
                   (role, record["id"], at))
        return get_source(db, record["id"])


def edit_draft(source_id, payload, role):
    values = draft_values(payload)
    with connect() as db:
        changed = db.execute(
            """UPDATE sources SET title=?, prompt=?, tags=?, body=?, reference=?, vector=?,
               revision=revision+1 WHERE id=? AND state='draft' AND revision=?""",
            (*values, source_id, payload.revision),
        )
        if changed.rowcount != 1:
            raise HTTPException(409, "草稿已更新或發布，請重新整理。")
        db.execute("INSERT INTO audit(action, role, source_id, at) VALUES ('edited',?,?,?)",
                   (role, source_id, now()))
        return get_source(db, source_id)


def candidate_corpus(sources, draft):
    return [source for source in sources if source["series"] != draft["series"]] + [draft]


def publish(source_id, revision, role):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        draft = get_source(db, source_id)
        if draft["state"] != "draft" or draft["revision"] != revision:
            raise HTTPException(409, "草稿已更新或發布，請重新整理。")
        current = db.execute(
            "SELECT version FROM sources WHERE series=? AND state='published'", (draft["series"],)
        ).fetchone()
        if (current["version"] if current else 0) != draft["version"] - 1:
            raise HTTPException(409, "來源已有較新的版本。")
        if draft["issue_id"]:
            issue = db.execute(
                "SELECT question FROM issues WHERE id=?", (draft["issue_id"],)
            ).fetchone()
            match = best_source(issue["question"], candidate_corpus(active_sources(db), draft))
            if match is None or match["id"] != source_id:
                raise HTTPException(409, "待答問題還無法查到這份草稿。請調整適用問題或搜尋詞，再請老師確認。")
        db.execute("UPDATE sources SET state='archived' WHERE series=? AND state='published'",
                   (draft["series"],))
        at = now()
        db.execute("UPDATE sources SET state='published', published_at=? WHERE id=?", (at, source_id))
        if draft["issue_id"]:
            db.execute("UPDATE issues SET status='resolved', updated_at=? WHERE id=?", (at, draft["issue_id"]))
        db.execute("INSERT INTO audit(action, role, source_id, at) VALUES ('published',?,?,?)",
                   (role, source_id, at))
        return get_source(db, source_id)
