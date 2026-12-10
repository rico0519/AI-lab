from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from . import auth, config, generation, retrieval, workflow
from .database import active_sources, connect, initialize, source_row
from .fixtures import EXAMPLES

PROMPT = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=500)]
DIST = config.ROOT / "web/dist"
STAFF = Annotated[str, Depends(auth.staff)]


class Ask(BaseModel):
    question: PROMPT


def limited(source):
    return {key: value for key, value in source.items() if key != "vector"}


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


def create_app():
    app = FastAPI(title="Intra AI知識助理 API", lifespan=lifespan)

    @app.get("/api/info")
    def info():
        return {
            "course": config.COURSE_TITLE,
            "demo": config.DEMO,
            "examples": EXAMPLES if config.DEMO else [],
            "semantic": retrieval.model() is not None,
            "generation": bool(config.OLLAMA_MODEL),
        }

    @app.get("/api/session")
    def session(request: Request):
        return {"role": auth.role_for(request), "demo": config.DEMO}

    @app.post("/api/session")
    def login(body: auth.Login, response: Response):
        return auth.start_session(body, response)

    @app.delete("/api/session")
    def logout(request: Request, response: Response):
        return auth.end_session(request, response)

    @app.get("/api/sources")
    def public_sources():
        with connect() as db:
            return [
                dict(row) for row in db.execute(
                    """SELECT id, title, reference, version, published_at FROM sources
                       WHERE state='published' ORDER BY published_at DESC, id DESC"""
                )
            ]

    @app.get("/api/sources/{source_id}")
    def public_source(source_id: int):
        with connect() as db:
            row = db.execute(
                """SELECT id, title, reference, body, version, published_at FROM sources
                   WHERE id=? AND state='published'""", (source_id,)
            ).fetchone()
        if row is None:
            raise HTTPException(404, "這份來源尚未發布，或已有更新的版本。")
        return dict(row)

    @app.post("/api/ask")
    def ask(body: Ask):
        with connect() as db:
            sources = active_sources(db)
        parts = [
            generation.render_part(question, source, enabled=True)
            for question, source in retrieval.match_parts(body.question, sources)
        ]
        if not parts:
            raise HTTPException(422, "請輸入完整問題。")
        return {"parts": parts}

    @app.post("/api/issues", status_code=201)
    def submit(body: Ask):
        return workflow.submit_issue(body.question)

    @app.get("/api/admin/workbench")
    def workbench(role: STAFF):
        with connect() as db:
            issues = [
                dict(row) for row in db.execute(
                    """SELECT i.*, s.id AS draft_id FROM issues i
                       LEFT JOIN sources s ON i.id=s.issue_id AND s.state='draft'
                       ORDER BY i.status, i.updated_at DESC LIMIT 120"""
                )
            ]
            sources = [source_row(row) for row in db.execute(
                "SELECT * FROM sources ORDER BY id DESC LIMIT 180"
            )]
        return {"role": role, "issues": issues, "sources": sources}

    @app.post("/api/admin/drafts", status_code=201)
    def create_draft(body: workflow.Draft, role: STAFF):
        return limited(workflow.create_draft(body, role))

    @app.patch("/api/admin/drafts/{source_id}")
    def edit_draft(source_id: int, body: workflow.DraftEdit, role: STAFF):
        return limited(workflow.edit_draft(source_id, body, role))

    @app.post("/api/admin/drafts/{source_id}/preview")
    def preview(source_id: int, body: Ask, role: STAFF):
        with connect() as db:
            db.execute("BEGIN")
            draft = workflow.get_source(db, source_id)
            if draft["state"] != "draft":
                raise HTTPException(409, "只能預覽尚未發布的草稿。")
            sources = active_sources(db)
        proposed = workflow.candidate_corpus(sources, draft)

        def view(corpus):
            return [generation.render_part(q, source, enabled=False)
                    for q, source in retrieval.match_parts(body.question, corpus)]

        return {"current": view(sources), "proposed": view(proposed)}

    @app.post("/api/admin/drafts/{source_id}/publish")
    def publish(source_id: int, body: workflow.Publish, role: STAFF):
        auth.teacher(role)
        return limited(workflow.publish(source_id, body.revision, role))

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
