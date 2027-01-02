"""Saved chats: listing them for the top bar and reopening one."""
import tempfile
import unittest
from pathlib import Path
from typing import Any

from reo.core import protocol
from reo.core.orchestrator import Orchestrator
from reo.core.store import Store


class ChatTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self._tmp.name) / "t.db")
        self.events: list[dict[str, Any]] = []

        async def broadcast(ev: dict[str, Any]) -> None:
            self.events.append(ev)

        self.orch = Orchestrator(self.store, None, broadcast)  # type: ignore[arg-type]

    async def asyncTearDown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    def test_only_chats_with_messages_are_listed_newest_first(self):
        a = self.store.new_conversation()
        self.store.add_message(a, {"role": "user", "content": "build me a site about the taj mahal"})
        self.store.new_conversation()  # empty: not listed
        b = self.store.new_conversation()
        self.store.add_message(b, {"role": "user", "content": "what's 18% of 3500"})
        items = self.store.list_conversations()
        self.assertEqual([c["id"] for c in items], [b, a])
        self.assertEqual(items[1]["title"], "build me a site about the taj mahal")

    async def test_reopening_a_chat_sends_its_messages(self):
        a = self.store.new_conversation()
        self.store.add_message(a, {"role": "user", "content": "first chat"})
        self.store.add_message(a, {"role": "assistant", "content": "hello from the first"})
        await self.orch.new_conversation()
        self.events.clear()
        self.assertTrue(await self.orch.open_conversation(a))
        history = next(e for e in self.events if e["type"] == "history")
        self.assertEqual([m["text"] for m in history["messages"]], ["first chat", "hello from the first"])
        chats = next(e for e in self.events if e["type"] == "chats")
        self.assertEqual(chats["current"], a)
        self.assertEqual(await self.orch.conversation_id(), a)

    async def test_an_unknown_chat_is_refused(self):
        self.assertFalse(await self.orch.open_conversation("0" * 32))

    def test_the_open_message_only_takes_a_chat_id(self):
        ok = protocol.client_adapter.validate_python({"type": "conversation.open", "id": "a" * 32})
        self.assertIsInstance(ok, protocol.ConversationOpen)
        with self.assertRaises(Exception):
            protocol.client_adapter.validate_python({"type": "conversation.open", "id": "../../etc"})


if __name__ == "__main__":
    unittest.main()
