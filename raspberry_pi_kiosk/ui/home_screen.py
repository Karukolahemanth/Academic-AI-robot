import customtkinter as ctk
from ui.theme import (ACCENT_BLUE, ACCENT_BLUE_H, BG_CARD, BG_CARD_HOVER, BG_DARK,
                      BG_SURFACE, BORDER_SUBTLE, DANGER, SUCCESS, TEXT_CYAN, TEXT_MUTED,
                      TEXT_PRIMARY, office_time)


class HomeScreen(ctk.CTkFrame):
    """Four large, fully tappable destinations with a separate voice start."""
    def __init__(self, master, dept_name, on_navigate, on_voice_start):
        super().__init__(master, fg_color=BG_DARK)
        self.dept_name = dept_name
        self.grid_columnconfigure((0, 1), weight=1, uniform="card")
        self.grid_rowconfigure((2, 3), weight=1, uniform="card")
        header = ctk.CTkFrame(self, fg_color=BG_SURFACE, corner_radius=16)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(12, 6))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="AcademicFlow AI", font=ctk.CTkFont(size=22, weight="bold"),
                     text_color=TEXT_PRIMARY).grid(row=0, column=0, sticky="w", padx=16, pady=(8, 0))
        self.dept_clock_label = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=13), text_color=TEXT_MUTED)
        self.dept_clock_label.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 6))
        self.hod_badge = ctk.CTkLabel(header, text="Checking office status", font=ctk.CTkFont(size=15, weight="bold"))
        self.hod_badge.grid(row=0, column=1, sticky="e", padx=16, pady=(8, 0))
        self.hod_msg_label = ctk.CTkLabel(header, text="", text_color=TEXT_MUTED)
        self.hod_msg_label.grid(row=1, column=1, sticky="e", padx=16, pady=(0, 6))
        ctk.CTkLabel(self, text="Welcome. How can we help?", text_color=TEXT_CYAN,
                     font=ctk.CTkFont(size=24, weight="bold")).grid(
                         row=1, column=0, columnspan=2, sticky="w", padx=24, pady=8)
        items = [
            ("checkin", "Visitor check-in", "Join the queue or request a meeting"),
            ("ai", "Ask the assistant", "Campus questions or private results"),
            ("hod", "HOD availability", "Office message and return time"),
            ("dept", "Department guide", "Services, offices and academic rules"),
        ]
        self.cards = {}
        for i, (target, title, description) in enumerate(items):
            button = ctk.CTkButton(
                self, text=title + "\n" + description, width=1, height=70,
                fg_color=ACCENT_BLUE if i == 0 else BG_CARD,
                hover_color=ACCENT_BLUE_H if i == 0 else BG_CARD_HOVER,
                border_color=BORDER_SUBTLE, border_width=1, corner_radius=16,
                font=ctk.CTkFont(size=16, weight="bold"),
                command=lambda name=target: on_navigate(name),
            )
            button.grid(row=2+i//2, column=i%2, sticky="nsew", padx=(18, 6) if i%2 == 0 else (6, 18), pady=6)
            self.cards[target] = button

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=4, column=0, columnspan=2, sticky="ew", padx=18, pady=(6, 14))
        ctk.CTkButton(footer, text="Tap to speak", height=52, width=185, corner_radius=14,
                      font=ctk.CTkFont(size=16, weight="bold"), fg_color="#047857",
                      hover_color="#065F46", command=on_voice_start).pack(side="left")
        ctk.CTkLabel(footer, text="Voice uses online recognition. Never say codes or personal details.\n"
                                   "For private results, tap Ask the assistant and choose Private results.",
                     font=ctk.CTkFont(size=13), justify="left", text_color=TEXT_MUTED).pack(side="left", padx=16)

    def update_status(self, ok, data, clock_text):
        self.dept_clock_label.configure(text=f"{self.dept_name[:34]}  ·  {clock_text}")
        if not ok:
            self.hod_badge.configure(text="Office status offline", text_color=DANGER)
            self.hod_msg_label.configure(text="Retrying automatically")
            return
        available = data["is_available"]
        self.hod_badge.configure(text="HOD available" if available else "HOD unavailable",
                                 text_color=SUCCESS if available else DANGER)
        message = " ".join((data.get("status_message") or "").split())
        if not available and data.get("estimated_return_time"):
            message = "Expected back " + office_time(data["estimated_return_time"])
        self.hod_msg_label.configure(text=message if len(message) <= 34 else message[:31] + "…")
