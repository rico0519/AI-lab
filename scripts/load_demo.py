"""Load authored demo transcripts and rendered audio, keeping existing edits."""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from listenlab import config
from listenlab.database import connect, initialize, insert_segments, lecture_dir
from listenlab.search import encode


def main():
    initialize()
    demo = config.ROOT / "demo"
    manifest = json.loads((demo / "lectures.json").read_text(encoding="utf-8"))
    for lecture in manifest["lectures"]:
        lecture_id = lecture["id"]
        with connect() as db:
            if db.execute("SELECT 1 FROM lectures WHERE id=?", (lecture_id,)).fetchone():
                print(f"Already loaded: {lecture['title']}")
                continue
        folder = lecture_dir(lecture_id)
        folder.mkdir(exist_ok=True)
        shutil.copyfile(demo / lecture["file"], folder / "audio.mp3")
        items = [
            (item["start_ms"], item["end_ms"], item["text"], encode(item["text"]))
            for item in lecture["segments"]
        ]
        with connect() as db:
            created = db.execute(
                """INSERT OR IGNORE INTO lectures(id, course_id, title, language, source_name,
                   status, progress, duration_ms, published) VALUES (?, ?, ?, 'zh', ?, 'ready', 100, ?, 1)""",
                (lecture_id, config.DEMO_COURSE, lecture["title"], lecture["file"], lecture["duration_ms"]),
            )
            if created.rowcount:
                insert_segments(db, lecture_id, items)
        print(f"Loaded: {lecture['title']} ({len(items)} segments)")


if __name__ == "__main__":
    main()
