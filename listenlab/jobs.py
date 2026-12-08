import logging
import time
from threading import Event

from .database import connect, insert_segments, lecture_dir
from .media import prepare_audio, transcribe
from .search import encode

LOG = logging.getLogger(__name__)


def claim():
    with connect() as db:
        return db.execute(
            """UPDATE lectures SET status='processing', progress=3
               WHERE id=(SELECT id FROM lectures WHERE status='queued' ORDER BY created_at, id LIMIT 1)
               RETURNING id, language"""
        ).fetchone()


def process(job):
    lecture_id = job["id"]
    folder = lecture_dir(lecture_id)
    start_time = time.monotonic()

    def set_progress(percent):
        with connect() as db:
            db.execute("UPDATE lectures SET progress=? WHERE id=?", (percent, lecture_id))

    try:
        samples, duration_ms = prepare_audio(folder / "source", folder)
        set_progress(15)
        transcription = transcribe(samples, job["language"], set_progress)
        indexed = [(start, end, text, encode(text)) for start, end, text in transcription]
        with connect() as db:
            db.execute("DELETE FROM segments WHERE lecture_id=?", (lecture_id,))
            insert_segments(db, lecture_id, indexed)
            db.execute(
                """UPDATE lectures SET status='ready', progress=100, duration_ms=?, processing_ms=?,
                   error=NULL WHERE id=?""",
                (duration_ms, round((time.monotonic() - start_time) * 1000), lecture_id),
            )
    except Exception as error:
        LOG.exception("Processing failed for %s", lecture_id)
        reason = str(error) if isinstance(error, ValueError) else "轉錄處理失敗，請檢查後端紀錄。"
        with connect() as db:
            db.execute(
                "UPDATE lectures SET status='failed', error=? WHERE id=?",
                (reason, lecture_id),
            )
    finally:
        (folder / "working.wav").unlink(missing_ok=True)
        (folder / "working.mp3").unlink(missing_ok=True)


def recover():
    with connect() as db:
        db.execute("UPDATE lectures SET status='queued', progress=0 WHERE status='processing'")


def run(stop: Event):
    while not stop.is_set():
        try:
            job = claim()
            if job:
                process(job)
            else:
                stop.wait(0.7)
        except Exception:
            LOG.exception("Queue polling failed")
            stop.wait(2)
