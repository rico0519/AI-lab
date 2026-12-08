import json
import secrets
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread
from typing import Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from typing_extensions import Annotated

from . import config, jobs
from .answers import grounded_answer
from .database import connect, initialize, lecture_dir
from .media import asr_ready
from .search import Document, encode, rank, semantic_ready

TEXT = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
DIST = config.ROOT / "frontend/dist"
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}


class SearchRequest(BaseModel):
    query: TEXT = Field(max_length=250)
    course_id: str = config.DEMO_COURSE
    mode: Literal["keyword", "semantic", "hybrid"] = "keyword"
    answer: bool = False
    limit: int = Field(default=5, ge=1, le=10)


class EditRequest(BaseModel):
    text: TEXT = Field(max_length=4000)
    revision: int = Field(ge=1)


class CourseRequest(BaseModel):
    title: TEXT = Field(max_length=100)


class PublishRequest(BaseModel):
    published: bool


def require_admin(request: Request):
    if config.ADMIN_KEY:
        supplied = request.headers.get("authorization", "").removeprefix("Bearer ")
        if secrets.compare_digest(supplied.encode(), config.ADMIN_KEY.encode()):
            return
        raise HTTPException(401, "請輸入管理金鑰。")
    hostname = request.client.host if request.client else ""
    if hostname in LOCAL_HOSTS and request.url.hostname in LOCAL_HOSTS:
        return
    raise HTTPException(403, "管理介面僅開放本機。透過區域網路使用時請設定管理金鑰。")


def lecture_or_404(db, lecture_id, public=False):
    row = db.execute("SELECT * FROM lectures WHERE id=?", (lecture_id,)).fetchone()
    if row is None or (public and (not row["published"] or row["status"] != "ready")):
        raise HTTPException(404, "找不到可用的錄音。")
    return row


def media_response(lecture_id):
    path = lecture_dir(lecture_id) / "audio.mp3"
    if not path.is_file():
        raise HTTPException(404, "找不到音訊檔案。")
    return FileResponse(path, media_type="audio/mpeg", headers={"Cache-Control": "private, no-cache"})


def serialize_hit(hit):
    doc = hit["document"]
    return {
        "id": doc.id,
        "lecture_id": doc.lecture_id,
        "lecture_title": doc.lecture_title,
        "start_ms": doc.start_ms,
        "end_ms": doc.end_ms,
        "text": doc.text,
        "score": round(hit["score"], 6),
        "keyword_score": hit["keyword"],
        "semantic_score": hit["semantic"],
    }


