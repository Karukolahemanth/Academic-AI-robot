"""Deterministic controls, timeouts and speech checks with no network or audio devices."""
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests
from api_client import KioskAPIClient
from rag_engine import AcademicRAGEngine
from ui.touch import mobile_digits, valid_code
from ui.verification import CodeWindow
from voice_engine import VoiceEngine


class VerificationTests(unittest.TestCase):
    def test_phone_and_code_formats(self):
        for phone in ("0123456789", "910123456789", "+91 0123456789"):
            self.assertEqual(mobile_digits(phone), "0123456789")
        for phone in ("0123", "0123abc789", "123456789012", "12345678901"):
            self.assertFalse(mobile_digits(phone))
        self.assertTrue(valid_code("012345"))
        for value in ("12345", "1234567", "123-45", "１２３４５６"):
            self.assertFalse(valid_code(value))

    @patch("ui.verification.time.monotonic")
    def test_resend_retry_and_expiry(self, clock):
        clock.return_value = 1000
        send, verify, status = MagicMock(), MagicMock(), MagicMock()
        codes = CodeWindow(send, verify, status)
        self.assertFalse(codes.begin(True))
        self.assertTrue(codes.begin(False))
        self.assertFalse(codes.begin(False))
        codes.sent({"ok": True, "data": {"expires_in_seconds": 90}})
        self.assertFalse(codes.begin(False))
        self.assertTrue(codes.begin(True))
        self.assertFalse(codes.begin(True))
        codes.failed({"status": 401})
        self.assertTrue(codes.begin(True))
        codes.failed({"status": 429})
        self.assertFalse(codes.begin(True))
        codes.sent({"ok": True, "data": {"expires_in_seconds": 90}})
        clock.return_value += 31
        self.assertTrue(codes.begin(False))
        codes.sent({"ok": True, "data": {"expires_in_seconds": 90}})
        clock.return_value += 91
        codes._tick()
        self.assertFalse(codes.begin(True))
        self.assertIsNone(codes.timer)
        self.assertIn("expired", status.configure.call_args.kwargs["text"])

    @patch("api_client.requests.post")
    def test_transport_errors_are_actionable_and_private(self, post):
        client = KioskAPIClient("http://test.invalid")
        post.return_value.status_code = 401
        post.return_value.json.return_value = {"detail": "private diagnostic"}
        result = client.verify_parent_otp("TEST", "0" * 10, "0" * 6)
        self.assertEqual(result["status"], 401)
        self.assertNotIn("private diagnostic", result["error"])
        post.return_value.status_code = 201
        post.return_value.json.side_effect = ValueError("private diagnostic")
        visit = client.log_visit("Alumni", "Test", "0" * 10, "Meeting")
        self.assertIn("before retrying", visit["error"])
        post.side_effect = requests.Timeout("private diagnostic")
        self.assertFalse(client.visit_status("ticket")["ok"])

    @patch("api_client.requests.get")
    def test_unusable_office_status_is_offline(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"is_available": "false"}
        self.assertFalse(KioskAPIClient().get_hod_status()["ok"])


class ConversationTests(unittest.TestCase):
    def setUp(self):
        with patch("rag_engine.create_client"):
            self.ai = AcademicRAGEngine(public_files=[], use_vectors=False)
        self.ai.model = MagicMock()
        self.sid = self.ai.new_session()

    def test_private_and_office_questions_stay_local(self):
        for question in ("22A31A0501", "my daughter's grades", "my roll no", "654 321"):
            self.assertTrue(self.ai.requires_private_entry(question))
        self.assertFalse(self.ai.requires_private_entry("What is the minimum required attendance?"))
        self.assertTrue(self.ai.visit_intent("Could I book a meeting?"))
        self.assertFalse(self.ai.visit_intent("Who is the HOD?"))
        status = {"is_available": False, "estimated_return_time": "2026-02-01T07:30:00Z"}
        reply = self.ai.chat("Is the HOD available?", status, self.sid)
        self.assertIn("01:00 PM IST", reply)
        self.assertIn("01:00 PM IST", self.ai.chat("When will she be back?", status, self.sid))
        self.assertIn("can't reach", self.ai.chat("HOD status", {}, self.sid))
        self.ai.model.models.generate_content.assert_not_called()

    def test_old_worker_cannot_recreate_session(self):
        self.ai.reset_chat(self.sid)
        self.ai.chat("Late", session_id=self.sid)
        self.assertEqual(self.ai.sessions.get_history(self.sid), [])
        self.assertIsNone(self.ai.sessions.active_session(self.sid))
        self.ai.model.models.generate_content.assert_not_called()

    def test_greeting_offline(self):
        self.ai.model = None
        self.assertIn("Visitor check-in", self.ai.chat("Hello!", session_id=self.sid))

    def test_unavailable_status_api(self):
        self.ai.api = MagicMock()
        self.ai.api.get_hod_status.side_effect = RuntimeError("network diagnostics")
        result = self.ai.chat("Is the HOD available?", session_id=self.sid)
        self.assertIn("can't reach", result)
        self.assertNotIn("diagnostics", result)
        self.ai.model.models.generate_content.assert_not_called()


class VoiceTests(unittest.TestCase):
    def setUp(self):
        with patch("voice_engine.pyttsx3", None):
            self.voice = VoiceEngine()
        worker = patch("voice_engine.threading.Thread", side_effect=lambda target, daemon: MagicMock(start=target))
        worker.start()
        self.addCleanup(worker.stop)

    @patch("voice_engine.sr")
    def test_cancel_during_mic_calibration_skips_recognition(self, sr):
        def calibrate(source, duration):
            self.voice.cancel()
            source.stream.read(1024)

        recognizer = sr.Recognizer.return_value
        recognizer.adjust_for_ambient_noise.side_effect = calibrate
        done = MagicMock()
        self.voice.listen_once(done)
        recognizer.listen.assert_not_called()
        recognizer.recognize_google.assert_not_called()
        done.assert_not_called()
        self.assertFalse(self.voice._mic_lock.locked())

    @patch("voice_engine.sr")
    def test_cancel_during_online_recognition_drops_late_result(self, sr):
        def late(_audio):
            self.voice.cancel()
            return "late reply"

        recognizer = sr.Recognizer.return_value
        recognizer.recognize_google.side_effect = late
        done = MagicMock()
        self.voice.listen_once(done)
        recognizer.recognize_google.assert_called_once()
        done.assert_not_called()
        recognizer.recognize_google.side_effect = None
        recognizer.recognize_google.return_value = "new turn"
        self.voice.listen_once(done)
        done.assert_called_once_with("new turn", None)

    def test_stopped_readout_cannot_restart_listening(self):
        self.voice._engine = MagicMock()
        self.voice._engine.runAndWait.side_effect = self.voice.cancel
        done = MagicMock()
        self.voice.speak("Test", done)
        self.voice._engine.stop.assert_called_once()
        done.assert_not_called()
        self.assertFalse(self.voice.is_speaking)
