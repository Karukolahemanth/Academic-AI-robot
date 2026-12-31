import os
import threading
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import customtkinter as ctk

from api_client import KioskAPIClient
from rag_engine import AcademicRAGEngine
from voice_engine import VoiceEngine
from ui.theme import BG_DARK, IST
from ui.touch import TouchKeyboard
from ui.home_screen import HomeScreen
from ui.ai_screen import AIAssistantScreen
from ui.checkin_screen import VisitorCheckInScreen
from ui.hod_screen import HODAvailabilityScreen
from ui.dept_screen import DepartmentInfoScreen

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

IDLE_TIMEOUT_SECONDS = int(os.getenv("KIOSK_IDLE_TIMEOUT", "90"))


class AcademicKioskApp(ctk.CTk):
    """
    Main Smart Campus Kiosk orchestrator for Raspberry Pi 4 (1024x600).
    Manages screen navigation, live HOD status polling, and idle timeout.
    """

    def __init__(self):
        super().__init__()

        self.dept_name = os.getenv("DEPARTMENT_NAME", "CSM Department - ANITS")
        self.api = KioskAPIClient()
        self.rag = AcademicRAGEngine(
            kb_dir=str(BASE_DIR / "knowledge_base"),
            persist_dir=str(BASE_DIR / "chroma_db"),
            api_client=self.api,
        )
        self.voice = VoiceEngine()

        self._poll_inflight = False
        self._status_ok = False
        self._hod_status = {
            "is_available": False,
            "status_message": "Connecting to server...",
            "estimated_return_time": None,
        }
        self._history = []
        self._current_screen = "home"
        self._last_activity = time.monotonic()

        self.title(f"AcademicFlow AI – Smart Campus Kiosk ({self.dept_name})")
        self.geometry("1024x600")
        self.minsize(800, 480)
        self.configure(fg_color=BG_DARK)

        if os.getenv("KIOSK_FULLSCREEN", "false").lower() == "true":
            self.attributes("-fullscreen", True)
        self.bind("<Escape>", lambda _: self.attributes("-fullscreen", False))

        # Track user activity globally for idle timeout
        self.bind_all("<Button-1>", lambda _: self.record_activity())
        self.bind_all("<Key>", lambda _: self.record_activity())

        # Build screens
        self.screens = {
            "home": HomeScreen(
                self,
                dept_name=self.dept_name,
                on_navigate=self.navigate_to,
                on_voice_start=self._start_voice_from_home,
            ),
            "ai": AIAssistantScreen(
                self,
                api=self.api,
                rag=self.rag,
                on_checkin=lambda: self.navigate_to("checkin", push_history=False),
                voice=self.voice,
                on_home=self.go_home,
                on_back=self.go_back,
                on_activity=self.record_activity,
            ),
            "checkin": VisitorCheckInScreen(
                self,
                api=self.api,
                voice=self.voice,
                on_home=self.go_home,
                on_back=self.go_back,
                on_activity=self.record_activity,
            ),
            "hod": HODAvailabilityScreen(
                self,
                dept_name=self.dept_name,
                on_refresh=self.refresh_hod_now,
                on_checkin=lambda: self.navigate_to("checkin", push_history=False),
                on_home=self.go_home,
                on_back=self.go_back,
            ),
            "dept": DepartmentInfoScreen(
                self,
                on_home=self.go_home,
                on_back=self.go_back,
                on_activity=self.record_activity,
            ),
        }

        self.keyboard = TouchKeyboard(self)
        self.idle_notice = ctk.CTkButton(self, height=60, width=340, command=self.record_activity,
                                         font=ctk.CTkFont(size=17, weight="bold"))
        self.navigate_to("home", push_history=False)
        self._poll_hod_status()
        self._tick_clock()
        self._check_idle_timeout()

    # ── Navigation ────────────────────────────────────────────────────────────
    def navigate_to(self, name: str, push_history: bool = True):
        self.record_activity()
        if name != self._current_screen:
            self.keyboard.dismiss()
            if self._current_screen == "ai" or name == "home":
                self.screens["ai"].new_conversation()
            if self._current_screen == "checkin" or name == "home":
                self.screens["checkin"].reset_wizard()
        if name == "home":
            self._history.clear()
        elif push_history and self._current_screen != name:
            self._history.append(self._current_screen)

        for key, frame in self.screens.items():
            if key == name:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        self._current_screen = name
        self._broadcast_status()

    def go_home(self):
        self._history.clear()
        self.navigate_to("home", push_history=False)

    def go_back(self):
        if self._history:
            prev = self._history.pop()
            self.navigate_to(prev, push_history=False)
        else:
            self.go_home()

    def _start_voice_from_home(self):
        self.navigate_to("ai")
        self.screens["ai"].start_listening()

    # ── Idle Timeout ──────────────────────────────────────────────────────────
    def record_activity(self):
        if hasattr(self, 'idle_notice'):
            self.idle_notice.place_forget()
        self._last_activity = time.monotonic()

    def _check_idle_timeout(self):
        if self._current_screen != "home":
            elapsed = time.monotonic() - self._last_activity
            if elapsed >= IDLE_TIMEOUT_SECONDS:
                self.go_home()
            elif elapsed >= max(1, IDLE_TIMEOUT_SECONDS - 15):
                seconds = IDLE_TIMEOUT_SECONDS - int(elapsed)
                self.idle_notice.configure(text=f"Clearing in {seconds}s · Tap to continue")
                self.idle_notice.place(relx=0.5, rely=0.5, anchor="center")
                self.idle_notice.lift()
        self.after(1000, self._check_idle_timeout)

    # ── Live HOD Status & Clock ───────────────────────────────────────────────
    def refresh_hod_now(self):
        self.record_activity()
        self._request_status()

    def _request_status(self):
        if not self._poll_inflight:
            self._poll_inflight = True
            threading.Thread(target=self._fetch_hod_worker, daemon=True).start()

    def _poll_hod_status(self):
        self._request_status()
        self.after(10000, self._poll_hod_status)

    def _fetch_hod_worker(self):
        res = self.api.get_hod_status()
        self.after(0, lambda: self._apply_hod_status(res))

    def _apply_hod_status(self, res: dict):
        self._poll_inflight = False
        self._status_ok = bool(res.get("ok"))
        self._hod_status = dict(res.get("data", {}))
        if self._status_ok:
            self._hod_status["checked_at"] = datetime.now(IST).strftime("%I:%M:%S %p IST")
        self._broadcast_status()

    def _tick_clock(self):
        self._broadcast_status()
        self.after(15000, self._tick_clock)

    def _broadcast_status(self):
        clock_text = datetime.now(IST).strftime("%d %b  ·  %I:%M %p IST")
        screen = self.screens.get(self._current_screen)
        if screen and hasattr(screen, "update_status"):
            screen.update_status(self._status_ok, self._hod_status, clock_text)


if __name__ == "__main__":
    app = AcademicKioskApp()
    app.mainloop()
