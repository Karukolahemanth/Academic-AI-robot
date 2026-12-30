from datetime import datetime
import customtkinter as ctk
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_BLUE_H,
    BG_CARD,
    BG_DARK,
    BG_SURFACE,
    BORDER_SUBTLE,
    DANGER,
    DANGER_BG,
    SUCCESS,
    SUCCESS_BG,
    TEXT_CYAN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TopNavBar,
)


class HODAvailabilityScreen(ctk.CTkFrame):
    """Live HOD availability dashboard with green/red status and refresh button."""

    def __init__(self, master, dept_name: str, on_refresh, on_home, on_back):
        super().__init__(master, fg_color=BG_DARK)
        self.dept_name = dept_name
        self.on_refresh = on_refresh

        self.navbar = TopNavBar(
            self, title="🟢 HOD Availability", on_home=on_home, on_back=on_back
        )
        self.navbar.pack(fill="x", padx=16, pady=(12, 10))

        self.status_card = ctk.CTkFrame(
            self,
            fg_color=BG_SURFACE,
            corner_radius=18,
            border_width=2,
            border_color=BORDER_SUBTLE,
        )
        self.status_card.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        self.state_badge = ctk.CTkLabel(
            self.status_card,
            text="● CHECKING...",
            font=ctk.CTkFont(size=28, weight="bold"),
            corner_radius=14,
            padx=24,
            pady=10,
        )
        self.state_badge.pack(pady=(28, 12))

        self.msg_label = ctk.CTkLabel(
            self.status_card,
            text="Fetching live HOD status...",
            font=ctk.CTkFont(size=18),
            text_color=TEXT_PRIMARY,
            wraplength=760,
        )
        self.msg_label.pack(pady=(0, 18))

        info_grid = ctk.CTkFrame(
            self.status_card,
            fg_color=BG_CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        info_grid.pack(fill="x", padx=32, pady=(0, 20))

        self.dept_label = ctk.CTkLabel(
            info_grid,
            text=f"Department: {self.dept_name}",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TEXT_CYAN,
        )
        self.dept_label.pack(anchor="w", padx=20, pady=(14, 4))

        self.return_label = ctk.CTkLabel(
            info_grid,
            text="Estimated Return Time: --",
            font=ctk.CTkFont(size=14),
            text_color=TEXT_PRIMARY,
        )
        self.return_label.pack(anchor="w", padx=20, pady=4)

        self.refreshed_label = ctk.CTkLabel(
            info_grid,
            text="Last Refreshed: --",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_MUTED,
        )
        self.refreshed_label.pack(anchor="w", padx=20, pady=(4, 14))

        ctk.CTkButton(
            self.status_card,
            text="🔄 Refresh Status Now",
            height=48,
            width=240,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.on_refresh,
        ).pack(pady=(0, 20))

    def update_status(self, ok: bool, data: dict, clock_text: str):
        self.navbar.update_status(ok, data, clock_text)
        now_str = datetime.now().strftime("%I:%M:%S %p")
        self.refreshed_label.configure(text=f"Last Refreshed: {now_str}")

        if not ok:
            self.status_card.configure(border_color=DANGER)
            self.state_badge.configure(
                text="● SERVER OFFLINE", text_color=DANGER, fg_color=DANGER_BG
            )
            self.msg_label.configure(text="Unable to reach the AcademicFlow-AI server.")
            self.return_label.configure(text="Estimated Return Time: Unavailable")
            return

        if data.get("is_available"):
            self.status_card.configure(border_color=SUCCESS)
            self.state_badge.configure(
                text="● HOD AVAILABLE", text_color=SUCCESS, fg_color=SUCCESS_BG
            )
        else:
            self.status_card.configure(border_color=DANGER)
            self.state_badge.configure(
                text="● HOD UNAVAILABLE", text_color=DANGER, fg_color=DANGER_BG
            )

        self.msg_label.configure(text=data.get("status_message") or "No status message provided.")
        ret = data.get("estimated_return_time") or "Not specified"
        self.return_label.configure(text=f"Estimated Return Time: {ret}")
