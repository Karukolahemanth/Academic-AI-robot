"""Offline checks for the public/private boundary. No Tk display or SMS needed."""
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api_client import KioskAPIClient
from rag_engine import AcademicRAGEngine
from ui.ai_screen import AIAssistantScreen
from ui.checkin_screen import VisitorCheckInScreen
from kiosk_ui import AcademicKioskApp


class PrivateFlow(unittest.TestCase):
    def test_private_entry_bypasses_chat_history_and_tools(self):
        with patch("rag_engine.create_client"):
            engine = AcademicRAGEngine(public_files=[], use_vectors=False)
        engine.model = MagicMock()
        sid = engine.sessions.create_session()
        for message in ("Check student marks", "My attendance", "0" * 6, "0" * 10):
            self.assertIn("private", engine.chat(message, session_id=sid))
        engine.model.models.generate_content.assert_not_called()
        self.assertFalse(engine.sessions.get_history(sid))
        self.assertEqual(engine.retrieve("My marks", session_id=sid), [])
        engine.reset_chat(sid)
        engine.sessions.add_message(sid, "assistant", "late reply")
        self.assertNotIn(sid, engine.sessions._sessions)

    @patch("api_client.requests.post")
    def test_http_contract(self, post):
        api = KioskAPIClient(base_url="http://test.invalid")
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"verified": True}
        api.request_parent_otp("TEST", "0" * 10, "Parent", purpose="checkin")
        self.assertEqual(post.call_args.kwargs["json"]["purpose"], "checkin")
        api.verify_parent_otp("TEST", "0" * 10, "0" * 6, "auto", purpose="records")
        self.assertEqual(post.call_args.kwargs["json"]["purpose"], "records")
        api.log_visit("Parent", "Test", "0" * 10, "Test visit", "TEST", verification_token="receipt")
        self.assertEqual(post.call_args.kwargs["json"]["verification_token"], "receipt")

    def test_submission_uses_verified_checkin_only(self):
        screen = MagicMock(selected_role="Parent", verification_token=None, _submitting=False)
        screen.s2_phone.get.return_value = "0" * 10
        screen._run_request.side_effect = lambda operation, callback: operation()
        VisitorCheckInScreen._submit_visit(screen)
        screen.api.log_visit.assert_not_called()
        VisitorCheckInScreen._on_otp_verified(screen, {"ok": True, "data": {"verification_token": "receipt"}})
        VisitorCheckInScreen._submit_visit(screen)
        self.assertEqual(screen.api.log_visit.call_args.kwargs["verification_token"], "receipt")
        VisitorCheckInScreen._invalidate_otp(screen)
        self.assertIsNone(screen.verification_token)

    def test_return_home_clears_both_screens_and_ignores_late_reply(self):
        app = MagicMock(_current_screen="ai", _voice_start=None, _history=["home"])
        app.screens = {name: MagicMock() for name in ("ai", "checkin", "home")}
        AcademicKioskApp.navigate_to(app, "home", push_history=False)
        app.screens["ai"].new_conversation.assert_called_once()
        app.screens["checkin"].reset_wizard.assert_called_once()
        self.assertEqual(app._history, [])
        ai = app.screens["ai"]
        ai.session_id = "new"
        AIAssistantScreen._on_reply(ai, "late reply", "previous")
        ai.voice.speak.assert_not_called()

    @patch("ui.ai_screen.threading.Thread")
    @patch("ui.ai_screen.ctk.CTkFont")
    @patch("ui.ai_screen.ctk.CTkFrame")
    @patch("ui.ai_screen.ctk.CTkLabel")
    @patch("ui.ai_screen.ctk.CTkEntry")
    @patch("ui.ai_screen.ctk.CTkButton")
    def test_private_panel_uses_local_api_and_never_speaks(self, button, entry, label, frame, font, worker):
        ai = MagicMock(_private=False, _listening=False, session_id="current")
        worker.side_effect = lambda target, daemon: MagicMock(start=target)
        ai.after.side_effect = lambda delay, callback: callback()
        fields = [MagicMock() for _ in range(3)]
        for field, value in zip(fields, ("TEST", "0" * 10, "0" * 6)):
            field.get.return_value = value
        entry.side_effect = fields
        ai.api.request_parent_otp.return_value = {"ok": True}
        ai.api.verify_parent_otp.return_value = {"ok": True, "data": {"verified": True}}
        AIAssistantScreen._private_results(ai)
        send, verify = [call.kwargs["command"] for call in button.call_args_list[:2]]
        send()
        verify()
        ai.api.verify_parent_otp.assert_called_once()
        ai._add_student_card.assert_called_once_with({"verified": True})
        ai.rag.chat.assert_not_called()
        ai.voice.speak.assert_not_called()
        ai.session_id = "next"
        verify()
        self.assertEqual(ai._add_student_card.call_count, 1)
