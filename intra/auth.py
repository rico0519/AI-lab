import hashlib
import os
import secrets
import time
from typing import Literal

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import config
from .database import connect, customer_ids

AGENTS = ("agent_a", "agent_b")
STAFF = ("supervisor", "it")
Role = Literal["agent_a", "agent_b", "supervisor", "it"]
COOKIE = "intra_enterprise_session"


class Login(BaseModel):
    role: Role
    password: str = Field(default="", max_length=250)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def session_data(role):
    with connect() as db:
        scope = customer_ids(db, role) if role in AGENTS else []
    return {"role": role, "demo": config.DEMO, "customer_ids": scope}


def session_cookie(response, token=None):
    colab = config.DEMO and config.COLAB_EMBED
    attributes = {"httponly": True, "secure": config.SECURE_COOKIE or colab,
                  "samesite": "none" if colab else "strict"}
    if token is None:
        response.delete_cookie(COOKIE, **attributes)
    else:
        response.set_cookie(COOKIE, token, max_age=config.SESSION_SECONDS, **attributes)
    if colab:
        # Chromium stores the demo cookie in the Colab notebook's partition.
        # Append it here for runtimes whose Python cookie library predates CHIPS.
        header, value = response.raw_headers[-1]
        response.raw_headers[-1] = (header, value + b"; Partitioned")


def start_session(login, request, response):
    expected = os.getenv(f"INTRA_{login.role.upper()}_PASSWORD")
    valid = (secrets.compare_digest(login.password.encode(), expected.encode())
             if expected else config.DEMO and not login.password)
    if not valid:
        raise HTTPException(401, "請確認登入身分和密碼。")
    token = secrets.token_urlsafe(36)
    moment = int(time.time())
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE expires < ?", (moment,))
        if previous := request.cookies.get(COOKIE):
            db.execute("DELETE FROM sessions WHERE digest=?", (digest(previous),))
        db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                   (digest(token), login.role, moment + config.SESSION_SECONDS))
    session_cookie(response, token)
    return session_data(login.role)


def role_for(request):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with connect() as db:
        row = db.execute("SELECT role FROM sessions WHERE digest=? AND expires>=?",
                         (digest(token), int(time.time()))).fetchone()
    return row["role"] if row else None


def end_session(request, response):
    if token := request.cookies.get(COOKIE):
        with connect() as db:
            db.execute("DELETE FROM sessions WHERE digest=?", (digest(token),))
    session_cookie(response)
    return session_data(None)


def require_role(request, allowed):
    role = role_for(request)
    if role is None:
        raise HTTPException(401, "請先登入。")
    if role not in allowed:
        raise HTTPException(403, "目前的身分沒有此項權限。")
    return role


def agent(request: Request):
    return require_role(request, AGENTS)


def staff(request: Request):
    return require_role(request, STAFF)


def supervisor(request: Request):
    return require_role(request, ("supervisor",))


def it(request: Request):
    return require_role(request, ("it",))
