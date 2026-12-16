"""Tests for the authenticated /api/memory CRUD, search, bulk delete, and export endpoints."""

from __future__ import annotations

import secrets
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from reo.core import gateway
from reo.core.memory import MemoryStore
from reo.core.store import Store


class MemoryApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.token = secrets.token_urlsafe(24)
        self.port = 47899
        store = Store(Path(self._tmp.name) / "test.db")
        store.update_settings({"onboarding_complete": True})
        self.hub = gateway.Hub(self.token, store=store)
        self.hub.memory = MemoryStore(Path(self._tmp.name) / "memory.db")
        self.app = gateway.create_app(self.hub, port=self.port)
        self.client = TestClient(self.app, base_url=f"http://127.0.0.1:{self.port}")
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self) -> None:
        self.client.close()
        self._tmp.cleanup()

    def test_requires_auth_and_allowed_host(self) -> None:
        r_no_auth = self.client.get("/api/memory")
        self.assertEqual(r_no_auth.status_code, 401)

        r_bad_host = self.client.get("/api/memory", headers={**self.headers, "Host": "evil.example:47899"})
        self.assertEqual(r_bad_host.status_code, 403)

    def test_list_search_patch_delete_and_export(self) -> None:
        m1 = self.hub.memory.remember("User prefers dark cyan HUD themes", "fact", tags=["ui", "theme"])
        m2 = self.hub.memory.remember("Primary broker is Zerodha", "entity", tags=["finance"])

        r_list = self.client.get("/api/memory", headers=self.headers)
        self.assertEqual(r_list.status_code, 200)
        data = r_list.json()
        self.assertEqual(data["total"], 2)

        r_search = self.client.get("/api/memory?q=Zerodha", headers=self.headers)
        self.assertEqual(r_search.status_code, 200)
        self.assertEqual(r_search.json()["total"], 1)
        self.assertEqual(r_search.json()["items"][0]["id"], m2)

        r_patch = self.client.patch(
            f"/api/memory/{m1}",
            headers=self.headers,
            json={"content": "User prefers Sovereign Gold HUD theme", "tags": ["ui"]},
        )
        self.assertEqual(r_patch.status_code, 200)
        self.assertIn("Sovereign Gold", r_patch.json()["content"])

        r_export = self.client.get("/api/memory/export", headers=self.headers)
        self.assertEqual(r_export.status_code, 200)
        self.assertEqual(r_export.json()["count"], 2)

        r_del = self.client.delete(f"/api/memory/{m1}", headers=self.headers)
        self.assertEqual(r_del.status_code, 200)
        self.assertIsNone(self.hub.memory.get(m1))

        r_missing = self.client.get(f"/api/memory/{m1}", headers=self.headers)
        self.assertEqual(r_missing.status_code, 404)

        audit_rows, _ = self.hub.store.query_audit(limit=10)
        tools = [a["tool"] for a in audit_rows]
        self.assertIn("memory.update", tools)
        self.assertIn("memory.delete", tools)
        self.assertIn("memory.export", tools)

    def test_bulk_delete_requires_exact_confirm(self) -> None:
        m1 = self.hub.memory.remember("Fact one", "fact")
        m2 = self.hub.memory.remember("Fact two", "fact")

        r_bad = self.client.post(
            "/api/memory/bulk_delete",
            headers=self.headers,
            json={"ids": [m1, m2], "confirm": "DELETE 1"},
        )
        self.assertEqual(r_bad.status_code, 400)

        r_ok = self.client.post(
            "/api/memory/bulk_delete",
            headers=self.headers,
            json={"ids": [m1, m2], "confirm": "DELETE 2"},
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.json()["deleted"], 2)


if __name__ == "__main__":
    unittest.main()
