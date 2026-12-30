import customtkinter as ctk
from ui.theme import (
    ACCENT_BLUE,
    BG_CARD,
    BG_CARD_HOVER,
    BG_DARK,
    BG_SURFACE,
    BORDER_SUBTLE,
    TEXT_CYAN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TopNavBar,
)


class DepartmentInfoScreen(ctk.CTkFrame):
    """Interactive Department Information screen grounded in knowledge_base/department_faq.txt."""

    SECTIONS = [
        (
            "Department Overview",
            "🏛️",
            "ANITS — Department of Computer Science & Engineering (AI & ML / CSM)\n\n"
            "• Handles undergraduate B.Tech academics, faculty proctoring, laboratory sessions, and student mentoring.\n"
            "• This Smart Campus Kiosk assists students, parents, faculty, and guests with routine academic queries and HOD office queue management.",
        ),
        (
            "Faculty & Proctoring",
            "👨‍🏫",
            "Faculty Mentoring & Escalation Structure\n\n"
            "• Class / Faculty Proctors: First point of contact for attendance shortages, internal marks, personal mentoring, and leave letters up to 3 days.\n"
            "• Lab In-Charge (CSM Lab Block): Handles lab equipment, software access, and lab timetable issues.\n"
            "• Head of Department (HOD): Handles industrial visit / internship NOC approvals, parent-HOD escalation meetings, research/project funding, event permissions, and leave longer than 3 days.",
        ),
        (
            "Academic Information",
            "📚",
            "Attendance & Grading Policy\n\n"
            "• Minimum Attendance: 75% attendance is required per semester.\n"
            "• Grade Tracking: SGPA and CGPA are tracked semester-wise.\n"
            "• Academic Mentoring: Students with SGPA below 6.0 are flagged for additional proctor mentoring.",
        ),
        (
            "Student Services",
            "🪪",
            "Campus Office Routing Guide\n\n"
            "• Fee Payments, Receipts & Scholarships:\n"
            "  Visit the Accounts & Finance Office (Admin Block, Ground Floor).\n\n"
            "• Bonafide Certificates, Transfer Certificates & ID Cards:\n"
            "  Visit the Academic & Examination Cell (Admin Block, Room 104).\n\n"
            "• Lab Equipment, Software Access & Timetables:\n"
            "  Contact the Lab In-Charge in the CSM Lab Block.",
        ),
        (
            "Contact & Routing",
            "📍",
            "How to Reach the Right Office\n\n"
            "• Routine queries (fees, bonafide, leave ≤ 3 days) do not require HOD intervention and can be resolved directly at the respective office.\n"
            "• To meet the HOD, check live status in 'HOD Availability' or register your visit in 'Visitor Check-In'.\n"
            "• You can also ask the 'AI Academic Assistant' anytime by voice or touch.",
        ),
    ]

    def __init__(self, master, on_home, on_back, on_activity):
        super().__init__(master, fg_color=BG_DARK)
        self.on_activity = on_activity
        self.nav_buttons = {}

        self.navbar = TopNavBar(
            self, title="🏛️ Department Information", on_home=on_home, on_back=on_back
        )
        self.navbar.pack(fill="x", padx=16, pady=(12, 8))

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        # Left category menu
        sidebar = ctk.CTkFrame(
            content,
            width=250,
            fg_color=BG_SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        sidebar.pack(side="left", fill="y", padx=(0, 12))
        sidebar.pack_propagate(False)

        ctk.CTkLabel(
            sidebar,
            text="SELECT SECTION",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_CYAN,
        ).pack(anchor="w", padx=16, pady=(14, 8))

        for title, icon, _ in self.SECTIONS:
            btn = ctk.CTkButton(
                sidebar,
                text=f"{icon}  {title}",
                height=46,
                anchor="w",
                corner_radius=10,
                fg_color=BG_CARD,
                hover_color=BG_CARD_HOVER,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda t=title: self._select_section(t),
            )
            btn.pack(fill="x", padx=12, pady=5)
            self.nav_buttons[title] = btn

        # Right detail card
        detail = ctk.CTkFrame(
            content,
            fg_color=BG_SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        detail.pack(side="left", fill="both", expand=True)

        self.section_title = ctk.CTkLabel(
            detail,
            text="",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=TEXT_PRIMARY,
        )
        self.section_title.pack(anchor="w", padx=24, pady=(20, 8))

        self.section_body = ctk.CTkLabel(
            detail,
            text="",
            font=ctk.CTkFont(size=15),
            text_color=TEXT_MUTED,
            justify="left",
            wraplength=640,
        )
        self.section_body.pack(anchor="w", padx=24, pady=(4, 20))

        self._select_section(self.SECTIONS[0][0])

    def _select_section(self, name: str):
        self.on_activity()
        for title, icon, body in self.SECTIONS:
            btn = self.nav_buttons[title]
            if title == name:
                btn.configure(fg_color=ACCENT_BLUE)
                self.section_title.configure(text=f"{icon}  {title}")
                self.section_body.configure(text=body)
            else:
                btn.configure(fg_color=BG_CARD)

    def update_status(self, ok: bool, data: dict, clock_text: str):
        self.navbar.update_status(ok, data, clock_text)
