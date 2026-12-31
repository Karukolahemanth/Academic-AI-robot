"""Public guide and Gemini contract checks. All names and data in fixtures are synthetic."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag_engine import AcademicRAGEngine, ENDED, PRIVATE, UNKNOWN, create_client
from session_manager import ConversationSessionManager


class Grounding(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, GEMINI_API_KEY="", KIOSK_PUBLIC_FILES="department_faq.txt")
        env.start()
        self.addCleanup(env.stop)
        path = Path(__file__).resolve().parent.parent / "knowledge_base"
        self.engine = AcademicRAGEngine(path, use_vectors=False)
        self.sid = self.engine.new_session()

    def ask(self, question):
        return self.engine.chat(question, session_id=self.sid)

    def test_routing_and_topic_switch(self):
        self.assertIn("Accounts & Finance", self.ask("Where can I pay my fees?"))
        self.assertIn("Ground Floor", self.ask("Which floor?"))
        self.assertIn("Room 104", self.ask("How do I get a bona fide certificate?"))
        self.assertIn("Room 104", self.ask("Where is it?"))
        self.assertIn("Department Overview", self._source_after("Tell me about this department"))
        self.assertIn("75%", self.ask("What is the attendance rule?"))
        self.assertIn("Proctor Office", self.ask("Who handles attendance shortages?"))
        self.assertIn("internship", self.ask("When should I meet the HOD?"))
        self.assertIn("Class Proctor", self.ask("How do I request leave?"))

    def _source_after(self, query):
        self.ask(query)
        return self.engine.source_for(self.sid)

    def test_unknown_details_and_no_bleed_from_previous_question(self):
        self.ask("Where can I pay fees?")
        self.engine.model = MagicMock()
        for question in ("Where is the swimming pool?", "How much are tuition fees?",
                         "Who is the HOD?", "What is the latest news?", "What is the HOD phone number?",
                         "What are the opening hours for Accounts?", "Which documents do I need for a certificate?"):
            with self.subTest(question=question):
                self.assertEqual(self.ask(question), UNKNOWN)
                self.assertEqual(self.engine.source_for(self.sid), "")
        self.engine.model.models.generate_content.assert_not_called()

    def test_private_content_never_reaches_retrieval_model_or_history(self):
        self.engine.model = MagicMock()
        self.engine.knowledge.search = MagicMock()
        for question in ("My SGPA is 4.5", "Student ID 21ZZ1A0001", "１２３４５６", "1 2 3 4 5 6",
                         "one two three four five six", "0-000-000-000", "123\u200b456",
                         "test@example.invalid", "What are her marks in maths?", "List proctor observations",
                         "Show the grades for student A", "What's my daughter's attendance percentage?"):
            with self.subTest(question=question):
                self.assertEqual(self.ask(question), PRIVATE)
                self.assertEqual(self.engine.retrieve(question, session_id=self.sid), [])
        self.engine.knowledge.search.assert_not_called()
        self.engine.model.models.generate_content.assert_not_called()
        self.assertFalse(self.engine.sessions.get_history(self.sid))
        self.engine.sessions.add_message(self.sid, "user", "0" * 10)
        self.assertFalse(self.engine.sessions.get_history(self.sid))

    def test_public_files_must_be_reviewed_and_current(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            faq = root / "department_faq.txt"
            faq.write_text("Library help available.\n\nLibrary help available.", encoding="utf-8")
            (root / "internal.md").write_text("Library staff only.", encoding="utf-8")
            engine = AcademicRAGEngine(root, use_vectors=False)
            self.assertEqual(engine.retrieve("Library"), ["Library help available."])
            for value in ("Library staff only.\n\nRoll number TEST1234", "Library\n\nstudent_id,internal_marks"):
                faq.write_text(value, encoding="utf-8")
                engine.refresh_knowledge_base()
                self.assertEqual(engine.retrieve("Library"), [])
            faq.write_bytes(b"\xff")
            engine.refresh_knowledge_base()
            self.assertFalse(engine.retrieve("library"))

    def test_vector_cache_never_supplies_content(self):
        store = self.engine.knowledge
        store.use_vectors = True
        store.collection = MagicMock()
        store.collection.get.return_value = {"ids": list(store.passages)}
        store.collection.query.return_value = {
            "ids": [["stale"]], "distances": [[0.01]], "documents": [["unreviewed"]],
        }
        self.assertEqual(self.engine.retrieve("zoology"), [])
        store.collection.query.side_effect = RuntimeError("missing embedding")
        self.assertIn("Accounts", self.ask("Pay fees"))
        self.assertTrue(store._unavailable)
        store.collection.upsert.assert_not_called()

    def test_unsupported_model_output_is_never_displayed(self):
        self.engine.model = MagicMock()
        answer = self.engine.model.models.generate_content.return_value
        for value in ('{"passages":[-1]}', '{"passages":[true]}', '{"passages":[999]}',
                      '{"passages":[1],"reply":"Room 777"}', 'Room 777', '', None):
            answer.text = value
            reply = self.ask("Where can I get an ID card?")
            self.assertIn("Room 104", reply)
            self.assertNotIn("777", reply)
        answer.text = '{"passages":[]}'
        self.assertEqual(self.ask("Where can I get an ID card?"), UNKNOWN)

    def test_reset_while_provider_is_busy(self):
        self.engine.model = MagicMock()
        def end_session(**kwargs):
            self.engine.reset_chat(self.sid)
            return MagicMock(text='{"passages":[1]}')
        self.engine.model.models.generate_content.side_effect = end_session
        self.assertEqual(self.ask("Where can I pay fees?"), ENDED)
        self.assertIsNone(self.engine.sessions.active_session(self.sid))
        self.assertFalse(self.engine.source_for(self.sid))

    def test_history_and_followups_are_bounded(self):
        with patch.dict(os.environ, MAX_HISTORY_MESSAGES="invalid"):
            self.assertEqual(ConversationSessionManager().max_history_messages, 12)
        sessions = self.engine.sessions
        for _ in range(10):
            self.ask("Where can I pay fees?")
        self.assertLessEqual(len(sessions.get_history(self.sid)), sessions.max_history_messages)
        self.assertEqual(sessions.build_context_query(self.sid, "Where can I pay fees?"),
                         "Where can I pay fees?")
        self.assertEqual(sessions.build_context_query(self.sid, "Which floor?").count("pay fees"), 1)
        self.assertGreaterEqual(sessions.cleanup_expired(-1), 1)
        self.assertEqual(self.ask("Which floor?"), ENDED)
        self.assertIsNone(sessions.get_session(self.sid))

    def test_real_sdk_request_and_selection_with_in_memory_transport(self):
        import httpx2
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            return httpx2.Response(200, json={
                "candidates": [{"content": {"role": "model", "parts": [{"text": '{"passages":[1]}'}]},
                                "finishReason": "STOP"}]
            })

        with httpx2.Client(transport=httpx2.MockTransport(respond)) as transport:
            client = create_client("test-key", httpx_client=transport)
            self.addCleanup(client.close)
            self.engine.model = client
            self.ask("Where can I pay fees?")
            reply = self.ask("Which floor?")
            self.assertIn("Ground Floor", reply)
            self.assertNotIn("unavailable", self.engine.source_for(self.sid))
        self.assertEqual(len(requests), 2)
        body = requests[-1]
        self.assertNotIn("tools", body)
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
        prompt = json.loads(body["contents"][0]["parts"][0]["text"])
        self.assertEqual(set(prompt), {"question", "prior_topic", "passages"})
        self.assertEqual(prompt["question"], "Which floor?")
        self.assertEqual(prompt["prior_topic"], "Where can I pay fees?")
        self.assertNotIn("session_id", str(body))
