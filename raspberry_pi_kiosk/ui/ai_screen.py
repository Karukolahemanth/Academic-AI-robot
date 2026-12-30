import os
import threading
import customtkinter as ctk
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_BLUE_H,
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

    SUGGESTED_QUESTIONS = [
        "Is HOD available?",
        "Where can I pay my fees?",
        "How can I get a Bonafide Certificate?",
        "How can I contact the department?",
        "Check student marks and attendance.",
    ]

    def __init__(self, master, rag, voice, on_home, on_back, on_activity):
        super().__init__(master, fg_color=BG_DARK)
        self.rag = rag
        self.voice = voice
        self.on_activity = on_activity
        self.session_id = self.rag.new_session()
        self._rendered_card_roll = None

        self._thinking = False
        self._listening = False
        self._anim_step = 0
        self._hod_status = {}
        self.auto_listen_var = ctk.BooleanVar(
            value=os.getenv("AUTO_LISTEN_AFTER_SPEAK", "false").lower() == "true"
        )

        self.navbar = TopNavBar(
            self, title="🎙️ AI Academic Assistant", on_home=on_home, on_back=on_back
        )
        self.navbar.pack(fill="x", padx=16, pady=(12, 8))

        self._build_assistant_bar()
        self._build_chips()
        self._build_chat_area()
        self._build_input_bar()

        self._show_welcome_bubble()

    def _show_welcome_bubble(self):
        self._add_bubble(
            "Assistant",
            "Welcome to the CSM Department! I'm your Academic Receptionist AI. "
            "Ask me anything by voice or text — I'll remember our conversation context. "
            "For student marks or attendance, I'll verify your registered mobile with an OTP.",
        )

    def _build_assistant_bar(self):
        bar = ctk.CTkFrame(
            self,
            fg_color=BG_SURFACE,
            corner_radius=12,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        bar.pack(fill="x", padx=16, pady=(0, 6))

        left = ctk.CTkFrame(bar, fg_color="transparent")
        left.pack(side="left", padx=12, pady=8)

        avatar = ctk.CTkFrame(
            left,
            width=40,
            height=40,
            corner_radius=20,
            fg_color="#0C2340",
            border_width=2,
            border_color=ACCENT_CYAN,
        )
        avatar.pack(side="left", padx=(0, 10))
        avatar.pack_propagate(False)
        ctk.CTkLabel(avatar, text="🤖", font=ctk.CTkFont(size=20)).place(
            relx=0.5, rely=0.5, anchor="center"
        )

        info = ctk.CTkFrame(left, fg_color="transparent")
        info.pack(side="left")
        ctk.CTkLabel(
            info,
            text="AcademicFlow AI Receptionist",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w")
        self.state_label = ctk.CTkLabel(
            info,
            text="● Mic: Ready  |  Multi-Turn Memory Active",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_CYAN,
        )
        self.state_label.pack(anchor="w")

        right = ctk.CTkFrame(bar, fg_color="transparent")
        right.pack(side="right", padx=10, pady=8)

        ctk.CTkCheckBox(
            right,
            text="Auto-Listen",
            variable=self.auto_listen_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_MUTED,
            checkbox_width=18,
            checkbox_height=18,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            right,
            text="🔄 New Conversation",
            width=145,
            height=36,
            corner_radius=10,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.new_conversation,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            right,
            text="🗑️ Clear Chat",
            width=105,
            height=36,
            corner_radius=10,
            fg_color="#1E293B",
            hover_color="#334155",
            border_width=1,
            border_color=BORDER_SUBTLE,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.lock_session,
        ).pack(side="left")

    def _build_chips(self):
        chips_frame = ctk.CTkScrollableFrame(
            self,
            orientation="horizontal",
            height=42,
            fg_color="transparent",
        )
        chips_frame.pack(fill="x", padx=16, pady=(0, 6))

        for q in self.SUGGESTED_QUESTIONS:
            ctk.CTkButton(
                chips_frame,
                text=q,
                height=34,
                corner_radius=17,
                fg_color=BG_CARD,
                hover_color=BG_CARD_HOVER,
                border_width=1,
                border_color=BORDER_SUBTLE,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=lambda text=q: self._send_query(text, channel="text"),
            ).pack(side="left", padx=4)

    def _build_chat_area(self):
        self.chat_scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=BG_SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.chat_scroll.pack(fill="both", expand=True, padx=16, pady=(0, 8))

    def _build_input_bar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(0, 12))

        self.entry = ctk.CTkEntry(
            bar,
            height=48,
            corner_radius=12,
            fg_color=BG_SURFACE,
            border_color=BORDER_SUBTLE,
            placeholder_text="Ask a question or follow-up (e.g., 'When is he available?')...",
            font=ctk.CTkFont(size=14),
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry.bind("<Return>", lambda _: self._on_send_click())

        self.speak_btn = ctk.CTkButton(
            bar,
            text="🎤 Speak",
            width=120,
            height=48,
            corner_radius=12,
            fg_color="#059669",
            hover_color="#047857",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.start_listening,
        )
        self.speak_btn.pack(side="left", padx=(0, 8))

        self.send_btn = ctk.CTkButton(
            bar,
            text="Send ➤",
            width=110,
            height=48,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_send_click,
        )
        self.send_btn.pack(side="left")

    def _add_bubble(self, sender: str, text: str):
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
            else ("🤖 AI Receptionist" if sender == "Assistant" else "🔒 System")
        )
        ctk.CTkLabel(
            bubble,
            text=header_text,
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

        self.after(60, self._scroll_bottom)

    def _scroll_bottom(self):
        try:
            self.chat_scroll._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def _on_send_click(self):
        q = self.entry.get().strip()
        if not q or self._thinking:
            return
        self.entry.delete(0, "end")
        self._send_query(q, channel="text")

    def _send_query(self, query: str, channel: str = "text"):
        if self._thinking:
            return
        self.on_activity()
        self.voice.stop_speaking()
        self._add_bubble("Visitor", query)
        self._thinking = True
        self.send_btn.configure(state="disabled")
        self.speak_btn.configure(state="disabled")
        self._animate_status()

        active_sid = self.session_id

        def _worker():
            reply = self.rag.chat(
                query, self._hod_status, session_id=active_sid, channel=channel
            )
            self.after(0, lambda: self._on_reply(reply, active_sid))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_reply(self, reply: str, reply_sid: str):
        self._thinking = False
        self.send_btn.configure(state="normal")
        self.speak_btn.configure(state="normal")

        # Ignore stale response if visitor started a new conversation while waiting
        if reply_sid != self.session_id:
            return

        # If OTP was just verified in this session, render a structured Student Card
        student_data = self.rag.get_verified_student_data(self.session_id)
        if student_data:
            roll = student_data.get("student", {}).get("roll_number")
            if roll and roll != self._rendered_card_roll:
                self._rendered_card_roll = roll
                self._add_student_card(student_data)

        self._add_bubble("Assistant", reply)
        self.state_label.configure(text="🔊 Speaking response...", text_color=SUCCESS)

        def _after_speak():
            def _ui_reset():
                if self.auto_listen_var.get() and self.winfo_ismapped():
                    self.start_listening()
                else:
                    self.state_label.configure(
                        text="● Mic: Ready  |  Multi-Turn Memory Active",
                        text_color=TEXT_CYAN,
                    )

            self.after(0, _ui_reset)

        self.voice.speak(reply, on_done=_after_speak)

    def start_listening(self):
        if self._listening or self._thinking:
            return
        self.on_activity()
        self._listening = True
        self.speak_btn.configure(state="disabled", text="Listening...", fg_color=WARNING)
        self.send_btn.configure(state="disabled")
        self._animate_status()

        def _on_done(text, err):
            def _ui():
                self._listening = False
                self.speak_btn.configure(
                    state="normal", text="🎤 Speak", fg_color="#059669"
                )
                self.send_btn.configure(state="normal")
                self.state_label.configure(
                    text="● Mic: Ready  |  Multi-Turn Memory Active",
                    text_color=TEXT_CYAN,
                )
                if err:
                    self._add_bubble("System", err)
                elif text:
                    self._send_query(text, channel="voice")

            self.after(0, _ui)

        self.voice.listen_once(_on_done)

    def _animate_status(self):
        if not (self._thinking or self._listening):
            return
        dots = "." * ((self._anim_step % 3) + 1)
        self._anim_step += 1
        if self._listening:
            self.state_label.configure(
                text=f"🎤 Mic: Listening for voice{dots}", text_color=WARNING
            )
        elif self._thinking:
            self.state_label.configure(
                text=f"✨ AI is thinking{dots}", text_color=ACCENT_CYAN
            )
        self.after(400, self._animate_status)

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
            text=f"🎓  {st.get('full_name', 'Student')}   •   {st.get('roll_number', '')}",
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

            for r_i, sc in enumerate(scores[:15], start=1):
                subj = sc.get("subject_name") or sc.get("subject_code") or "N/A"
                internal = sc.get("internal_marks") if sc.get("internal_marks") is not None else "N/A"
                gp = sc.get("grade_points") if sc.get("grade_points") is not None else "N/A"
                vals = [str(sc.get("semester", "-")), str(subj), str(internal), str(gp)]
                for col_i, v in enumerate(vals):
                    ctk.CTkLabel(
                        tbl,
                        text=v,
                        font=ctk.CTkFont(size=12),
                        text_color=TEXT_PRIMARY,
                        anchor="w",
                    ).grid(row=r_i, column=col_i, sticky="w", padx=10, pady=2)

        self.after(60, self._scroll_bottom)

    def new_conversation(self):
        """Start a brand-new isolated visitor session and clear chat UI."""
        self.on_activity()
        self.voice.stop_speaking()
        self._rendered_card_roll = None
        self.session_id = self.rag.reset_chat(self.session_id)
        for child in self.chat_scroll.winfo_children():
            child.destroy()
        self._show_welcome_bubble()

    def lock_session(self):
        """Alias for clearing chat and isolating next visitor."""
        self.new_conversation()

    def update_status(self, ok: bool, data: dict, clock_text: str):
        self._hod_status = data
        self.navbar.update_status(ok, data, clock_text)
