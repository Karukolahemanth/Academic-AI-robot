"""Opt in with KIOSK_TEST_DISPLAY=1 on a Tk display. All services are test doubles."""
import itertools
import os
from pathlib import Path
import sys
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import customtkinter as ctk
import kiosk_ui
from rag_engine import AcademicRAGEngine


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def tap(widget):
    if isinstance(widget, tk.Button):
        widget.invoke()
    else:
        assert widget.cget("state") == "normal"
        widget.cget("command")()


@unittest.skipUnless(os.getenv("KIOSK_TEST_DISPLAY") == "1", "needs Tk display")
class TouchDisplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for service in ("VoiceEngine", "KioskAPIClient", "AcademicRAGEngine",
                        "AcademicKioskApp._poll_hod_status"):
            mock = patch("kiosk_ui." + service)
            mock.start()
            cls.addClassCleanup(mock.stop)
        # Windows can otherwise enlarge a nominal 800x480 window to 1000x600.
        ctk.deactivate_automatic_dpi_awareness()
        ctk.set_widget_scaling(1)
        ctk.set_window_scaling(1)
        cls.app = kiosk_ui.AcademicKioskApp()
        cls.app.attributes("-alpha", 0)
        cls.addClassCleanup(cls.app.destroy)
        cls.app.rag.reset_chat.side_effect = itertools.count(1)
        cls.app.rag.requires_private_entry.side_effect = AcademicRAGEngine.requires_private_entry
        cls.app.rag.visit_intent.side_effect = AcademicRAGEngine.visit_intent
        cls.app._apply_hod_status({"ok": True, "data": {
            "is_available": False, "estimated_return_time": "2026-01-01T08:30:00Z",
            "status_message": "Office meeting. " * 15,
        }})
        cls.app.screens["checkin"]._run_request = lambda operation, done: done(operation())

    def setUp(self):
        self.errors = []
        self.app.report_callback_exception = lambda _t, error, _tb: self.errors.append(error)
        self.app.go_home()
        self.app.voice.reset_mock()
        self.app.api.reset_mock()
        self.app.rag.reset_mock()
        self.app.geometry("800x480")
        self.app.update()

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def bounds(self, root):
        self.app.update()
        for widget in descendants(root):
            if not isinstance(widget, (tk.Button, ctk.CTkButton, ctk.CTkEntry)):
                continue
            if not widget.winfo_ismapped():
                continue
            label = widget.cget("text") if not isinstance(widget, ctk.CTkEntry) else "input"
            x = widget.winfo_rootx() - self.app.winfo_rootx()
            y = widget.winfo_rooty() - self.app.winfo_rooty()
            w, h = widget.winfo_width(), widget.winfo_height()
            self.assertTrue(0 <= x <= self.app.winfo_width() - w and 0 <= y <= self.app.winfo_height() - h
                            and min(w, h) >= 44, (label, x, y, w, h))

    def type_on_pad(self, entry, value, masked=False):
        self.app.update()
        entry._entry.event_generate("<ButtonRelease-1>", x=5, y=5)
        pad = self.app.keyboard
        self.bounds(pad)
        self.assertIs(pad.target, entry)
        self.assertEqual(bool(pad.input.cget("show")), masked)
        for char in value:
            key = next(w for w in descendants(pad) if isinstance(w, tk.Button) and w.cget("text") == char)
            tap(key)
        tap(next(w for w in descendants(pad.actions) if w.cget("text") == "Done"))
        self.assertEqual(entry.get(), value)
        self.assertFalse(pad.input.get())

    def test_layout_and_checkin(self):
        for geometry in ("800x480", "1024x600"):
            with self.subTest(size=geometry):
                self.app.geometry(geometry)
                self.app.update()
                self.assertEqual((self.app.winfo_width(), self.app.winfo_height()),
                                 tuple(map(int, geometry.split("x"))))
                home = self.app.screens["home"]
                self.bounds(home)
                for name in ("hod", "dept", "ai"):
                    tap(home.cards[name])
                    screen = self.app.screens[name]
                    self.bounds(screen)
                    for btn in descendants(screen):
                        if isinstance(btn, ctk.CTkButton):
                            self.assertTrue(btn.winfo_ismapped(), btn.cget("text"))
                    if name == "dept":
                        for btn in screen.nav_buttons.values():
                            tap(btn)
                            self.app.update()
                            label = screen.section_body
                            self.assertGreaterEqual(label.winfo_height(), label.winfo_reqheight())
                    self.app.go_home()
                tap(home.cards["checkin"])
                visit = self.app.screens["checkin"]
                self.bounds(visit)
                self.assertEqual(len(visit.roles), 5)
                tap(visit.roles["Parent"])
                self.bounds(visit)
                self.type_on_pad(visit.s2_name, "Test")
                self.type_on_pad(visit.s2_phone, "0123456789", True)
                self.type_on_pad(visit.s2_roll, "AB123")
                self.type_on_pad(visit.s2_purpose, "Meeting")
                tap(visit.s2_continue)
                self.bounds(visit)
                self.assertEqual(visit.step, 3)
                self.app.api.request_parent_otp.return_value = {"ok": True}
                tap(visit.s3_send_btn)
                self.assertEqual(visit.s3_send_btn.cget("state"), "disabled")
                self.app.api.verify_parent_otp.return_value = {"ok": True, "data": {"verification_token": "test"}}
                self.type_on_pad(visit.s3_otp_entry, "012345", True)
                tap(visit.s3_verify_btn)
                self.assertFalse(visit.s3_otp_entry.get())
                self.assertEqual(visit.step, 4)
                self.bounds(visit)
                self.assertIn("IST", visit.s4_office.cget("text"))
                self.app.api.log_visit.return_value = {"ok": True, "data": {"visit_id": 1, "receipt": "ticket"}}
                tap(visit.s4_submit_btn)
                self.bounds(visit)
                self.assertEqual(visit.step, 5)
                self.assertFalse(visit.s2_name.get())
                self.assertTrue(visit._receipt_timer)
                self.app.go_home()
                self.assertFalse(visit._receipt)
                self.assertFalse(visit.s2_phone.get())

    def test_private_and_voice(self):
        self.app.navigate_to("ai")
        ai = self.app.screens["ai"]
        ai.start_listening()
        late = self.app.voice.listen_once.call_args.args[0]
        tap(ai.speak_btn)
        late("late question", None)
        ai._send_query("Show my attendance")
        self.bounds(ai)
        self.assertTrue(ai._private)
        self.bounds(ai.chat_scroll)
        entries = [w for w in descendants(ai.chat_scroll) if isinstance(w, ctk.CTkEntry)]
        self.assertEqual(len(entries), 3)
        for entry, value, masked in zip(entries, ("AB12", "0123456789"), (False, True)):
            self.type_on_pad(entry, value, masked)
        self.app.api.request_parent_otp.return_value = {"ok": True}
        self.app.api.verify_parent_otp.return_value = {"ok": True, "data": {"verified": True}}
        with patch("ui.ai_screen.threading.Thread", side_effect=lambda target, daemon: MagicMock(start=target)):
            tap(ai._private_codes.send)
            self.app.update()
            self.type_on_pad(entries[2], "123456", True)
            tap(ai._private_codes.verify)
            self.app.update()
        self.app.api.verify_parent_otp.assert_called_once()
        self.app.rag.chat.assert_not_called()
        self.app.voice.speak.assert_not_called()
        self.assertIsNone(ai._private_codes)
        tap(ai.clear_btn)
        self.assertFalse(ai._private)
        ai._send_query("I want to meet the HOD")
        self.assertEqual(self.app._current_screen, "checkin")
        self.app.api.log_visit.assert_not_called()

    def test_public_guide_source_is_visible_and_silent(self):
        self.app.navigate_to("ai")
        ai = self.app.screens["ai"]
        directory = Path(__file__).resolve().parent.parent / "knowledge_base"
        with patch.dict(os.environ, GEMINI_API_KEY=""):
            guide = AcademicRAGEngine(directory, public_files=["department_faq.txt"], use_vectors=False)
        with patch.object(ai, "rag", guide), patch("ui.ai_screen.threading.Thread",
                                                   side_effect=lambda target, daemon: MagicMock(start=target)):
            ai.session_id = guide.new_session()
            ai._send_query("Where can I pay my fees?")
            self.app.update()
            labels = [w.cget("text") for w in descendants(ai.chat_scroll) if isinstance(w, ctk.CTkLabel)]
            self.assertTrue(any("Office Routing Guide" in label for label in labels))
            spoken = self.app.voice.speak.call_args.args[0]
            self.assertIn("Accounts & Finance", spoken)
            self.assertNotIn("Office Routing Guide", spoken)
            ai.new_conversation()
            self.app.update()
            self.assertFalse(guide.source_for(ai.session_id))

    def test_conversation_controls_and_timeout(self):
        self.app.navigate_to("ai")
        ai = self.app.screens["ai"]
        self.type_on_pad(ai.entry, "Hello")
        self.app.rag.chat.return_value = "Welcome"
        with patch("ui.ai_screen.threading.Thread", side_effect=lambda target, daemon: MagicMock(start=target)):
            tap(ai.send_btn)
            self.app.update()
        self.app.rag.chat.assert_called_once()
        self.assertTrue(ai._speaking)
        done = self.app.voice.speak.call_args.kwargs["on_done"]
        tap(ai.speak_btn)
        self.assertFalse(ai._speaking)
        done()
        self.app.update()
        self.app.voice.listen_once.assert_not_called()
        tap(ai.audio_btn)
        self.assertFalse(ai.read_aloud)
        with patch("ui.ai_screen.threading.Thread"):
            tap(ai.shortcuts["Fees"])
        sid = ai.session_id
        self.assertTrue(ai._thinking)
        ai.after_cancel(ai._reply_timer)
        ai._timeout(sid)
        self.assertNotEqual(ai.session_id, sid)
        self.assertEqual(ai.entry.cget("state"), "normal")
        ai._on_reply("Late reply", sid)
        self.app.voice.speak.assert_called_once()

    def test_wrong_code_and_change_role(self):
        self.app.navigate_to("checkin")
        visit = self.app.screens["checkin"]
        tap(visit.roles["Student"])
        for entry, value in ((visit.s2_purpose, "Meeting"), (visit.s2_phone, "0123456789"),
                             (visit.s2_name, "Test"), (visit.s2_roll, "TEST")):
            entry.insert(0, value)
        tap(visit.s2_continue)
        self.app.api.request_parent_otp.return_value = {"ok": True}
        tap(visit.s3_send_btn)
        self.app.api.verify_parent_otp.return_value = {"ok": False, "status": 401}
        visit.s3_otp_entry.insert(0, "123456")
        tap(visit.s3_verify_btn)
        self.assertEqual(visit.step, 3)
        self.assertEqual(visit.s3_verify_btn.cget("state"), "normal")
        self.assertFalse(visit.s3_otp_entry.get())
        visit._handle_back()
        visit._handle_back()
        self.assertIsNone(visit.codes.timer)
        for role in ("Guest", "Faculty", "Alumni"):
            tap(visit.roles[role])
            self.assertFalse(visit.s2_roll.get())
            visit.s2_phone.insert(0, "1234567890")
            tap(visit.s2_continue)
            self.assertEqual(visit.step, 4)
            self.assertIsNone(visit.verification_token)
            visit._handle_back()
            visit._handle_back()
        self.app.api.request_parent_otp.assert_called_once()

    def test_idle_discards_uncommitted_input(self):
        self.app.navigate_to("checkin")
        visit = self.app.screens["checkin"]
        tap(visit.roles["Alumni"])
        self.app.update()
        self.assertFalse(visit.s2_roll.winfo_ismapped())
        visit.s2_name._entry.event_generate("<ButtonRelease-1>")
        self.app.keyboard.press("T")
        self.app._last_activity -= kiosk_ui.IDLE_TIMEOUT_SECONDS + 1
        self.app._check_idle_timeout()
        self.app.update()
        self.assertEqual(self.app._current_screen, "home")
        self.assertIsNone(self.app.keyboard.target)
        self.assertFalse(self.app.keyboard.input.get())
