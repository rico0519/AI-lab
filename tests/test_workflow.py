import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from intra import config
from intra.api import app
from intra.database import connect

QUESTION = "PPT 要上傳到哪裡？"
SUBMISSION = {
    "title": "期末專題繳交方式",
    "prompt": QUESTION,
    "tags": ["PPT上傳", "上傳", "繳交"],
    "body": "請到課程平台 → 作業 → 期末專題，上傳 PDF 或 PPTX。",
    "reference": "示範課程公告 §4 繳交方式",
}


class CourseFlow(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(config, "DATA", Path(directory)))
        self.enterContext(patch.object(config, "DEMO", True))
        self.enterContext(patch.object(config, "SECURE_COOKIE", False))
        self.enterContext(patch.object(config, "OLLAMA_MODEL", ""))
        self.enterContext(patch.dict(os.environ, {
            "INTRA_ASSISTANT_PASSWORD": "",
            "INTRA_TEACHER_PASSWORD": "",
        }))
        self.client = self.enterContext(TestClient(app))

    def login(self, role):
        response = self.client.post("/api/session", json={"role": role})
        self.assertEqual(response.status_code, 200, response.text)

    def ask(self, question):
        response = self.client.post("/api/ask", json={"question": question})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["parts"]

    def submit(self, question=QUESTION):
        response = self.client.post("/api/issues", json={"question": question})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def draft(self, **fields):
        response = self.client.post("/api/admin/drafts", json={**SUBMISSION, **fields})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def publish(self, draft, expected=200):
        response = self.client.post(
            "/api/admin/drafts/" + str(draft["id"]) + "/publish",
            json={"revision": draft["revision"]},
        )
        self.assertEqual(response.status_code, expected, response.text)
        return response.json()

    def test_both_parts_show_distinct_statuses(self):
        parts = self.ask("報告10分鐘包含示範嗎？" + QUESTION)
        self.assertEqual([part["status"] for part in parts], ["answered", "unresolved"])
        self.assertEqual(parts[0]["source"]["version"], 1)
        self.assertIn("另有 2 分鐘", parts[0]["answer"])
        self.assertIsNone(parts[1]["source"])

    def test_draft_preview_and_release_without_leaking_draft(self):
        issue = self.submit()
        duplicate = self.submit("ppt 要上传到哪里")
        self.assertEqual(duplicate["id"], issue["id"])
        self.assertEqual(duplicate["count"], 2)
        self.assertEqual(self.client.get("/api/admin/workbench").status_code, 401)
        self.login("assistant")
        draft = self.draft(issue_id=issue["id"])
        self.assertEqual(self.ask(QUESTION)[0]["status"], "unresolved")
        self.assertEqual(self.client.get("/api/sources/" + str(draft["id"])).status_code, 404)
        preview = self.client.post(
            "/api/admin/drafts/" + str(draft["id"]) + "/preview", json={"question": QUESTION}
        )
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()["current"][0]["status"], "unresolved")
        self.assertEqual(preview.json()["proposed"][0]["source"]["id"], draft["id"])
        self.publish(draft, expected=403)
        self.login("teacher")
        self.publish(draft)
        result = self.ask(QUESTION)[0]
        self.assertEqual(result["source"]["id"], draft["id"])
        self.assertEqual(result["answer"], SUBMISSION["body"])
        self.assertEqual(self.client.get("/api/sources/" + str(draft["id"])).status_code, 200)
        self.assertEqual(self.client.get("/api/admin/workbench").json()["issues"][0]["status"], "resolved")
        self.assertEqual(self.client.post("/api/issues", json={"question": QUESTION}).status_code, 409)

    def test_published_versions_and_simultaneous_edit(self):
        original_id = self.ask("有沒有包含現場示範？")[0]["source"]["id"]
        self.login("teacher")
        draft = self.draft(
            source_id=original_id,
            title="期末專題報告時間",
            prompt="有沒有包含現場示範？",
            tags=["示範"],
            body="新版示範資料，由授課老師確認。",
        )
        self.assertEqual(draft["version"], 2)
        edited = self.client.patch(
            "/api/admin/drafts/" + str(draft["id"]),
            json={**draft, "body": "新版示範資料，報告仍包含現場示範。"},
        )
        self.assertEqual(edited.status_code, 200, edited.text)
        self.publish(draft, expected=409)
        self.assertEqual(self.ask("有沒有包含現場示範？")[0]["source"]["id"], original_id)
        self.publish(edited.json())
        self.assertEqual(self.client.get("/api/sources/" + str(original_id)).status_code, 404)
        answer = self.ask("有沒有包含現場示範？")[0]
        self.assertEqual(answer["source"]["version"], 2)
        event_sql = "SELECT role FROM audit WHERE source_id=? AND action='published'"
        with connect() as db:
            self.assertEqual(db.execute(event_sql, (draft["id"],)).fetchone()["role"], "teacher")

    def test_draft_cannot_close_a_question_it_does_not_match(self):
        issue = self.submit()
        self.login("teacher")
        draft = self.draft(
            issue_id=issue["id"],
            title="上課地點",
            prompt="在哪一間教室上課",
            tags=["教室"],
            body="本週在原教室上課。",
            reference="示範公告教室安排",
        )
        self.publish(draft, expected=409)
        self.assertEqual(self.client.get("/api/admin/workbench").json()["issues"][0]["status"], "open")
        self.assertEqual(self.ask(QUESTION)[0]["status"], "unresolved")

    def test_student_sends_only_one_missing_question(self):
        response = self.client.post("/api/issues", json={"question": "現場示範幾分鐘？" + QUESTION})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            self.client.post("/api/issues", json={"question": "現場示範幾分鐘？"}).status_code,
            409,
        )
        stranger = self.ask("請問宿舍冷氣要怎麼報修？")[0]
        self.assertEqual(stranger["status"], "unresolved")
        self.assertIsNone(stranger["source"])
