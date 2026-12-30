import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from session_manager import ConversationSessionManager
from rag_engine import AcademicRAGEngine


class FakeGeminiResponse:
    def __init__(self, text: str):
        self.text = text


class FakeGeminiChat:
    """Simulates a stateful Gemini chat session that tracks turns and resolves pronouns."""

    def __init__(self):
        self.history = []

    def send_message(self, prompt: str):
        self.history.append({"role": "user", "text": prompt})
        low = prompt.lower()
        if "hod of cse" in low:
            reply = "The HOD of CSE is Dr. Kumar."
        elif "when is he available" in low and any(
            "hod of cse" in m["text"].lower() or "dr. kumar" in m["text"].lower()
            for m in self.history
        ):
            reply = "Dr. Kumar (CSE HOD) is available today from 10 AM to 4 PM."
        elif "where is his office" in low and any(
            "dr. kumar" in m["text"].lower() or "hod of cse" in m["text"].lower()
            for m in self.history
        ):
            reply = "His office is in the CSE Block, Room 201."
        else:
            reply = "How can I assist you further?"
        self.history.append({"role": "model", "text": reply})
        return FakeGeminiResponse(reply)


class TestMultiTurnKioskAI(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.kb_dir = self.tmp_dir / "kb"
        self.kb_dir.mkdir()
        (self.kb_dir / "dept.txt").write_text(
            "Fee payments are handled at Accounts Office (Admin Block, Ground Floor).\n\n"
            "Bonafide certificates are issued at Academic Cell (Room 104).\n\n"
            "Minimum required attendance is 75% per semester.",
            encoding="utf-8",
        )
        self.persist_dir = self.tmp_dir / "chroma"
        self.api_mock = MagicMock()
        self.api_mock.get_hod_status.return_value = {
            "ok": True,
            "data": {"is_available": True, "status_message": "Available"},
        }

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _make_engine_with_fake_model(self):
        mgr = ConversationSessionManager(max_history_messages=6)
        engine = AcademicRAGEngine(
            kb_dir=str(self.kb_dir),
            persist_dir=str(self.persist_dir),
            api_client=self.api_mock,
            session_manager=mgr,
        )
        fake_model = MagicMock()
        fake_model.start_chat.side_effect = lambda **_: FakeGeminiChat()
        engine.model = fake_model
        return engine

    def test_01_first_time_question_and_02_03_followup_pronouns(self):
        engine = self._make_engine_with_fake_model()
        sid = engine.new_session()

        r1 = engine.chat("Who is the HOD of CSE?", session_id=sid)
        self.assertIn("Dr. Kumar", r1)

        r2 = engine.chat("When is he available?", session_id=sid)
        self.assertIn("Dr. Kumar", r2)

        r3 = engine.chat("Where is his office?", session_id=sid)
        self.assertIn("Room 201", r3)

    def test_04_conversation_memory_retention_and_bound(self):
        mgr = ConversationSessionManager(max_history_messages=4)
        sid = mgr.create_session()
        for i in range(6):
            mgr.add_message(sid, "user", f"Q{i}")
        hist = mgr.get_history(sid)
        self.assertEqual(len(hist), 4)
        self.assertEqual([m.content for m in hist], ["Q2", "Q3", "Q4", "Q5"])

    def test_05_new_conversation_reset(self):
        engine = self._make_engine_with_fake_model()
        sid1 = engine.new_session()
        engine.chat("Who is the HOD of CSE?", session_id=sid1)
        sid2 = engine.reset_chat(sid1)
        self.assertNotEqual(sid1, sid2)
        self.assertEqual(len(engine.sessions.get_history(sid2)), 0)

    def test_06_separate_visitor_sessions_isolated(self):
        engine = self._make_engine_with_fake_model()
        visitor_a = engine.new_session()
        visitor_b = engine.new_session()

        engine.chat("Who is the HOD of CSE?", session_id=visitor_a)
        reply_b = engine.chat("When is he available?", session_id=visitor_b)
        self.assertNotIn("Dr. Kumar", reply_b)

    def test_07_rag_retrieval_and_incremental_update(self):
        engine = self._make_engine_with_fake_model()
        docs = engine.retrieve("Where do I pay fees?", top_k=3)
        self.assertTrue(any("Accounts Office" in d for d in docs))

        # Add a new KB file and refresh
        (self.kb_dir / "extra.md").write_text(
            "Library is open from 8 AM to 8 PM.", encoding="utf-8"
        )
        engine.refresh_knowledge_base()
        docs2 = engine.retrieve("library timing", top_k=3)
        self.assertTrue(any("Library" in d for d in docs2))

    def test_08_empty_knowledge_base_results(self):
        empty_kb = self.tmp_dir / "empty_kb"
        empty_kb.mkdir()
        engine = AcademicRAGEngine(
            kb_dir=str(empty_kb),
            persist_dir=str(self.tmp_dir / "empty_chroma"),
            api_client=self.api_mock,
        )
        engine.model = None
        self.assertEqual(engine.retrieve("anything"), [])
        reply = engine.chat("Tell me something")
        self.assertIn("no matching department information", reply.lower())

    def test_09_gemini_api_failures_handled_safely(self):
        engine = self._make_engine_with_fake_model()
        sid = engine.new_session()

        failing_chat = MagicMock()
        failing_chat.send_message.side_effect = RuntimeError("429 Quota exceeded key=SECRET")
        engine.model.start_chat.side_effect = lambda **_: failing_chat

        reply = engine.chat("Hello", session_id=sid)
        self.assertIn("rate limit", reply.lower())
        self.assertNotIn("SECRET", reply)

    def test_10_voice_and_text_share_same_memory(self):
        engine = self._make_engine_with_fake_model()
        sid = engine.new_session()

        engine.chat("Who is the HOD of CSE?", session_id=sid, channel="voice")
        r2 = engine.chat("Where is his office?", session_id=sid, channel="text")
        self.assertIn("Room 201", r2)
        channels = [m.channel for m in engine.sessions.get_history(sid)]
        self.assertIn("voice", channels)
        self.assertIn("text", channels)


if __name__ == "__main__":
    unittest.main()
