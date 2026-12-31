"""Offline tests for the check-in confirmation screen. No display or network."""
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api_client import KioskAPIClient
from ui.checkin_screen import VisitorCheckInScreen as CheckIn


class TicketUpdates(unittest.TestCase):
    def setUp(self):
        self.screen = screen = MagicMock(step=5, _ticket=17, _receipt="test-receipt", _receipt_timer=None)
        screen._show_decision.side_effect = lambda result: CheckIn._show_decision(screen, result)
        screen._run_request.side_effect = lambda operation, callback: callback(operation())
        screen._show_step.side_effect = lambda n: setattr(screen, "step", n)

    @patch("api_client.requests.post")
    def test_receipt_stays_out_of_url(self, post):
        api = KioskAPIClient(base_url="http://test.invalid")
        post.return_value.status_code = 404
        result = api.visit_status("test-receipt")
        self.assertEqual(post.call_args.args[0], "http://test.invalid/api/bot/visit-status")
        self.assertEqual(post.call_args.kwargs["json"], {"receipt": "test-receipt"})
        self.assertTrue(result["expired"])

    def test_submission_and_schedule(self):
        s = self.screen
        CheckIn._on_submitted(s, {"ok": True, "data": {
            "visit_id": 17, "receipt": "test-receipt", "queue_position": 2, "state": "Pending",
        }})
        self.assertIn("Queue position 2", s.s5_details.configure.call_args.kwargs["text"])
        s.after.assert_called_once_with(5000, s._refresh_ticket)
        self.assertIsNone(s.verification_token)
        s.api.visit_status.return_value = {"ok": True, "data": {
            "state": "Scheduled", "scheduled_time": "2030-01-01T06:00:00Z", "hod_notes": "Private",
        }}
        CheckIn._refresh_ticket(s)
        s.api.visit_status.assert_called_once_with("test-receipt")
        text = s.s5_details.configure.call_args.kwargs["text"]
        self.assertIn("11:30 AM IST", text)
        self.assertNotIn("Private", text)
        s.voice.speak.assert_called_once_with("Your check-in ticket number is 17.")

    def test_retry_and_stop(self):
        s = self.screen
        CheckIn._show_decision(s, {"ok": False})
        s.after.assert_called_once_with(5000, s._refresh_ticket)
        for state in ("Rejected", "Cancelled", "Completed", None):
            s._receipt = "test-receipt"
            s.after.reset_mock()
            CheckIn._show_decision(s, {"ok": bool(state), "expired": not state, "data": {"state": state}})
            self.assertIsNone(s._receipt)
            s.after.assert_not_called()

    def test_leaving_cancels_timer_and_clears_ticket(self):
        s = self.screen
        CheckIn._show_decision(s, {"ok": True, "data": {"state": "Approved"}})
        s.after.assert_called_once_with(5000, s._refresh_ticket)
        CheckIn.reset_wizard(s)
        s.after_cancel.assert_called_once_with(s.after.return_value)
        self.assertIsNone(s._receipt)
        self.assertIsNone(s._ticket)
        CheckIn._refresh_ticket(s)
        s.api.visit_status.assert_not_called()
        CheckIn._show_decision(s, {"ok": True, "data": {"state": "Completed"}})
        s.s5_details.configure.assert_called_with(text="")
