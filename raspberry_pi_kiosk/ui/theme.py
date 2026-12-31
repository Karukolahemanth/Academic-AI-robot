import customtkinter as ctk
from office_time import IST, office_time

# ── Futuristic Smart Campus Kiosk Palette ─────────────────────────────────────
BG_DARK      = "#080F1F"   # Primary dark navy canvas
BG_SURFACE   = "#0F172A"   # Elevated card surface
BG_CARD      = "#131F38"   # Interactive card background
BG_CARD_HOVER= "#1B2B4B"   # Hover state for cards
BORDER_SUBTLE= "#1E3A5F"   # Subtle blue-tinted border

ACCENT_BLUE  = "#2563EB"   # Primary action blue
ACCENT_BLUE_H= "#1D4ED8"
ACCENT_CYAN  = "#06B6D4"   # Futuristic cyan highlight
TEXT_CYAN    = "#22D3EE"

SUCCESS      = "#10B981"   # Available / verified green
SUCCESS_BG   = "#064E3B"
DANGER       = "#EF4444"   # Unavailable / error red
DANGER_BG    = "#7F1D1D"
WARNING      = "#F59E0B"   # Pending / attention amber

TEXT_PRIMARY = "#F8FAFC"
TEXT_MUTED   = "#94A3B8"
TEXT_DIM     = "#64748B"


class TopNavBar(ctk.CTkFrame):
    """Persistent top navigation bar for sub-screens with Home, Back, HOD status, and Clock."""

    def __init__(self, master, title: str, on_home, on_back, **kwargs):
        super().__init__(
            master,
            fg_color=BG_SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_SUBTLE,
            height=64,
            **kwargs,
        )
        self.pack_propagate(False)

        # Left: Back & Home buttons + Screen Title
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.pack(side="left", padx=12, pady=8)

        ctk.CTkButton(
            left,
            text="← Back",
            width=84,
            height=46,
            corner_radius=10,
            fg_color=BG_CARD,
            hover_color=BG_CARD_HOVER,
            border_width=1,
            border_color=BORDER_SUBTLE,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=on_back,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            left,
            text="Home",
            width=92,
            height=46,
            corner_radius=10,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=on_home,
        ).pack(side="left", padx=(0, 14))

        ctk.CTkLabel(
            left,
            text=title,
            font=ctk.CTkFont(size=19, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        # Right: Live HOD pill + Clock
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.pack(side="right", padx=14, pady=8)

        self.hod_pill = ctk.CTkLabel(
            right,
            text="● CHECKING...",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=WARNING,
            fg_color=BG_CARD,
            corner_radius=10,
            padx=12,
            pady=6,
        )
        self.hod_pill.pack(side="right", padx=(10, 0))

        self.clock_label = ctk.CTkLabel(
            right,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        )
        self.clock_label.pack(side="right")

    def update_status(self, ok: bool, data: dict, clock_text: str) -> None:
        self.clock_label.configure(text=clock_text)
        if not ok:
            self.hod_pill.configure(text="● OFFLINE", text_color=DANGER, fg_color="#2A1215")
        elif data.get("is_available"):
            self.hod_pill.configure(text="● HOD AVAILABLE", text_color=SUCCESS, fg_color="#0A2E24")
        else:
            self.hod_pill.configure(text="● HOD UNAVAILABLE", text_color=DANGER, fg_color="#2A1215")