def create_app(start_worker=True):
    @asynccontextmanager
    async def lifespan(app):
        initialize()
        stop = Event()
        worker = None
        if start_worker:
            jobs.recover()
            worker = Thread(target=jobs.run, args=(stop,), daemon=True)
            worker.start()
        try:
            yield
        finally:
            stop.set()
            if worker:
                worker.join(timeout=2)

    app = FastAPI(title="回聲課堂 API", lifespan=lifespan)
    admin = [Depends(require_admin)]

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "whisper": asr_ready(),
            "semantic": semantic_ready(),
            "ollama_configured": bool(config.OLLAMA_MODEL),
            "admin_key_required": bool(config.ADMIN_KEY),
        }

    @app.get("/api/courses")
    def courses():
        with connect() as db:
            return [dict(item) for item in db.execute(
                """SELECT c.id, c.title, COUNT(l.id) AS recording_count FROM courses c
                   LEFT JOIN lectures l ON l.course_id=c.id AND l.published=1 AND l.status='ready'
                   GROUP BY c.id ORDER BY c.title"""
            )]

    @app.get("/api/lectures")
    def lectures(course_id: str = config.DEMO_COURSE):
        with connect() as db:
            return [dict(item) for item in db.execute(
                """SELECT id, title, duration_ms, created_at FROM lectures
                   WHERE course_id=? AND status='ready' AND published=1 ORDER BY created_at DESC, id""",
                (course_id,),
            )]

    @app.get("/api/lectures/{lecture_id}/segments")
    def public_segments(lecture_id: str):
        with connect() as db:
            lecture_or_404(db, lecture_id, public=True)
            return [dict(item) for item in db.execute(
                """SELECT id, start_ms, end_ms, text FROM segments
                   WHERE lecture_id=? ORDER BY position""",
                (lecture_id,),
            )]

    @app.get("/api/lectures/{lecture_id}/audio")
    def audio(lecture_id: str):
        with connect() as db:
            lecture_or_404(db, lecture_id, public=True)
        return media_response(lecture_id)

    @app.post("/api/search")
    def search(body: SearchRequest):
        with connect() as db:
            documents = [
                Document(
                    item["id"], item["lecture_id"], item["title"], item["start_ms"],
                    item["end_ms"], item["text"], json.loads(item["embedding"]) if item["embedding"] else None,
                )
                for item in db.execute(
                    """SELECT s.*, l.title FROM segments s JOIN lectures l ON s.lecture_id=l.id
                       WHERE l.course_id=? AND l.status='ready' AND l.published=1
                       ORDER BY l.id, s.position""",
                    (body.course_id,),
                )
            ]
        semantic_available = body.mode != "keyword" and semantic_ready()
        if body.mode == "semantic" and not semantic_available:
            raise HTTPException(503, "語意模型尚未安裝，可以先用關鍵字搜尋。")
        active_mode = "keyword" if body.mode == "hybrid" and not semantic_available else body.mode
        hits = rank(body.query, documents, active_mode, body.limit)
        answer = grounded_answer(body.query, hits) if body.answer else None
        return {
            "mode": active_mode,
            "results": [serialize_hit(hit) for hit in hits],
            "answer": answer,
            "answer_unavailable": bool(body.answer and answer is None),
        }

    @app.post("/api/admin/courses", dependencies=admin, status_code=201)
    def create_course(body: CourseRequest):
        course_id = uuid4().hex
        with connect() as db:
            db.execute("INSERT INTO courses(id, title) VALUES (?, ?)", (course_id, body.title))
        return {"id": course_id, "title": body.title}

    @app.get("/api/admin/lectures", dependencies=admin)
    def admin_lectures():
        with connect() as db:
            return [dict(item) for item in db.execute(
                """SELECT l.*, c.title AS course_title, COUNT(s.id) AS segment_count
                   FROM lectures l JOIN courses c ON l.course_id=c.id
                   LEFT JOIN segments s ON s.lecture_id=l.id GROUP BY l.id
                   ORDER BY l.created_at DESC, l.id"""
            )]

    @app.post("/api/admin/lectures", dependencies=admin, status_code=202)
    def upload(
        title: Annotated[str, Form(min_length=1, max_length=120)],
        course_id: Annotated[str, Form()],
        language: Annotated[Literal["zh", "en", "auto"], Form()],
        audio: Annotated[UploadFile, File()],
    ):
        title = title.strip()
        if not title:
            raise HTTPException(422, "請填寫錄音名稱。")
        filename = Path((audio.filename or "").replace("\\", "/")).name
        if Path(filename).suffix.lower() not in config.AUDIO_EXTENSIONS:
            raise HTTPException(415, "請上傳支援的音訊格式。")
        with connect() as db:
            if db.execute("SELECT 1 FROM courses WHERE id=?", (course_id,)).fetchone() is None:
                raise HTTPException(404, "找不到這門課。")
        lecture_id = uuid4().hex
        folder = lecture_dir(lecture_id)
        folder.mkdir()
        try:
            size = 0
            with (folder / "source").open("wb") as target:
                while block := audio.file.read(1024 * 1024):
                    size += len(block)
                    if size > config.MAX_UPLOAD:
                        raise HTTPException(413, "檔案超過 200 MB。")
                    target.write(block)
            if not size:
                raise HTTPException(422, "音檔是空的。")
            with connect() as db:
                db.execute(
                    """INSERT INTO lectures(id, course_id, title, language, source_name)
                       VALUES (?, ?, ?, ?, ?)""",
                    (lecture_id, course_id, title, language, filename[:255]),
                )
        except Exception:
            shutil.rmtree(folder)
            raise
        return {"id": lecture_id, "status": "queued"}

    @app.get("/api/admin/lectures/{lecture_id}/audio", dependencies=admin)
    def admin_audio(lecture_id: str):
        with connect() as db:
            row = lecture_or_404(db, lecture_id)
            if row["status"] != "ready":
                raise HTTPException(409, "錄音尚未處理完成。")
        return media_response(lecture_id)

    @app.get("/api/admin/lectures/{lecture_id}/segments", dependencies=admin)
    def admin_segments(lecture_id: str):
        with connect() as db:
            lecture_or_404(db, lecture_id)
            return [dict(item) for item in db.execute(
                """SELECT id, start_ms, end_ms, text, original, revision FROM segments
                   WHERE lecture_id=? ORDER BY position""",
                (lecture_id,),
            )]

    @app.get("/api/admin/lectures/{lecture_id}/edits", dependencies=admin)
    def revisions(lecture_id: str):
        with connect() as db:
            lecture_or_404(db, lecture_id)
            return [dict(item) for item in db.execute(
                """SELECT e.id, e.segment_id, e.revision, e.old_text, e.new_text, e.created_at
                   FROM edits e JOIN segments s ON s.id=e.segment_id
                   WHERE s.lecture_id=? ORDER BY e.id DESC LIMIT 50""",
                (lecture_id,),
            )]

    @app.patch("/api/admin/segments/{segment_id}", dependencies=admin)
    def edit_segment(segment_id: str, body: EditRequest):
        with connect() as db:
            current = db.execute(
                "SELECT text, revision FROM segments WHERE id=?", (segment_id,)
            ).fetchone()
        if current is None:
            raise HTTPException(404, "找不到這個段落。")
        if current["revision"] != body.revision:
            raise HTTPException(409, "這段逐字稿已有更新，請載入最新版本。")
        if current["text"] == body.text:
            return {"id": segment_id, "revision": current["revision"], "text": body.text}
        vector = encode(body.text)
        with connect() as db:
            changed = db.execute(
                """UPDATE segments SET text=?, embedding=?, revision=revision+1
                   WHERE id=? AND revision=?""",
                (body.text, json.dumps(vector) if vector else None, segment_id, body.revision),
            )
            if changed.rowcount != 1:
                raise HTTPException(409, "這段逐字稿已有更新，請載入最新版本。")
            db.execute(
                "INSERT INTO edits(segment_id, revision, old_text, new_text) VALUES (?, ?, ?, ?)",
                (segment_id, body.revision + 1, current["text"], body.text),
            )
        return {"id": segment_id, "revision": body.revision + 1, "text": body.text}

    @app.patch("/api/admin/lectures/{lecture_id}/publication", dependencies=admin)
    def publication(lecture_id: str, body: PublishRequest):
        with connect() as db:
            row = lecture_or_404(db, lecture_id)
            if row["status"] != "ready":
                raise HTTPException(409, "轉錄完成後才能發布。")
            db.execute("UPDATE lectures SET published=? WHERE id=?", (body.published, lecture_id))
        return {"id": lecture_id, "published": body.published}

    @app.post("/api/admin/lectures/{lecture_id}/retry", dependencies=admin, status_code=202)
    def retry(lecture_id: str):
        with connect() as db:
            row = lecture_or_404(db, lecture_id)
            if row["status"] != "failed":
                raise HTTPException(409, "僅可重試處理失敗的錄音。")
            changed = db.execute(
                """UPDATE lectures SET status='queued', progress=0, error=NULL
                   WHERE id=? AND status='failed'""",
                (lecture_id,),
            )
            if changed.rowcount != 1:
                raise HTTPException(409, "此錄音已經重新排入佇列。")
        return {"id": lecture_id, "status": "queued"}

    if (DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    @app.get("/admin", include_in_schema=False)
    def frontend():
        index = DIST / "index.html"
        if index.is_file():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return HTMLResponse("前端尚未建置，請依 README 執行 npm ci 與 npm run build。", 503)

    return app


app = create_app()
