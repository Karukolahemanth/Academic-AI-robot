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
    DANGER,
    SUCCESS,
    TEXT_CYAN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WARNING,
)


class HomeScreen(ctk.CTkFrame):
    """Full-screen welcome dashboard for AcademicFlow AI (1024x600)."""

    def __init__(self, master, dept_name: str, on_navigate, on_voice_start):
        super().__init__(master, fg_color=BG_DARK)
        self.dept_name = dept_name
        self.on_navigate = on_navigate
        self.on_voice_start = on_voice_start
        self._pulse_step = 0
        self._animating = True

        self._build_header()
        self._build_hero()
        self._build_nav_cards()
        self._build_footer_mic()
        self._animate_ai_orb()

    def _build_header(self):
        header = ctk.CTkFrame(
            self,
            fg_color=BG_SURFACE,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        header.pack(fill="x", padx=20, pady=(14, 10))

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", padx=18, pady=12)

        title_row = ctk.CTkFrame(left, fg_color="transparent")
        title_row.pack(anchor="w")

        ctk.CTkLabel(
            title_row,
            text="⚡ AcademicFlow AI",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkLabel(
            title_row,
            text="  •  SMART CAMPUS KIOSK",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_CYAN,
        ).pack(side="left", pady=(4, 0))

        self.dept_clock_label = ctk.CTkLabel(
            left,
            text=self.dept_name,
            font=ctk.CTkFont(size=13),
            text_color=TEXT_MUTED,
        )
        self.dept_clock_label.pack(anchor="w", pady=(2, 0))

        # Live HOD indicator
        right = ctk.CTkFrame(
            header,
            fg_color=BG_CARD,
            corner_radius=12,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        right.pack(side="right", padx=18, pady=10)

        self.hod_badge = ctk.CTkLabel(
            right,
            text="● CHECKING HOD STATUS...",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=WARNING,
            padx=14,
            pady=4,
        )
        self.hod_badge.pack(anchor="e")

        self.hod_msg_label = ctk.CTkLabel(
            right,
            text="Connecting to campus server...",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            padx=14,
        )
        self.hod_msg_label.pack(anchor="e", pady=(0, 6))

    def _build_hero(self):
        hero = ctk.CTkFrame(
            self,
            fg_color=BG_SURFACE,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        hero.pack(fill="x", padx=20, pady=(0, 12))

        inner = ctk.CTkFrame(hero, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=12)

        # Lightweight animated AI Orb
        self.orb_outer = ctk.CTkFrame(
            inner,
            width=64,
            height=64,
            corner_radius=32,
            fg_color="#0C2340",
            border_width=2,
            border_color=ACCENT_CYAN,
        )
        self.orb_outer.pack(side="left", padx=(0, 16))
        self.orb_outer.pack_propagate(False)

        self.orb_inner = ctk.CTkLabel(
            self.orb_outer,
            text="🤖",
            font=ctk.CTkFont(size=28),
            text_color=TEXT_CYAN,
        )
        self.orb_inner.place(relx=0.5, rely=0.5, anchor="center")

        text_col = ctk.CTkFrame(inner, fg_color="transparent")
        text_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            text_col,
            text="Welcome to AcademicFlow AI – Your Smart Campus Assistant",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            text_col,
            text="Tap any card below to chat with the AI, check in for the HOD, or view department services.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

    def _build_nav_cards(self):
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        grid.grid_columnconfigure((0, 1), weight=1, uniform="col")
        grid.grid_rowconfigure((0, 1), weight=1, uniform="row")

        cards = [
            (
                0, 0,
                "🎙️",
                "AI Academic Assistant",
                "Ask academic queries, check marks & attendance (OTP protected)",
                ACCENT_CYAN,
                "ai",
            ),
            (
                0, 1,
                "📝",
                "Visitor Check-In",
                "Register your visit to the HOD office with quick OTP verification",
                ACCENT_BLUE,
                "checkin",
            ),
            (
                1, 0,
                "🟢",
                "HOD Availability",
                "View live HOD office status, message, and estimated return time",
                SUCCESS,
                "hod",
            ),
            (
                1, 1,
                "🏛️",
                "Department Information",
                "Explore office routing, academic rules, and student services",
                "#8B5CF6",
                "dept",
            ),
        ]

        for r, c, icon, title, desc, accent, target in cards:
            card = ctk.CTkFrame(
                grid,
                fg_color=BG_CARD,
                corner_radius=16,
                border_width=1,
                border_color=BORDER_SUBTLE,
                cursor="hand2",
            )
            card.grid(row=r, column=c, sticky="nsew", padx=7, pady=7)

            # Accent top bar
            bar = ctk.CTkFrame(card, height=4, fg_color=accent, corner_radius=4)
            bar.pack(fill="x", padx=14, pady=(10, 6))

            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(fill="both", expand=True, padx=16, pady=(2, 12))

            top = ctk.CTkFrame(body, fg_color="transparent")
            top.pack(fill="x")

            ctk.CTkLabel(
                top,
                text=icon,
                font=ctk.CTkFont(size=28),
            ).pack(side="left", padx=(0, 10))

            ctk.CTkLabel(
                top,
                text=title,
                font=ctk.CTkFont(size=17, weight="bold"),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).pack(side="left", fill="x", expand=True)

            ctk.CTkLabel(
                top,
                text="→",
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color=accent,
            ).pack(side="right")

            ctk.CTkLabel(
                body,
                text=desc,
                font=ctk.CTkFont(size=12),
                text_color=TEXT_MUTED,
                anchor="w",
                justify="left",
                wraplength=410,
            ).pack(anchor="w", pady=(6, 0))

            # Bind click & hover across card and all children
            self._bind_card_events(card, target)

    def _bind_card_events(self, widget, target: str):
        def on_enter(_):
            widget.configure(fg_color=BG_CARD_HOVER, border_color=ACCENT_CYAN)

        def on_leave(_):
            widget.configure(fg_color=BG_CARD, border_color=BORDER_SUBTLE)

        def on_click(_):
            self.on_navigate(target)

        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)
        widget.bind("<Button-1>", on_click)
        for child in widget.winfo_children():
            self._bind_child_clicks(child, on_enter, on_leave, on_click)

    def _bind_child_clicks(self, w, on_enter, on_leave, on_click):
        w.bind("<Enter>", on_enter)
        w.bind("<Leave>", on_leave)
        w.bind("<Button-1>", on_click)
        for ch in w.winfo_children():
            self._bind_child_clicks(ch, on_enter, on_leave, on_click)

    def _build_footer_mic(self):
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(0, 14))

        ctk.CTkButton(
            footer,
            text="🎤   Tap to Speak with AI Assistant",
            height=52,
            corner_radius=26,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            border_width=2,
            border_color=ACCENT_CYAN,
            font=ctk.CTkFont(size=16, weight="bold"),
            command=self.on_voice_start,
        ).pack(fill="x")

    def _animate_ai_orb(self):
        if not self._animating:
            return
        colors = ["#06B6D4", "#22D3EE", "#38BDF8", "#2563EB"]
        self._pulse_step = (self._pulse_step + 1) % len(colors)
        try:
            self.orb_outer.configure(border_color=colors[self._pulse_step])
        except Exception:
            return
        self.after(600, self._animate_ai_orb)

    def update_status(self, ok: bool, data: dict, clock_text: str):
        self.dept_clock_label.configure(text=f"{self.dept_name}   •   {clock_text}")
        if not ok:
            self.hod_badge.configure(text="● OFFLINE", text_color=DANGER)
            self.hod_msg_label.configure(text="Cannot reach AcademicFlow-AI server")
            return
        if data.get("is_available"):
            self.hod_badge.configure(text="● HOD AVAILABLE", text_color=SUCCESS)
        else:
            self.hod_badge.configure(text="● HOD UNAVAILABLE", text_color=DANGER)
        msg = data.get("status_message") or "No status message"
        ret = data.get("estimated_return_time")
        if ret and not data.get("is_available"):
            msg = f"{msg} (Est. return: {ret})"
        self.hod_msg_label.configure(text=msg)
