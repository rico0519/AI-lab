import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from listenlab import config
from listenlab.answers import validate_answer
from listenlab.api import create_app
from listenlab.database import connect, insert_segments
from listenlab.search import Document, keywords, rank

HEADERS = {"Authorization": "Bearer test-key"}


class RetrievalTests(unittest.TestCase):
    def test_mixed_language_keyword(self):
        records = [
            Document("start", "a", "Intro", 0, 1000, "今天將介紹章節", None),
            Document("evidence", "a", "Intro", 1000, 2500, "丟棄法稱為 dropout。", None),
        ]
        self.assertIn("dropout", keywords("什麼是 Dropout？"))
        self.assertEqual(rank("Dropout", records, "keyword")[0]["document"].start_ms, 1000)
        self.assertEqual(rank("高鐵票價", records, "keyword"), [])

    def test_model_can_only_cite_returned_ids(self):
        self.assertIsNone(validate_answer({"answer": "無引用", "segment_ids": ["fake"]}, {"real"}))
        self.assertEqual(validate_answer({"answer": "參考片段", "segment_ids": ["real"]}, {"real"}),
                         {"text": "參考片段", "segment_ids": ["real"]})


class AppTests(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch("listenlab.config.DATA", Path(scratch)))
        self.enterContext(patch("listenlab.config.ADMIN_KEY", "test-key"))
        self.client = self.enterContext(TestClient(create_app(start_worker=False)))
        with connect() as db:
            db.execute(
                """INSERT INTO lectures(id, course_id, title, language, source_name, status, duration_ms)
                   VALUES ('a', ?, '課程', 'zh', 'lecture.wav', 'ready', 25000)""", (config.DEMO_COURSE,)
            )
            insert_segments(db, "a", [(8_000, 12_000, "課程討論梯度消失。", None)])

    def search(self, query):
        return self.client.post("/api/search", json={"query": query, "mode": "keyword"}).json()["results"]

    def test_edit_publish_and_unpublish(self):
        self.assertEqual(self.client.get("/api/admin/lectures").status_code, 401)
        self.assertEqual(self.client.get("/api/lectures/a/segments").status_code, 404)
        self.assertFalse(self.search("梯度消失"))
        publish = "/api/admin/lectures/a/publication"
        self.assertEqual(self.client.patch(publish, json={"published": True}, headers=HEADERS).status_code, 200)
        self.assertEqual(self.search("梯度消失")[0]["start_ms"], 8000)
        edit = "/api/admin/segments/a:0001"
        modified = self.client.patch(edit, json={"text": "測試自訂詞彙 AdaGrad。", "revision": 1}, headers=HEADERS)
        self.assertEqual(modified.json()["revision"], 2)
        self.assertEqual(self.client.patch(edit, json={"text": "舊版", "revision": 1}, headers=HEADERS).status_code, 409)
        self.assertEqual(self.search("AdaGrad")[0]["id"], "a:0001")
        self.assertFalse(self.search("梯度消失"))
        history = self.client.get("/api/admin/lectures/a/edits", headers=HEADERS).json()
        self.assertEqual(history[0]["old_text"], "課程討論梯度消失。")
        with connect() as db:
            self.assertEqual(db.execute("SELECT original FROM segments").fetchone()[0], "課程討論梯度消失。")
        self.assertEqual(self.client.patch(publish, json={"published": False}, headers=HEADERS).status_code, 200)
        self.assertFalse(self.search("AdaGrad"))

    def test_upload_rejects_unsupported_file(self):
        response = self.client.post(
            "/api/admin/lectures", headers=HEADERS,
            data={"title": "範例", "course_id": config.DEMO_COURSE, "language": "zh"},
            files={"audio": ("script.txt", b"bad", "text/plain")},
        )
        self.assertEqual(response.status_code, 415)


@unittest.skipUnless(os.environ.get("LISTENLAB_TEST_ASR") == "1", "optional real Whisper smoke")
class ASRSmoke(unittest.TestCase):
    def test_chinese_upload_transcription_and_range(self):
        with tempfile.TemporaryDirectory() as temp, patch("listenlab.config.DATA", Path(temp)), \
                patch("listenlab.config.ADMIN_KEY", "test-key"), TestClient(create_app()) as client:
            data = {"title": "轉錄驗證", "course_id": config.DEMO_COURSE, "language": "zh"}
            demo = config.ROOT / "demo/regularization.mp3"
            with demo.open("rb") as voice:
                response = client.post("/api/admin/lectures", headers=HEADERS, data=data,
                                       files={"audio": (demo.name, voice, "audio/mpeg")})
            self.assertEqual(response.status_code, 202, response.text)
            recording = response.json()["id"]
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                row = next(item for item in client.get("/api/admin/lectures", headers=HEADERS).json()
                           if item["id"] == recording)
                if row["status"] in {"ready", "failed"}:
                    break
                time.sleep(0.7)
            self.assertEqual(row["status"], "ready", row["error"])
            clips = client.get(f"/api/admin/lectures/{recording}/segments", headers=HEADERS).json()
            self.assertTrue(any("模型" in item["text"] for item in clips), clips)
            self.assertTrue(all(0 <= item["start_ms"] < item["end_ms"] <= row["duration_ms"] for item in clips))
            self.assertEqual(client.get(f"/api/lectures/{recording}/audio").status_code, 404)
            client.patch(f"/api/admin/lectures/{recording}/publication", json={"published": True}, headers=HEADERS)
            audio = client.get(f"/api/lectures/{recording}/audio", headers={"Range": "bytes=0-1023"})
            self.assertEqual(audio.status_code, 206)
            self.assertEqual(len(audio.content), 1024)
            search = client.post("/api/search", json={"query": "模型", "mode": "hybrid"}).json()
            self.assertTrue(search["results"])
            print(f"\nWhisper smoke: {row['duration_ms']} ms audio, {row['processing_ms']} ms processing, "
                  f"{len(clips)} ASR segments.")
            for clip in clips:
                print(f"{clip['start_ms']}–{clip['end_ms']} {clip['text']}")


if __name__ == "__main__":
    unittest.main()
