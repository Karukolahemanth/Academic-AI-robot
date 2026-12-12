import os
import threading
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import customtkinter as ctk

from api_client import KioskAPIClient
from rag_engine import AcademicRAGEngine
from voice_engine import VoiceEngine

# Load .env from raspberry_pi_kiosk folder
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class AcademicKioskApp(ctk.CTk):
    """Touchscreen Kiosk UI for Raspberry Pi 4 (AcademicFlow-AI)."""

    def __init__(self):
        super().__init__()

        self.dept_name = os.getenv("DEPARTMENT_NAME", "CSM Department - ANITS")
        self.api = KioskAPIClient()
        self.rag = AcademicRAGEngine(
            kb_dir=str(BASE_DIR / "knowledge_base"),
            persist_dir=str(BASE_DIR / "chroma_db"),
        )
        self.voice = VoiceEngine()
        self.hod_status = {
            "is_available": False,
            "status_message": "Checking HOD status...",
            "estimated_return_time": None,
        }

        self.title(f"AcademicFlow-AI Kiosk — {self.dept_name}")
        self.geometry("1024x600")
        self.minsize(800, 480)
        if os.getenv("KIOSK_FULLSCREEN", "false").lower() == "true":
            self.attributes("-fullscreen", True)
        else:
            self.lift()
            self.attributes("-topmost", True)
            self.after(400, lambda: self.attributes("-topmost", False))

        self._build_header()
        self._build_tabs()
        self._refresh_hod_status()
        self._update_clock()

    # ── Header / Live HOD Status Banner ───────────────────────────────────────
    def _build_header(self):
        header = ctk.CTkFrame(self, corner_radius=12, fg_color="#111827")
        header.pack(fill="x", padx=14, pady=(12, 8))

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", padx=16, pady=10)

        ctk.CTkLabel(
            left,
            text="🤖 AcademicFlow-AI Kiosk",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(anchor="w")

        self.clock_label = ctk.CTkLabel(
            left,
            text=self.dept_name,
            font=ctk.CTkFont(size=13),
            text_color="#9CA3AF",
        )
        self.clock_label.pack(anchor="w")

        right = ctk.CTkFrame(header, corner_radius=10, fg_color="#1F2937")
        right.pack(side="right", padx=16, pady=10)

        self.status_badge = ctk.CTkLabel(
            right,
            text="● CHECKING...",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#FBBF24",
            padx=14,
            pady=4,
        )
        self.status_badge.pack(anchor="e")

        self.status_msg_label = ctk.CTkLabel(
            right,
            text="Connecting to backend...",
            font=ctk.CTkFont(size=12),
            text_color="#D1D5DB",
            padx=14,
        )
        self.status_msg_label.pack(anchor="e", pady=(0, 6))

    # ── Main Tabs ─────────────────────────────────────────────────────────────
    def _build_tabs(self):
        self.tabs = ctk.CTkTabview(self, corner_radius=12)
        self.tabs.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.tab_ai = self.tabs.add("🎙️ AI Assistant")
        self.tab_checkin = self.tabs.add("📝 Visitor Check-In")

        self._build_ai_tab()
        self._build_checkin_tab()

    # ── Tab 1: AI Voice & RAG Assistant ───────────────────────────────────────
    def _build_ai_tab(self):
        # Quick FAQ buttons
        faq_bar = ctk.CTkFrame(self.tab_ai, fg_color="transparent")
        faq_bar.pack(fill="x", padx=10, pady=(4, 6))

        faqs = [
            "Is HOD available?",
            "Where to pay fees?",
            "Bonafide certificate?",
            "Attendance policy?",
        ]
        for q in faqs:
            ctk.CTkButton(
                faq_bar,
                text=q,
                height=34,
                corner_radius=16,
                fg_color="#1E293B",
                hover_color="#334155",
                command=lambda text=q: self._handle_ai_query(text),
            ).pack(side="left", padx=4)

        # Chat history box
        self.chat_box = ctk.CTkTextbox(
            self.tab_ai, font=ctk.CTkFont(size=14), wrap="word", state="disabled"
        )
        self.chat_box.pack(fill="both", expand=True, padx=10, pady=6)
        self._append_chat(
            "Assistant",
            "Welcome to the CSM Department! Ask me any academic query by voice or text, or switch to 'Visitor Check-In' to meet the HOD.",
        )

        # Input bar
        input_bar = ctk.CTkFrame(self.tab_ai, fg_color="transparent")
        input_bar.pack(fill="x", padx=10, pady=(4, 8))

        self.ai_entry = ctk.CTkEntry(
            input_bar,
            placeholder_text="Ask a question (e.g., Where do I get a bonafide certificate?)",
            height=44,
            font=ctk.CTkFont(size=14),
        )
        self.ai_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ai_entry.bind("<Return>", lambda _: self._on_send_text())

        self.speak_btn = ctk.CTkButton(
            input_bar,
            text="🎤 Speak",
            width=110,
            height=44,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#059669",
            hover_color="#047857",
            command=self._on_voice_click,
        )
        self.speak_btn.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            input_bar,
            text="Send",
            width=95,
            height=44,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_send_text,
        ).pack(side="left")

    def _append_chat(self, sender: str, message: str):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"{sender}: {message}\n\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def _on_send_text(self):
        query = self.ai_entry.get().strip()
        if not query:
            return
        self.ai_entry.delete(0, "end")
        self._handle_ai_query(query)

    def _handle_ai_query(self, query: str):
        self._append_chat("Visitor", query)

        def _worker():
            answer = self.rag.ask(query, self.hod_status)
            self.after(0, lambda: self._on_ai_response(answer))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_ai_response(self, answer: str):
        self._append_chat("Assistant", answer)
        self.voice.speak(answer)

    def _on_voice_click(self):
        self.speak_btn.configure(state="disabled", text="Listening...")

        def _on_transcribed(text, err):
            def _ui():
                self.speak_btn.configure(state="normal", text="🎤 Speak")
                if err:
                    self._append_chat("System", err)
                elif text:
                    self._handle_ai_query(text)

            self.after(0, _ui)

        self.voice.listen_once(_on_transcribed)

    # ── Tab 2: Visitor Check-In Form ──────────────────────────────────────────
    def _build_checkin_tab(self):
        container = ctk.CTkScrollableFrame(self.tab_checkin, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=8)

        ctk.CTkLabel(
            container,
            text="Register Your Visit to the HOD Office",
            font=ctk.CTkFont(size=18, weight="bold"),
        ).pack(anchor="w", pady=(0, 10))

        # Role selector
        ctk.CTkLabel(container, text="Visitor Role *", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        self.role_var = ctk.StringVar(value="Parent")
        self.role_seg = ctk.CTkSegmentedButton(
            container,
            values=["Parent", "Student", "Faculty", "Guest"],
            variable=self.role_var,
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_role_change,
        )
        self.role_seg.pack(fill="x", pady=(4, 10))

        # Name & Contact
        row1 = ctk.CTkFrame(container, fg_color="transparent")
        row1.pack(fill="x", pady=4)

        col1 = ctk.CTkFrame(row1, fg_color="transparent")
        col1.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(col1, text="Full Name *", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        self.name_entry = ctk.CTkEntry(col1, height=40, placeholder_text="Enter your full name")
        self.name_entry.pack(fill="x", pady=4)

        col2 = ctk.CTkFrame(row1, fg_color="transparent")
        col2.pack(side="left", fill="x", expand=True, padx=(8, 0))
        ctk.CTkLabel(col2, text="Contact Number *", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        self.contact_entry = ctk.CTkEntry(col2, height=40, placeholder_text="e.g. 9876543210")
        self.contact_entry.pack(fill="x", pady=4)

        # Student Roll Number (shown for Parent / Student)
        self.roll_frame = ctk.CTkFrame(container, fg_color="transparent")
        self.roll_frame.pack(fill="x", pady=4)
        ctk.CTkLabel(
            self.roll_frame,
            text="Student Roll Number * (Required for Parent / Student)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w")
        self.roll_entry = ctk.CTkEntry(
            self.roll_frame, height=40, placeholder_text="e.g. A22126551001"
        )
        self.roll_entry.pack(fill="x", pady=4)

        # Purpose
        self.purpose_label = ctk.CTkLabel(container, text="Purpose of Visit *", font=ctk.CTkFont(size=13, weight="bold"))
        self.purpose_label.pack(anchor="w", pady=(4, 0))
        self.purpose_entry = ctk.CTkEntry(
            container, height=40, placeholder_text="Briefly describe why you want to meet the HOD"
        )
        self.purpose_entry.pack(fill="x", pady=4)

        # Submit + Feedback
        self.submit_btn = ctk.CTkButton(
            container,
            text="✅ Submit Check-In",
            height=46,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._submit_checkin,
        )
        self.submit_btn.pack(fill="x", pady=(12, 8))

        self.checkin_feedback = ctk.CTkLabel(
            container, text="", font=ctk.CTkFont(size=14, weight="bold"), wraplength=720
        )
        self.checkin_feedback.pack(anchor="w", pady=4)

    def _on_role_change(self, role: str):
        if role in ("Parent", "Student"):
            self.roll_frame.pack(fill="x", pady=4, before=self.purpose_label)
        else:
            self.roll_frame.pack_forget()

    def _submit_checkin(self):
        role = self.role_var.get()
        name = self.name_entry.get().strip()
        contact = self.contact_entry.get().strip()
        roll = self.roll_entry.get().strip()
        purpose = self.purpose_entry.get().strip()

        if not name or not contact or not purpose:
            self.checkin_feedback.configure(
                text="Please fill in Name, Contact, and Purpose.", text_color="#F87171"
            )
            return

        if role in ("Parent", "Student") and not roll:
            self.checkin_feedback.configure(
                text="Student Roll Number is required for Parents and Students.",
                text_color="#F87171",
            )
            return

        self.submit_btn.configure(state="disabled", text="Submitting...")

        def _worker():
            res = self.api.log_visit(
                role=role,
                name=name,
                contact=contact,
                purpose=purpose,
                student_id=roll if role in ("Parent", "Student") else None,
            )
            self.after(0, lambda: self._on_checkin_done(res, name))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_checkin_done(self, res: dict, visitor_name: str):
        self.submit_btn.configure(state="normal", text="✅ Submit Check-In")
        if res.get("ok"):
            data = res["data"]
            visit_id = data.get("visit_id")
            avail = "available now" if data.get("hod_available") else "currently unavailable"
            msg = (
                f"Check-in confirmed! Ticket #{visit_id}. "
                f"HOD is {avail} ({data.get('status_message', '')})."
            )
            self.checkin_feedback.configure(text=msg, text_color="#34D399")
            self.voice.speak(f"Thank you {visitor_name}. Your visit has been logged as ticket number {visit_id}.")
            self.name_entry.delete(0, "end")
            self.contact_entry.delete(0, "end")
            self.roll_entry.delete(0, "end")
            self.purpose_entry.delete(0, "end")
        else:
            self.checkin_feedback.configure(
                text=f"Error: {res.get('error', 'Failed to log visit')}",
                text_color="#F87171",
            )

    # ── Background Polling & Clock ────────────────────────────────────────────
    def _refresh_hod_status(self):
        def _worker():
            res = self.api.get_hod_status()
            self.after(0, lambda: self._apply_hod_status(res))

        threading.Thread(target=_worker, daemon=True).start()
        self.after(10000, self._refresh_hod_status)

    def _apply_hod_status(self, res: dict):
        data = res.get("data", {})
        self.hod_status = data
        if not res.get("ok"):
            self.status_badge.configure(text="● OFFLINE", text_color="#F87171")
            self.status_msg_label.configure(text="Cannot reach AcademicFlow-AI server")
            return

        if data.get("is_available"):
            self.status_badge.configure(text="● HOD AVAILABLE", text_color="#34D399")
        else:
            self.status_badge.configure(text="● HOD UNAVAILABLE", text_color="#F87171")

        msg = data.get("status_message") or "No status message"
        ret = data.get("estimated_return_time")
        if ret and not data.get("is_available"):
            msg = f"{msg} (Est. return: {ret})"
        self.status_msg_label.configure(text=msg)

    def _update_clock(self):
        now = datetime.now().strftime("%d %b %Y  |  %I:%M %p")
        self.clock_label.configure(text=f"{self.dept_name}   •   {now}")
        self.after(15000, self._update_clock)


if __name__ == "__main__":
    app = AcademicKioskApp()
    app.mainloop()
