from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from . import auth, config, query, retrieval, workflow
from .database import CITATION_COLUMNS, connect, customer_ids, initialize, readable_sources, source_row
from .fixtures import EXAMPLES

PROMPT = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=500)]
DIST = config.ROOT / "web/dist"
AGENT = Annotated[str, Depends(auth.agent)]
STAFF = Annotated[str, Depends(auth.staff)]
SUPERVISOR = Annotated[str, Depends(auth.supervisor)]
IT = Annotated[str, Depends(auth.it)]


class Ask(BaseModel):
    question: PROMPT


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


def create_app():
    app = FastAPI(title=config.APP_NAME + " API", lifespan=lifespan)

    @app.get("/api/info")
    def info():
        return {
            "name": config.APP_NAME,
            "demo": config.DEMO,
            "examples": EXAMPLES if config.DEMO else [],
            "semantic": retrieval.model() is not None,
            "generation": bool(config.OLLAMA_MODEL),
        }

    @app.get("/api/session")
    def session(request: Request):
        return auth.session_data(auth.role_for(request))

    @app.post("/api/session")
    def login(body: auth.Login, request: Request, response: Response):
        return auth.start_session(body, request, response)

    @app.delete("/api/session")
    def logout(request: Request, response: Response):
        return auth.end_session(request, response)

    @app.get("/api/sources")
    def public_sources(role: AGENT):
        with connect() as db:
            rows = db.execute(
                f"""SELECT {CITATION_COLUMNS} FROM sources
                    WHERE state='published' AND customer_id IN (
                        SELECT customer_id FROM customer_access WHERE role=?
                    ) ORDER BY record_at DESC, id DESC""", (role,)
            )
            return [dict(row) for row in rows]

    @app.get("/api/sources/{source_id}")
    def public_source(source_id: int, role: AGENT):
        with connect() as db:
            row = db.execute(
                f"""SELECT {CITATION_COLUMNS}, body FROM sources
                    WHERE id=? AND state='published' AND customer_id IN (
                        SELECT customer_id FROM customer_access WHERE role=?
                    )""", (source_id, role)
            ).fetchone()
        if row is None:
            raise HTTPException(404, "這個帳號的查閱範圍內沒有這筆生效紀錄。")
        return dict(row)

    @app.post("/api/ask")
    def ask(body: Ask, role: AGENT):
        with connect() as db:
            db.execute("BEGIN")
            scope = set(customer_ids(db, role))
            sources = readable_sources(db, role)
        parts = query.evaluate(body.question, scope, sources, enabled=True)
        if not parts:
            raise HTTPException(422, "請輸入完整問題。")
        return {"parts": parts}

    @app.get("/api/admin/workbench")
    def workbench(role: STAFF):
        with connect() as db:
            db.execute("BEGIN")
            customers = [dict(row) for row in db.execute("SELECT id, label FROM customers ORDER BY id")]
            sources = []
            grants = []
            if role == "supervisor":
                sources = [source_row(row) for row in db.execute("SELECT * FROM sources ORDER BY id DESC")]
            else:
                grants = [{"role": agent, "customer_ids": customer_ids(db, agent)} for agent in auth.AGENTS]
        return {"role": role, "customers": customers, "sources": sources, "grants": grants}

    @app.put("/api/admin/access/{agent_role}")
    def access(agent_role: Literal["agent_a", "agent_b"], body: workflow.Access, role: IT):
        return workflow.update_access(agent_role, body.customer_ids, role)

    @app.post("/api/admin/drafts", status_code=201)
    def create_draft(body: workflow.NewDraft, role: SUPERVISOR):
        return workflow.create_draft(body, role)

    @app.patch("/api/admin/drafts/{source_id}")
    def edit_draft(source_id: int, body: workflow.DraftEdit, role: SUPERVISOR):
        return workflow.edit_draft(source_id, body, role)

    @app.post("/api/admin/drafts/{source_id}/preview")
    def preview(source_id: int, body: Ask, role: SUPERVISOR):
        with connect() as db:
            db.execute("BEGIN")
            draft = workflow.get_source(db, source_id, include_vector=True)
            if draft["state"] != "draft":
                raise HTTPException(409, "只能預覽未發布草稿。")
            scope = {draft["customer_id"]}
            current = [source_row(row, include_vector=True) for row in db.execute(
                "SELECT * FROM sources WHERE state='published' AND customer_id=? ORDER BY id",
                (draft["customer_id"],),
            )]
        proposed = [source for source in current if source["series"] != draft["series"]] + [draft]
        return {
            "current": query.evaluate(body.question, scope, current, enabled=False),
            "proposed": query.evaluate(body.question, scope, proposed, enabled=False),
        }

    @app.post("/api/admin/drafts/{source_id}/publish")
    def publish(source_id: int, body: workflow.Publish, role: SUPERVISOR):
        return workflow.publish(source_id, body.revision, role)

    @app.middleware("http")
    async def prevent_api_caching(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    if (DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    @app.get("/admin", include_in_schema=False)
    def serve_app():
        index = DIST / "index.html"
        if not index.is_file():
            return HTMLResponse("請先依 README 建置網站。", status_code=503)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
