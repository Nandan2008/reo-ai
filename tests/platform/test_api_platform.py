"""Smoke test for GET /api/platform capability reporting."""

from __future__ import annotations

import secrets
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from reo.core import gateway
from reo.core.memory import MemoryStore
from reo.core.store import Store
from reo.platform import Capability, get_platform


class PlatformApiTests(unittest.TestCase):
    def test_get_platform_returns_expected_os_and_valid_capabilities(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            token = secrets.token_urlsafe(24)
            port = 47898
            store = Store(Path(tmp) / "test.db")
            hub = gateway.Hub(token, store=store)
            hub.memory = MemoryStore(Path(tmp) / "memory.db")
            app = gateway.create_app(hub, port=port)
            client = TestClient(app, base_url=f"http://127.0.0.1:{port}")
            try:
                res = client.get("/api/platform", headers={"Authorization": f"Bearer {token}"})
                self.assertEqual(res.status_code, 200)
                body = res.json()
                expected = get_platform()
                self.assertEqual(body["platform"], expected.name)
                valid = {c.value for c in Capability}
                self.assertTrue(set(body["capabilities"]).issubset(valid))
            finally:
                client.close()


if __name__ == "__main__":
    unittest.main()
