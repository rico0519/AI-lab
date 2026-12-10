import hashlib
import os
import secrets
import time
from typing import Literal

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import config
from .database import connect

COOKIE = "intra_staff"


class Login(BaseModel):
    role: Literal["assistant", "teacher"]
    password: str = Field(default="", max_length=250)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(session, response):
    expected = os.getenv(f"INTRA_{session.role.upper()}_PASSWORD")
    if expected:
        valid = secrets.compare_digest(session.password.encode(), expected.encode())
    else:
        valid = config.DEMO and not session.password
    if not valid:
        raise HTTPException(401, "請確認登入身分和密碼。")
    token = secrets.token_urlsafe(36)
    moment = int(time.time())
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE expires < ?", (moment,))
        db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?)",
            (digest(token), session.role, moment + config.SESSION_SECONDS),
        )
    response.set_cookie(
        COOKIE, token, max_age=config.SESSION_SECONDS, httponly=True, samesite="strict",
        secure=config.SECURE_COOKIE,
    )
    return {"role": session.role}


def role_for(request):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with connect() as db:
        row = db.execute(
            "SELECT role FROM sessions WHERE digest=? AND expires>=?",
            (digest(token), int(time.time())),
        ).fetchone()
    return row["role"] if row else None


def end_session(request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        with connect() as db:
            db.execute("DELETE FROM sessions WHERE digest=?", (digest(token),))
    response.delete_cookie(COOKIE, httponly=True, samesite="strict", secure=config.SECURE_COOKIE)
    return {"role": None}


def staff(request: Request):
    role = role_for(request)
    if role is None:
        raise HTTPException(401, "請先登入助教或老師帳號。")
    return role


def teacher(role):
    if role != "teacher":
        raise HTTPException(403, "只有老師可以發布正式課程資料。")
