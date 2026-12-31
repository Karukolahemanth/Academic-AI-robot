import os
import threading
import customtkinter as ctk
from ui.touch import attach_keyboard, mobile_digits, valid_code
from ui.verification import CodeWindow
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_CYAN,
    BG_CARD,
    BG_CARD_HOVER,
    BG_DARK,
    BG_SURFACE,
    BORDER_SUBTLE,
    SUCCESS,
    TEXT_CYAN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TopNavBar,
    WARNING,
)


class AIAssistantScreen(ctk.CTkFrame):
    """Interactive multi-turn conversational AI screen with session isolation & voice."""

    def __init__(self, master, api, rag, voice, on_home, on_back, on_activity, on_checkin):
        super().__init__(master, fg_color=BG_DARK)
        self.api, self.rag, self.voice = api, rag, voice
        self.on_activity, self.on_checkin = on_activity, on_checkin
        self.session_id = self.rag.new_session()
        self._private = self._thinking = self._listening = self._speaking = False
        self._private_codes = self._reply_timer = None
        self._voice_turn = 0
        self._hod_status = {}
        self.navbar = TopNavBar(self, title="Ask the assistant", on_home=on_home, on_back=on_back)
        self.navbar.pack(fill="x", padx=16, pady=(8, 6))

        bar = ctk.CTkFrame(self, fg_color=BG_SURFACE)
        bar.pack(fill="x", padx=16, pady=(0, 6))
        self.state_label = ctk.CTkLabel(bar, text="Microphone off", text_color=TEXT_CYAN)
        self.state_label.pack(side="left", padx=10)
        self.clear_btn = ctk.CTkButton(bar, text="New conversation", height=44, width=150,
                                       command=self.new_conversation)
        self.clear_btn.pack(side="right", padx=3)
        self.auto_listen_var = ctk.BooleanVar(value=self._auto_default())
        self.auto_btn = ctk.CTkButton(bar, height=44, width=130, command=self._toggle_auto)
        self.auto_btn.pack(side="right", padx=3)
        self.read_aloud = self.voice.can_speak
        self.audio_btn = ctk.CTkButton(bar, height=44, width=115, command=self._toggle_audio)
        self.audio_btn.pack(side="right", padx=3)
        self._audio_labels()

        chips = ctk.CTkFrame(self, fg_color="transparent")
        chips.pack(fill="x", padx=13, pady=(0, 6))
        self.shortcuts = {}
        actions = [
            ("Private results", self._private_results),
            ("Visitor check-in", on_checkin),
            ("HOD status", lambda: self._send_query("Is the HOD available?")),
            ("Fees", lambda: self._send_query("Where can I pay my fees?")),
            ("Certificates", lambda: self._send_query("How can I get a Bonafide Certificate?")),
            ("Contact", lambda: self._send_query("How can I contact the department?")),
        ]
        for title, action in actions:
            button = ctk.CTkButton(chips, text=title, height=46, width=80, command=action,
                                   fg_color=ACCENT_BLUE if title == "Private results" else BG_CARD_HOVER)
            button.pack(side="left", fill="x", expand=True, padx=3)
            self.shortcuts[title] = button

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=16, pady=(6, 10))
        self.entry = ctk.CTkEntry(bar, height=48, placeholder_text="Public questions only")
        self.entry.pack(side="left", fill="x", expand=True)
        attach_keyboard(self.entry, "Public question · Leave out all personal details and codes", limit=500)
        self.entry.bind("<Return>", lambda _: self._on_send_click())
        self.send_btn = ctk.CTkButton(bar, text="Send", height=48, width=88, command=self._on_send_click)
        self.send_btn.pack(side="left", padx=6)
        self.speak_btn = ctk.CTkButton(bar, text="Speak", height=48, width=90, fg_color="#047857",
                                       command=self._mic_action)
        self.speak_btn.pack(side="left")
        for title, direction in (("Up", -1), ("Down", 1)):
            ctk.CTkButton(bar, text=title, height=48, width=70, fg_color=BG_CARD_HOVER,
                          command=lambda d=direction: self.chat_scroll._parent_canvas.yview_scroll(d, "pages")
                          ).pack(side="left", padx=(6, 0))
        self.chat_scroll = ctk.CTkScrollableFrame(self, fg_color=BG_SURFACE, corner_radius=12)
        self.chat_scroll.pack(fill="both", expand=True, padx=16)
        self._show_welcome_bubble()

    def _show_welcome_bubble(self):
        self._add_bubble("Assistant", "How can I help? Ask about the department or tap Visitor check-in "
                         "to request a meeting. For marks and attendance, tap Private results.\n"
                         "Voice uses online recognition. Keep personal details and codes out of chat and speech.")

    def _auto_default(self):
        return self.voice.can_speak and os.getenv("AUTO_LISTEN_AFTER_SPEAK", "false").lower() == "true"

    def _audio_labels(self):
        for button in (self.audio_btn, self.auto_btn):
            button.configure(state="disabled" if self._private or not self.voice.can_speak else "normal")
        self.audio_btn.configure(text="Read aloud " + ("on" if self.read_aloud else "off"))
        self.auto_btn.configure(text="Auto-listen " + ("on" if self.auto_listen_var.get() else "off"))

    def _toggle_auto(self):
        self.auto_listen_var.set(not self.auto_listen_var.get())
        if self.auto_listen_var.get():
            self.read_aloud = True
        elif self._listening:
            self._stop_audio()
        self._audio_labels()

    def _toggle_audio(self):
        self.read_aloud = not self.read_aloud
        if not self.read_aloud:
            self.auto_listen_var.set(False)
            if self._speaking or self._listening:
                self._stop_audio()
        self._audio_labels()

    def _add_bubble(self, sender: str, text: str, source=""):
        is_user = sender == "Visitor"
        row = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=5)

        bubble = ctk.CTkFrame(
            row,
            fg_color=ACCENT_BLUE if is_user else BG_CARD,
            corner_radius=14,
            border_width=0 if is_user else 1,
            border_color=BORDER_SUBTLE,
        )
        bubble.pack(side="right" if is_user else "left", padx=4)

        header_text = (
            "You"
            if is_user
            else ("Assistant" if sender == "Assistant" else "Kiosk")
        )
        if isinstance(source, str) and source:
            header_text += "   ·   " + source
        ctk.CTkLabel(
            bubble,
            text=header_text, wraplength=620, justify="left",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#DBEAFE" if is_user else TEXT_CYAN,
        ).pack(anchor="w", padx=12, pady=(8, 0))

        ctk.CTkLabel(
            bubble,
            text=text,
            font=ctk.CTkFont(size=14),
            text_color=TEXT_PRIMARY,
            justify="left",
            wraplength=680,
        ).pack(anchor="w", padx=12, pady=(2, 10))

        session = self.session_id
        self.after(60, lambda: self._scroll_bottom() if self.session_id == session and not self._private else None)

    def _scroll_bottom(self):
        try:
            self.chat_scroll._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def _on_send_click(self):
        query = self.entry.get().strip()
        if query and not (self._thinking or self._listening or self._private):
            self.entry.delete(0, "end")
            self._send_query(query)

    def _send_query(self, query, channel="text"):
        if self._thinking or self._private or self._listening:
            return
        if self.rag.requires_private_entry(query):
            self._private_results()
            return
        if self.rag.visit_intent(query):
            self.on_checkin()
            return
        self.on_activity()
        self._stop_audio()
        if len(query) > 500:
            self._add_bubble("System", "Please ask a shorter question (up to 500 characters).")
            return
        self._add_bubble("Visitor", query)
        self._thinking = True
        self.state_label.configure(text="Finding an answer…")
        for control in (self.send_btn, self.speak_btn, self.entry):
            control.configure(state="disabled")
        active_sid, status = self.session_id, self._hod_status

        def worker():
            try:
                reply = self.rag.chat(query, status, session_id=active_sid, channel=channel)
            except Exception:
                reply = "The assistant is unavailable. You can still use Visitor check-in."
            self.after(0, lambda: self._on_reply(reply, active_sid))

        self._reply_timer = self.after(25000, lambda: self._timeout(active_sid))
        threading.Thread(target=worker, daemon=True).start()

    def _timeout(self, sid):
        if sid != self.session_id or not self._thinking:
            return
        self._reply_timer = None
        self.session_id = self.rag.reset_chat(sid)
        self._thinking = False
        self._stop_audio()
        self._add_bubble("System", "The assistant timed out. Please ask again in this new conversation.")

    def _on_reply(self, reply, reply_sid):
        if reply_sid != self.session_id or self._private or not self._thinking:
            return
        self.after_cancel(self._reply_timer)
        self._reply_timer = None
        self._thinking = False
        self._stop_audio()
        self._add_bubble("Assistant", reply, source=self.rag.source_for(reply_sid))
        if not self.read_aloud or not self.voice.can_speak:
            return
        self._speaking = True
        self.speak_btn.configure(text="Stop", fg_color="#B45309")
        self.state_label.configure(text="Reading aloud")
        turn = self._voice_turn

        def finished():
            if turn != self._voice_turn or reply_sid != self.session_id or self._private:
                return
            self._stop_audio()
            if not self.voice.can_speak:
                self.read_aloud = False
                self.auto_listen_var.set(False)
                self._audio_labels()
            elif self.auto_listen_var.get() and self.winfo_ismapped() and not self.winfo_toplevel().keyboard.target:
                self.start_listening()

        self.voice.speak(reply, on_done=lambda: self.after(0, finished))

    def _stop_audio(self):
        self._voice_turn += 1
        self.voice.cancel()
        self._listening = self._speaking = False
        self.speak_btn.configure(text="Speak", fg_color="#047857")
        self.state_label.configure(text="Microphone off", text_color=TEXT_CYAN)
        for control in (self.send_btn, self.speak_btn, self.entry):
            control.configure(state="normal")

    def _mic_action(self):
        if self._speaking or self._listening:
            self._stop_audio()
        else:
            self.start_listening()

    def start_listening(self):
        if self._listening or self._thinking or self._private or self.winfo_toplevel().keyboard.target:
            return
        self.on_activity()
        self._stop_audio()
        self._listening = True
        self.speak_btn.configure(text="Stop", fg_color="#B45309")
        self.state_label.configure(text="Listening · Public questions only")
        self.send_btn.configure(state="disabled")
        self.entry.configure(state="disabled")
        turn = self._voice_turn

        def heard(text, err):
            if turn != self._voice_turn or self._private:
                return
            self._stop_audio()
            if err:
                self._add_bubble("System", err)
            elif text:
                self._send_query(text, channel="voice")

        self.voice.listen_once(lambda text, err: self.after(0, lambda: heard(text, err)))

    def _private_results(self):
        """Keep verification and the resulting card outside chat, speech and the model."""
        if self._private:
            return
        self.new_conversation()
        self._private = True
        self.read_aloud = False
        self.clear_btn.configure(text="End private session")
        for button in self.shortcuts.values():
            button.configure(state="disabled")
        self.auto_listen_var.set(False)
        self._audio_labels()
        self.state_label.configure(text="Private entry • Microphone off", text_color=TEXT_CYAN)
        self.entry.configure(state="disabled")
        self.send_btn.configure(state="disabled")
        self.speak_btn.configure(state="disabled")
        for child in self.chat_scroll.winfo_children():
            child.destroy()
        session = self.session_id
        panel = ctk.CTkFrame(self.chat_scroll, fg_color=BG_CARD)
        panel.pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(panel, text="Private marks and attendance • Enter details on screen only",
                     font=ctk.CTkFont(size=15, weight="bold")).pack(pady=8)
        fields = ctk.CTkFrame(panel, fg_color="transparent")
        fields.pack(fill="x", padx=8)
        roll = ctk.CTkEntry(fields, placeholder_text="Roll number", height=44)
        phone = ctk.CTkEntry(fields, placeholder_text="Registered mobile", height=44)
        code = ctk.CTkEntry(fields, placeholder_text="6-digit code", show="*", height=44)
        for field in (roll, phone, code):
            field.pack(side="left", fill="x", expand=True, padx=4)
        message = ctk.CTkLabel(panel, text="Use the student's or parent's registered mobile number.")
        message.pack(pady=6)
        actions = ctk.CTkFrame(panel, fg_color="transparent")
        actions.pack(pady=(0, 10))

        def submit(verify):
            if session != self.session_id or not self._private or self._private_codes is not codes:
                return
            self.on_activity()
            student = roll.get().strip()
            mobile = mobile_digits(phone.get())
            otp = code.get().strip()
            if not 1 <= len(student) <= 20 or not mobile:
                message.configure(text="Enter the roll number and registered 10-digit mobile.", text_color=WARNING)
                return
            if verify and not valid_code(otp):
                message.configure(text="Enter all six digits.", text_color=WARNING)
                return
            if not codes.begin(verify):
                return
            code.delete(0, "end")
            for control in (roll, phone, code):
                control.configure(state="disabled")

            def done(result):
                if session != self.session_id or not self._private:
                    return
                if verify and result.get("ok") and result["data"].get("verified"):
                    codes.reset()
                    self._private_codes = None
                    panel.destroy()
                    ctk.CTkButton(self.chat_scroll, text="Done • Clear my results", height=44,
                                  command=self.new_conversation).pack(pady=6)
                    self._add_student_card(result["data"])
                    return
                for control in (roll, phone, code):
                    control.configure(state="normal")
                if verify:
                    codes.failed(result)
                else:
                    codes.sent(result)

            def worker():
                if verify:
                    result = self.api.verify_parent_otp(student, mobile, otp, "auto", purpose="records")
                else:
                    result = self.api.request_parent_otp(student, mobile, "auto", purpose="records")
                self.after(0, lambda: done(result))

            threading.Thread(target=worker, daemon=True).start()

        send = ctk.CTkButton(actions, text="Send code", height=44, command=lambda: submit(False))
        confirm = ctk.CTkButton(actions, text="View results", width=172, height=44, command=lambda: submit(True))
        cancel = ctk.CTkButton(actions, text="Cancel", height=44, command=self.new_conversation)
        for button in (send, confirm, cancel):
            button.pack(side="left", padx=6)
        codes = self._private_codes = CodeWindow(send, confirm, message)

        def changed(_event=None):
            if not codes.busy:
                codes.reset()
                code.delete(0, "end")

        attach_keyboard(roll, "Student roll number", kind="roll", limit=20, changed=changed)
        attach_keyboard(phone, "Registered mobile", kind="phone", limit=12, sensitive=True, changed=changed)
        attach_keyboard(code, "Six-digit verification code", kind="code", limit=6, sensitive=True)
        for field in (phone, roll):
            field.bind("<KeyRelease>", lambda e: changed() if e.char and e.keysym != "Tab" else None)
        code.bind("<Return>", lambda _: submit(True))

    def _add_student_card(self, data: dict):
        """Render verified student details in a structured card & table layout."""
        st = data.get("student", {})
        att = data.get("attendance", {})
        acad = data.get("academics", {})

        card = ctk.CTkFrame(
            self.chat_scroll,
            fg_color=BG_CARD,
            corner_radius=14,
            border_width=2,
            border_color=ACCENT_CYAN,
        )
        card.pack(fill="x", padx=12, pady=8)

        # Header
        hdr = ctk.CTkFrame(card, fg_color="#0C2340", corner_radius=10)
        hdr.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkLabel(
            hdr,
            wraplength=600, justify="left",
            text=f"{st.get('full_name', 'Student')}   •   {st.get('roll_number', '')}",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=14, pady=(8, 2))

        ctk.CTkLabel(
            hdr,
            text=f"Department: {st.get('department', 'N/A')}   |   Year: {st.get('year_group', 'N/A')}   |   Section: {st.get('section', 'N/A')}",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_CYAN,
        ).pack(anchor="w", padx=14, pady=(0, 8))

        # KPI Tiles Row
        kpi_row = ctk.CTkFrame(card, fg_color="transparent")
        kpi_row.pack(fill="x", padx=12, pady=(0, 8))
        kpi_row.grid_columnconfigure((0, 1, 2), weight=1, uniform="kpi")

        att_val = f"{att['latest_percentage']}%" if att.get("latest_percentage") is not None else "N/A"
        sgpa_val = f"{acad['latest_sgpa']}" if acad.get("latest_sgpa") is not None else "N/A"
        cgpa_val = f"{acad['latest_cgpa']}" if acad.get("latest_cgpa") is not None else "N/A"

        for idx, (label, val, color) in enumerate([
            ("Attendance", att_val, SUCCESS),
            ("Latest SGPA", sgpa_val, TEXT_CYAN),
            ("Overall CGPA", cgpa_val, ACCENT_BLUE),
        ]):
            tile = ctk.CTkFrame(
                kpi_row,
                fg_color=BG_SURFACE,
                corner_radius=10,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            tile.grid(row=0, column=idx, sticky="nsew", padx=4)
            ctk.CTkLabel(
                tile, text=label.upper(), font=ctk.CTkFont(size=10, weight="bold"), text_color=TEXT_MUTED
            ).pack(pady=(8, 0))
            ctk.CTkLabel(
                tile, text=val, font=ctk.CTkFont(size=18, weight="bold"), text_color=color
            ).pack(pady=(2, 8))

        # Subject Scores Table
        scores = acad.get("subject_scores", [])
        if scores:
            tbl = ctk.CTkFrame(
                card, fg_color=BG_SURFACE, corner_radius=10, border_width=1, border_color=BORDER_SUBTLE
            )
            tbl.pack(fill="x", padx=12, pady=(0, 10))
            tbl.grid_columnconfigure(0, weight=1)
            tbl.grid_columnconfigure(1, weight=4)
            tbl.grid_columnconfigure(2, weight=2)
            tbl.grid_columnconfigure(3, weight=2)

            for col_i, h in enumerate(["Sem", "Subject", "Internal", "Grade Pts"]):
                ctk.CTkLabel(
                    tbl,
                    text=h,
                    font=ctk.CTkFont(size=12, weight="bold"),
                    text_color=TEXT_CYAN,
                    anchor="w",
                ).grid(row=0, column=col_i, sticky="w", padx=10, pady=(8, 4))

            for r_i, sc in enumerate(scores, start=1):
                subj = sc.get("subject_name") or sc.get("subject_code") or "N/A"
                internal = sc.get("internal_marks") if sc.get("internal_marks") is not None else "N/A"
                gp = sc.get("grade_points") if sc.get("grade_points") is not None else "N/A"
                vals = [str(sc.get("semester", "-")), str(subj), str(internal), str(gp)]
                for col_i, v in enumerate(vals):
                    ctk.CTkLabel(
                        tbl,
                        text=v, wraplength=320 if col_i == 1 else 90, justify="left",
                        font=ctk.CTkFont(size=12),
                        text_color=TEXT_PRIMARY,
                        anchor="w",
                    ).grid(row=r_i, column=col_i, sticky="w", padx=10, pady=2)

        for title, rows, keys in (
            ("Semester • SGPA • CGPA", acad.get("semester_summaries", []), ("semester", "sgpa", "cgpa")),
            ("Semester • Month • Attendance (%)", att.get("records", []),
             ("semester", "month", "attendance_percentage")),
            ("Semester • Subject • Midterm • Marks", data.get("midterms", []),
             ("semester", "subject_name", "midterm_number", "marks")),
            ("Semester • Lab • Internal • External", data.get("labs", []),
             ("semester", "lab_name", "internal_marks", "external_marks")),
        ):
            if rows:
                ctk.CTkLabel(card, text=title, text_color=TEXT_CYAN).pack(anchor="w", padx=16)
                lines = ["  •  ".join(str(row[key]) if row.get(key) is not None else "N/A"
                                      for key in keys) for row in rows]
                ctk.CTkLabel(card, text="\n".join(lines), wraplength=620, justify="left").pack(anchor="w", padx=16)
        ctk.CTkButton(card, text="Done • Clear my results", command=self.new_conversation,
                      height=44).pack(pady=8)
        card.after_idle(lambda: self.chat_scroll._parent_canvas.yview_moveto(0) if self._private else None)

    def new_conversation(self):
        """Start a brand-new isolated visitor session and clear chat UI."""
        self.on_activity()
        self.winfo_toplevel().keyboard.dismiss()
        if self._reply_timer is not None:
            self.after_cancel(self._reply_timer)
            self._reply_timer = None
        if self._private_codes is not None:
            self._private_codes.reset()
            self._private_codes = None
        self._stop_audio()
        self._private = self._thinking = False
        self.session_id = self.rag.reset_chat(self.session_id)
        self.read_aloud = self.voice.can_speak
        self.auto_listen_var.set(self._auto_default())
        self._audio_labels()
        self.clear_btn.configure(text="New conversation")
        for button in self.shortcuts.values():
            button.configure(state="normal")
        self.entry.delete(0, "end")
        for child in self.chat_scroll.winfo_children():
            child.destroy()
        self._show_welcome_bubble()

    def lock_session(self):
        """Alias for clearing chat and isolating next visitor."""
        self.new_conversation()

    def update_status(self, ok: bool, data: dict, clock_text: str):
        self._hod_status = data if ok else {}
        self.navbar.update_status(ok, data, clock_text)
