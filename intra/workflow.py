import json
import sqlite3
from typing import Annotated

from fastapi import HTTPException
from pydantic import BaseModel, Field, NaiveDatetime, StringConstraints, field_validator

from .database import connect, encode_source, now, source_row
from .retrieval import compact

CustomerId = Annotated[str, StringConstraints(pattern=r"^C-[0-9]{3}$")]


class Access(BaseModel):
    customer_ids: list[CustomerId] = Field(max_length=32)


class Draft(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    prompt: str = Field(min_length=2, max_length=250)
    body: str = Field(min_length=5, max_length=3000)
    reference: str = Field(min_length=2, max_length=160)
    tags: list[str] = Field(min_length=1, max_length=12)
    record_at: NaiveDatetime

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


class NewDraft(Draft):
    source_id: int = Field(ge=1)


class DraftEdit(Draft):
    revision: int = Field(ge=1)


class Publish(BaseModel):
    revision: int = Field(ge=1)


def get_source(db, source_id, include_vector=False):
    result = db.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
    if not result:
        raise HTTPException(404, "找不到這筆工單紀錄。")
    return source_row(result, include_vector=include_vector)


def draft_values(payload):
    return (
        payload.title, payload.prompt, json.dumps(payload.tags, ensure_ascii=False),
        payload.body, payload.reference, payload.record_at.isoformat(timespec="minutes"),
        encode_source(payload.model_dump()),
    )


def active_record(db, series):
    return db.execute(
        "SELECT version, record_at FROM sources WHERE series=? AND state='published'", (series,)
    ).fetchone()


def record_is_newer(record_at, active):
    if active is None or record_at <= active["record_at"]:
        raise HTTPException(409, "草稿紀錄時間要晚於目前生效的紀錄時間。")


def record_event(db, action, role, subject):
    db.execute("INSERT INTO audit(action, role, subject, at) VALUES (?, ?, ?, ?)",
               (action, role, str(subject), now()))


def create_draft(payload, role):
    values = draft_values(payload)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        base = get_source(db, payload.source_id)
        if base["state"] != "published":
            raise HTTPException(409, "請從生效中的工單紀錄建立新版。")
        record_is_newer(values[5], base)
        try:
            row = db.execute(
                """INSERT INTO sources(series,customer_id,ticket_id,version,state,title,prompt,
                   tags,body,reference,record_at,vector,created_at)
                   VALUES (?,?,?,?,'draft',?,?,?,?,?,?,?,?) RETURNING id""",
                (base["series"], base["customer_id"], base["ticket_id"], base["version"] + 1,
                 *values, now()),
            ).fetchone()
        except sqlite3.IntegrityError as error:
            raise HTTPException(409, "這張工單已有待發布草稿。請開啟並編輯該草稿。") from error
        record_event(db, "drafted", role, row["id"])
        return get_source(db, row["id"])


def edit_draft(source_id, payload, role):
    values = draft_values(payload)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = get_source(db, source_id)
        if existing["state"] != "draft" or existing["revision"] != payload.revision:
            raise HTTPException(409, "草稿已更新或發布，請重新整理。")
        record_is_newer(values[5], active_record(db, existing["series"]))
        db.execute(
            """UPDATE sources SET title=?, prompt=?, tags=?, body=?, reference=?, record_at=?,
               vector=?, revision=revision+1 WHERE id=?""", (*values, source_id)
        )
        record_event(db, "edited", role, source_id)
        return get_source(db, source_id)


def publish(source_id, revision, role):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        draft = get_source(db, source_id)
        if draft["state"] != "draft" or draft["revision"] != revision:
            raise HTTPException(409, "草稿已更新或發布，請重新整理。")
        active = active_record(db, draft["series"])
        record_is_newer(draft["record_at"], active)
        if active["version"] != draft["version"] - 1:
            raise HTTPException(409, "工單已有較新的版本。")
        db.execute("UPDATE sources SET state='archived' WHERE series=? AND state='published'",
                   (draft["series"],))
        db.execute("UPDATE sources SET state='published', published_at=? WHERE id=?", (now(), source_id))
        record_event(db, "published", role, source_id)
        return get_source(db, source_id)


def update_access(agent, changes, actor):
    selected = sorted(set(changes))
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        available = {row["id"] for row in db.execute("SELECT id FROM customers")}
        if not set(selected).issubset(available):
            raise HTTPException(422, "名單內有不存在的客戶群組。")
        db.execute("DELETE FROM customer_access WHERE role=?", (agent,))
        db.executemany("INSERT INTO customer_access VALUES (?,?)",
                       [(agent, customer) for customer in selected])
        record_event(db, "access_updated", actor, json.dumps({"role": agent, "customer_ids": selected}))
    return {"role": agent, "customer_ids": selected}
