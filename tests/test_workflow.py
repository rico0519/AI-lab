import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from intra import config
from intra.api import app

QUESTION = "客戶 C-017 的確認信問題處理到哪了？"
CUSTOMER = "C-017"
TICKET = "T-104"
OTHER_CUSTOMER = "C-023"
OTHER_TICKET = "T-093"


class CustomerHandoff(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(config, "DATA", Path(directory)))
        self.enterContext(patch.object(config, "DEMO", True))
        self.enterContext(patch.object(config, "SECURE_COOKIE", False))
        self.enterContext(patch.object(config, "OLLAMA_MODEL", ""))
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "INTRA_AGENT_A_PASSWORD": "",
                    "INTRA_AGENT_B_PASSWORD": "",
                    "INTRA_SUPERVISOR_PASSWORD": "",
                    "INTRA_IT_PASSWORD": "",
                },
            )
        )
        self.client = self.enterContext(TestClient(app))

    def login(self, role, client=None):
        client = client if client is not None else self.client
        response = client.post("/api/session", json={"role": role})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["role"], role)

    def ask(self, client=None):
        client = client if client is not None else self.client
        response = client.post("/api/ask", json={"question": QUESTION})
        self.assertEqual(response.status_code, 200, response.text)
        parts = response.json()["parts"]
        self.assertEqual(len(parts), 1)
        return parts[0]

    def workbench(self, client=None):
        client = client if client is not None else self.client
        response = client.get("/api/admin/workbench")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def draft(self, client=None):
        return next(
            source
            for source in self.workbench(client)["sources"]
            if source["customer_id"] == CUSTOMER and source["state"] == "draft"
        )

    def publish(self, draft, expected=200, client=None):
        client = client if client is not None else self.client
        response = client.post(
            f"/api/admin/drafts/{draft['id']}/publish",
            json={"revision": draft["revision"]},
        )
        self.assertEqual(response.status_code, expected, response.text)
        return response

    def test_anonymous_requests_require_a_session(self):
        for route in ("/api/sources", "/api/sources/1", "/api/admin/workbench"):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 401)
        response = self.client.post("/api/ask", json={"question": QUESTION})
        self.assertEqual(response.status_code, 401)

    def test_agent_can_query_and_open_only_authorized_customer_records(self):
        self.login("agent_a")
        part = self.ask()
        self.assertEqual(part["status"], "answered")
        self.assertIn("待重寄", part["answer"])
        citation = part["source"]
        self.assertEqual(citation["customer_id"], CUSTOMER)
        self.assertEqual(citation["ticket_id"], TICKET)
        self.assertEqual(citation["version"], 1)
        self.assertTrue(citation["reference"])

        listed = self.client.get("/api/sources")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual({entry["customer_id"] for entry in listed.json()}, {CUSTOMER})
        record_path = f"/api/sources/{citation['id']}"
        detail = self.client.get(record_path)
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertIn("待重寄", detail.json()["body"])

        self.login("agent_b")
        denied = self.ask()
        self.assertEqual(denied["status"], "restricted")
        self.assertIsNone(denied["source"])
        self.assertNotIn("待重寄", denied["answer"])
        self.assertEqual(self.client.get(record_path).status_code, 404)
        other_tickets = self.client.get("/api/sources").json()
        self.assertEqual({entry["customer_id"] for entry in other_tickets}, {OTHER_CUSTOMER})
        self.assertIn(OTHER_TICKET, {entry["ticket_id"] for entry in other_tickets})

    def test_supervisor_preview_keeps_draft_private_until_publish(self):
        staff = self.enterContext(TestClient(app))
        self.login("agent_a")
        self.login("supervisor", staff)
        original = self.ask()["source"]
        draft = self.draft(staff)
        self.assertEqual(draft["ticket_id"], TICKET)
        self.assertEqual(draft["version"], original["version"] + 1)
        draft_path = f"/api/sources/{draft['id']}"
        self.assertEqual(self.client.get(draft_path).status_code, 404)

        preview = staff.post(
            f"/api/admin/drafts/{draft['id']}/preview", json={"question": QUESTION}
        )
        self.assertEqual(preview.status_code, 200, preview.text)
        before = preview.json()["current"][0]
        after = preview.json()["proposed"][0]
        self.assertEqual(before["source"]["id"], original["id"])
        self.assertIn("待重寄", before["answer"])
        self.assertEqual(after["source"]["id"], draft["id"])
        self.assertIn("已重寄", after["answer"])
        self.assertEqual(self.ask()["source"]["id"], original["id"])
        self.assertEqual(self.client.get(draft_path).status_code, 404)

        self.publish(draft, client=staff)
        released = self.ask()
        self.assertEqual(released["source"]["id"], draft["id"])
        self.assertEqual(released["source"]["version"], draft["version"])
        self.assertIn("已重寄", released["answer"])
        self.assertEqual(self.client.get(draft_path).status_code, 200)
        self.assertEqual(self.client.get(f"/api/sources/{original['id']}").status_code, 404)
        states = {record["id"]: record["state"] for record in self.workbench(staff)["sources"]}
        self.assertEqual(states[original["id"]], "archived")
        self.assertEqual(states[draft["id"]], "published")

    def test_it_scope_changes_apply_to_an_existing_session(self):
        staff = self.enterContext(TestClient(app))
        self.login("agent_a")
        old_id = self.ask()["source"]["id"]
        self.login("it", staff)
        permission_view = self.workbench(staff)
        self.assertEqual(permission_view["role"], "it")
        self.assertEqual(permission_view["sources"], [])
        grants = {grant["role"]: grant["customer_ids"] for grant in permission_view["grants"]}
        self.assertEqual(grants["agent_a"], [CUSTOMER])

        updated = staff.put(
            "/api/admin/access/agent_a", json={"customer_ids": [OTHER_CUSTOMER]}
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        session = self.client.get("/api/session").json()
        self.assertEqual(session["role"], "agent_a")
        self.assertEqual(session["customer_ids"], [OTHER_CUSTOMER])
        self.assertIsNone(self.ask()["source"])
        self.assertEqual(self.client.get(f"/api/sources/{old_id}").status_code, 404)
        self.assertEqual(
            {record["customer_id"] for record in self.client.get("/api/sources").json()},
            {OTHER_CUSTOMER},
        )

    def test_draft_and_access_changes_require_the_matching_role(self):
        self.login("supervisor")
        draft = self.draft()
        change = {"customer_ids": [OTHER_CUSTOMER]}
        self.assertEqual(self.client.put("/api/admin/access/agent_a", json=change).status_code, 403)

        self.login("agent_a")
        self.assertEqual(self.client.get("/api/admin/workbench").status_code, 403)
        self.assertEqual(self.client.put("/api/admin/access/agent_a", json=change).status_code, 403)
        self.publish(draft, expected=403)

        self.login("it")
        self.publish(draft, expected=403)
        preview = self.client.post(
            f"/api/admin/drafts/{draft['id']}/preview", json={"question": QUESTION}
        )
        self.assertEqual(preview.status_code, 403)

    def test_stale_draft_cannot_replace_the_current_handoff(self):
        self.login("agent_a")
        original = self.ask()["source"]
        self.login("supervisor")
        draft = self.draft()
        fields = ("title", "prompt", "tags", "reference", "record_at", "revision")
        update = {key: draft[key] for key in fields}
        update["body"] = "已重寄訂單確認信，等客戶回覆。"
        path = f"/api/admin/drafts/{draft['id']}"
        edited = self.client.patch(path, json=update)
        self.assertEqual(edited.status_code, 200, edited.text)
        current_draft = edited.json()
        self.assertEqual(current_draft["revision"], draft["revision"] + 1)
        self.assertEqual(self.client.patch(path, json=update).status_code, 409)

        self.publish(draft, expected=409)
        self.login("agent_a")
        self.assertEqual(self.ask()["source"]["id"], original["id"])
        self.login("supervisor")
        self.publish(current_draft)
        self.login("agent_a")
        self.assertEqual(self.ask()["answer"], update["body"])
