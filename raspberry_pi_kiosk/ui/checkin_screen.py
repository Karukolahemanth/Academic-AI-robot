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
    DANGER,
    SUCCESS,
    TEXT_CYAN,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TopNavBar,
    WARNING,
)


class VisitorCheckInScreen(ctk.CTkFrame):
    """Multi-step Visitor Check-In wizard with role-aware OTP verification."""

    def __init__(self, master, api, voice, on_home, on_back, on_activity):
        super().__init__(master, fg_color=BG_DARK)
        self.api = api
        self.voice = voice
        self.on_home = on_home
        self.on_activity = on_activity

        self.step = 1
        self.selected_role = "Parent"
        self.otp_verified = False
        self._submitting = False

        self.navbar = TopNavBar(
            self, title="📝 Visitor Check-In", on_home=on_home, on_back=self._handle_back
        )
        self.navbar.pack(fill="x", padx=16, pady=(12, 8))

        self._build_stepper()

        self.body = ctk.CTkFrame(
            self,
            fg_color=BG_SURFACE,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        self.body.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        self._build_step1()
        self._build_step2()
        self._build_step3()
        self._build_step4()
        self._build_step5()
        self._show_step(1)

    def _build_stepper(self):
        bar = ctk.CTkFrame(
            self,
            fg_color=BG_SURFACE,
            corner_radius=12,
            border_width=1,
            border_color=BORDER_SUBTLE,
            height=46,
        )
        bar.pack(fill="x", padx=16, pady=(0, 8))
        bar.pack_propagate(False)

        self.step_labels = []
        titles = [
            "1. Visitor Type",
            "2. Details",
            "3. OTP Verify",
            "4. Submit",
            "5. Confirmed",
        ]
        for idx, t in enumerate(titles, start=1):
            lbl = ctk.CTkLabel(
                bar,
                text=t,
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=TEXT_MUTED,
                corner_radius=8,
                padx=12,
                pady=4,
            )
            lbl.pack(side="left", expand=True, padx=4, pady=6)
            self.step_labels.append(lbl)

    def _show_step(self, step_num: int):
        self.on_activity()
        self.step = step_num
        for idx, lbl in enumerate(self.step_labels, start=1):
            if idx == step_num:
                lbl.configure(fg_color=ACCENT_BLUE, text_color=TEXT_PRIMARY)
            elif idx < step_num:
                lbl.configure(fg_color="#0A2E24", text_color=SUCCESS)
            else:
                lbl.configure(fg_color="transparent", text_color=TEXT_MUTED)

        for frame in (self.f_step1, self.f_step2, self.f_step3, self.f_step4, self.f_step5):
            frame.pack_forget()

        target = {
            1: self.f_step1,
            2: self.f_step2,
            3: self.f_step3,
            4: self.f_step4,
            5: self.f_step5,
        }[step_num]
        target.pack(fill="both", expand=True, padx=22, pady=16)

    def _handle_back(self):
        if self.step == 5 or self.step == 1:
            self.on_home()
        elif self.step == 4 and self.selected_role not in ("Parent", "Student"):
            self._show_step(2)
        else:
            self._show_step(self.step - 1)

    # ── STEP 1: Visitor Type ──────────────────────────────────────────────────
    def _build_step1(self):
        self.f_step1 = ctk.CTkFrame(self.body, fg_color="transparent")

        ctk.CTkLabel(
            self.f_step1,
            text="Step 1: Select Visitor Type",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", pady=(0, 4))
        ctk.CTkLabel(
            self.f_step1,
            text="Parents & Students require mobile OTP verification. Faculty & Guests can check in directly.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_MUTED,
        ).pack(anchor="w", pady=(0, 14))

        grid = ctk.CTkFrame(self.f_step1, fg_color="transparent")
        grid.pack(fill="both", expand=True)
        grid.grid_columnconfigure((0, 1), weight=1, uniform="r")
        grid.grid_rowconfigure((0, 1), weight=1, uniform="c")

        roles = [
            (0, 0, "👨‍👩‍👧", "Parent", "Verify with registered Parent mobile OTP"),
            (0, 1, "🎓", "Student", "Verify with registered Student mobile OTP"),
            (1, 0, "👨‍🏫", "Faculty", "Direct faculty check-in (no OTP required)"),
            (1, 1, "🤝", "Guest", "Direct external visitor check-in (no OTP)"),
        ]
        for r, c, icon, role, sub in roles:
            btn = ctk.CTkButton(
                grid,
                text=f"{icon}  {role}\n{sub}",
                fg_color=BG_CARD,
                hover_color=BG_CARD_HOVER,
                border_width=2,
                border_color=BORDER_SUBTLE,
                corner_radius=14,
                font=ctk.CTkFont(size=16, weight="bold"),
                command=lambda rl=role: self._select_role(rl),
            )
            btn.grid(row=r, column=c, sticky="nsew", padx=8, pady=8)

    def _select_role(self, role: str):
        self.selected_role = role
        self.otp_verified = False
        if role == "Student":
            self.s2_phone_lbl.configure(text="Student Mobile Number * (For OTP)")
            self.s2_roll_frame.pack(fill="x", pady=6, before=self.s2_purpose_lbl)
        elif role == "Parent":
            self.s2_phone_lbl.configure(text="Parent Mobile Number * (For OTP)")
            self.s2_roll_frame.pack(fill="x", pady=6, before=self.s2_purpose_lbl)
        else:
            self.s2_phone_lbl.configure(text="Contact Number *")
            self.s2_roll_frame.pack_forget()
        self._show_step(2)

    # ── STEP 2: Visitor Details ───────────────────────────────────────────────
    def _build_step2(self):
        self.f_step2 = ctk.CTkFrame(self.body, fg_color="transparent")

        ctk.CTkLabel(
            self.f_step2,
            text="Step 2: Enter Visitor Details",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", pady=(0, 10))

        row = ctk.CTkFrame(self.f_step2, fg_color="transparent")
        row.pack(fill="x", pady=4)

        c1 = ctk.CTkFrame(row, fg_color="transparent")
        c1.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(c1, text="Full Name *", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        self.s2_name = ctk.CTkEntry(c1, height=44, fg_color=BG_CARD, border_color=BORDER_SUBTLE, placeholder_text="Enter your full name")
        self.s2_name.pack(fill="x", pady=4)

        c2 = ctk.CTkFrame(row, fg_color="transparent")
        c2.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.s2_phone_lbl = ctk.CTkLabel(c2, text="Mobile Number *", font=ctk.CTkFont(size=13, weight="bold"))
        self.s2_phone_lbl.pack(anchor="w")
        self.s2_phone = ctk.CTkEntry(c2, height=44, fg_color=BG_CARD, border_color=BORDER_SUBTLE, placeholder_text="10-digit mobile number")
        self.s2_phone.pack(fill="x", pady=4)
        self.s2_phone.bind("<KeyRelease>", lambda _: self._invalidate_otp())

        self.s2_roll_frame = ctk.CTkFrame(self.f_step2, fg_color="transparent")
        self.s2_roll_frame.pack(fill="x", pady=6)
        ctk.CTkLabel(self.s2_roll_frame, text="Student Roll Number *", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        self.s2_roll = ctk.CTkEntry(self.s2_roll_frame, height=44, fg_color=BG_CARD, border_color=BORDER_SUBTLE, placeholder_text="e.g. A23126552084")
        self.s2_roll.pack(fill="x", pady=4)
        self.s2_roll.bind("<KeyRelease>", lambda _: self._invalidate_otp())

        self.s2_purpose_lbl = ctk.CTkLabel(self.f_step2, text="Purpose of Visit *", font=ctk.CTkFont(size=13, weight="bold"))
        self.s2_purpose_lbl.pack(anchor="w", pady=(4, 0))
        self.s2_purpose = ctk.CTkEntry(self.f_step2, height=44, fg_color=BG_CARD, border_color=BORDER_SUBTLE, placeholder_text="Reason for meeting the HOD")
        self.s2_purpose.pack(fill="x", pady=4)

        self.s2_err = ctk.CTkLabel(self.f_step2, text="", font=ctk.CTkFont(size=13, weight="bold"), text_color=DANGER)
        self.s2_err.pack(anchor="w", pady=4)

        ctk.CTkButton(
            self.f_step2,
            text="Continue →",
            height=48,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._validate_step2,
        ).pack(fill="x", pady=(8, 0))

    def _invalidate_otp(self):
        self.otp_verified = False

    def _validate_step2(self):
        name = self.s2_name.get().strip()
        phone = self.s2_phone.get().strip()
        roll = self.s2_roll.get().strip()
        purpose = self.s2_purpose.get().strip()

        if not name or not phone or not purpose:
            self.s2_err.configure(text="Please fill in Full Name, Mobile Number, and Purpose.")
            return
        if self.selected_role in ("Parent", "Student") and not roll:
            self.s2_err.configure(text="Student Roll Number is required for Parents and Students.")
            return

        self.s2_err.configure(text="")
        if self.selected_role in ("Parent", "Student"):
            self.s3_info.configure(
                text=f"Role: {self.selected_role}  |  Roll: {roll.upper()}  |  Mobile: {phone}"
            )
            self._show_step(3)
        else:
            self._prepare_step4()
            self._show_step(4)

    # ── STEP 3: OTP Verification ──────────────────────────────────────────────
    def _build_step3(self):
        self.f_step3 = ctk.CTkFrame(self.body, fg_color="transparent")

        ctk.CTkLabel(
            self.f_step3,
            text="Step 3: Mobile OTP Verification",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", pady=(0, 4))

        self.s3_info = ctk.CTkLabel(self.f_step3, text="", font=ctk.CTkFont(size=13), text_color=TEXT_CYAN)
        self.s3_info.pack(anchor="w", pady=(0, 12))

        self.s3_send_btn = ctk.CTkButton(
            self.f_step3,
            text="📲 Send 6-Digit OTP",
            height=46,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._send_otp,
        )
        self.s3_send_btn.pack(fill="x", pady=(0, 12))

        row = ctk.CTkFrame(self.f_step3, fg_color="transparent")
        row.pack(fill="x", pady=4)

        self.s3_otp_entry = ctk.CTkEntry(
            row,
            height=48,
            fg_color=BG_CARD,
            border_color=BORDER_SUBTLE,
            placeholder_text="Enter 6-digit OTP",
            font=ctk.CTkFont(size=16),
        )
        self.s3_otp_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.s3_verify_btn = ctk.CTkButton(
            row,
            text="🔓 Verify OTP",
            width=180,
            height=48,
            corner_radius=12,
            fg_color="#059669",
            hover_color="#047857",
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._verify_otp,
        )
        self.s3_verify_btn.pack(side="left")

        self.s3_status = ctk.CTkLabel(
            self.f_step3,
            text="Tap 'Send 6-Digit OTP' to receive your verification code.",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=WARNING,
            wraplength=760,
        )
        self.s3_status.pack(anchor="w", pady=14)

    def _send_otp(self):
        self.on_activity()
        roll = self.s2_roll.get().strip()
        phone = self.s2_phone.get().strip()
        self.s3_send_btn.configure(state="disabled", text="Sending OTP...")

        def _worker():
            res = self.api.request_parent_otp(roll, phone, visitor_role=self.selected_role)
            self.after(0, lambda: self._on_otp_sent(res))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_otp_sent(self, res: dict):
        self.s3_send_btn.configure(state="normal", text="📲 Resend 6-Digit OTP")
        if res.get("ok"):
            data = res["data"]
            msg = data.get("message", "OTP sent.")
            if data.get("dev_otp"):
                msg += f"   [Demo OTP: {data['dev_otp']}]"
            self.s3_status.configure(text=msg, text_color=SUCCESS)
            self.voice.speak("An O T P has been sent to the registered mobile number.")
        else:
            self.s3_status.configure(text=f"Error: {res.get('error', 'Failed')}", text_color=DANGER)

    def _verify_otp(self):
        self.on_activity()
        otp = self.s3_otp_entry.get().strip()
        if not otp:
            self.s3_status.configure(text="Please enter the 6-digit OTP.", text_color=DANGER)
            return
        self.s3_verify_btn.configure(state="disabled", text="Verifying...")

        def _worker():
            res = self.api.verify_parent_otp(
                self.s2_roll.get().strip(),
                self.s2_phone.get().strip(),
                otp,
                visitor_role=self.selected_role,
            )
            self.after(0, lambda: self._on_otp_verified(res))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_otp_verified(self, res: dict):
        self.s3_verify_btn.configure(state="normal", text="🔓 Verify OTP")
        if res.get("ok"):
            self.otp_verified = True
            self.s3_status.configure(text="✅ OTP Verified!", text_color=SUCCESS)
            self._prepare_step4()
            self._show_step(4)
        else:
            self.otp_verified = False
            self.s3_status.configure(
                text=f"Verification failed: {res.get('error', 'Invalid OTP')}", text_color=DANGER
            )

    # ── STEP 4: Review & Submit ───────────────────────────────────────────────
    def _build_step4(self):
        self.f_step4 = ctk.CTkFrame(self.body, fg_color="transparent")

        ctk.CTkLabel(
            self.f_step4,
            text="Step 4: Confirm & Submit Check-In",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", pady=(0, 12))

        card = ctk.CTkFrame(
            self.f_step4,
            fg_color=BG_CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        card.pack(fill="x", pady=(0, 14))

        self.s4_summary = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=15),
            text_color=TEXT_PRIMARY,
            justify="left",
        )
        self.s4_summary.pack(anchor="w", padx=18, pady=16)

        self.s4_err = ctk.CTkLabel(self.f_step4, text="", font=ctk.CTkFont(size=13, weight="bold"), text_color=DANGER)
        self.s4_err.pack(anchor="w", pady=4)

        self.s4_submit_btn = ctk.CTkButton(
            self.f_step4,
            text="✅ Submit Check-In to HOD",
            height=52,
            corner_radius=12,
            fg_color="#059669",
            hover_color="#047857",
            font=ctk.CTkFont(size=16, weight="bold"),
            command=self._submit_visit,
        )
        self.s4_submit_btn.pack(fill="x")

    def _prepare_step4(self):
        lines = [
            f"Visitor Role   :  {self.selected_role}",
            f"Full Name      :  {self.s2_name.get().strip()}",
            f"Mobile Number  :  {self.s2_phone.get().strip()}",
        ]
        if self.selected_role in ("Parent", "Student"):
            lines.append(f"Student Roll   :  {self.s2_roll.get().strip().upper()}")
            lines.append(f"OTP Status     :  ✅ Verified")
        lines.append(f"Purpose        :  {self.s2_purpose.get().strip()}")
        self.s4_summary.configure(text="\n".join(lines))
        self.s4_err.configure(text="")

    def _submit_visit(self):
        if self._submitting:
            return
        if self.selected_role in ("Parent", "Student") and not self.otp_verified:
            self.s4_err.configure(text="OTP verification is required before submitting.")
            return

        self._submitting = True
        self.s4_submit_btn.configure(state="disabled", text="Submitting...")

        def _worker():
            res = self.api.log_visit(
                role=self.selected_role,
                name=self.s2_name.get().strip(),
                contact=self.s2_phone.get().strip(),
                purpose=self.s2_purpose.get().strip(),
                student_id=self.s2_roll.get().strip()
                if self.selected_role in ("Parent", "Student")
                else None,
            )
            self.after(0, lambda: self._on_submitted(res))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_submitted(self, res: dict):
        self._submitting = False
        self.s4_submit_btn.configure(state="normal", text="✅ Submit Check-In to HOD")
        if not res.get("ok"):
            self.s4_err.configure(text=f"Error: {res.get('error', 'Failed to log visit')}")
            return

        data = res["data"]
        name = self.s2_name.get().strip()
        visit_id = data.get("visit_id", "--")
        avail = "AVAILABLE" if data.get("hod_available") else "UNAVAILABLE"
        status_msg = data.get("status_message", "")

        self.s5_details.configure(
            text=(
                f"Visitor Name      :  {name}\n"
                f"Visit Ticket #    :  #{visit_id}\n"
                f"HOD Availability  :  {avail} ({status_msg})\n\n"
                "Your visit has been added to the HOD's live queue."
            )
        )
        self.voice.speak(
            f"Thank you {name}. Your visit is confirmed with ticket number {visit_id}."
        )
        self._show_step(5)

    # ── STEP 5: Confirmation Screen ───────────────────────────────────────────
    def _build_step5(self):
        self.f_step5 = ctk.CTkFrame(self.body, fg_color="transparent")

        ctk.CTkLabel(
            self.f_step5,
            text="🎉 Check-In Confirmed!",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=SUCCESS,
        ).pack(anchor="center", pady=(10, 8))

        card = ctk.CTkFrame(
            self.f_step5,
            fg_color=BG_CARD,
            corner_radius=14,
            border_width=1,
            border_color=SUCCESS,
        )
        card.pack(fill="x", padx=20, pady=10)

        self.s5_details = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=15),
            text_color=TEXT_PRIMARY,
            justify="left",
        )
        self.s5_details.pack(anchor="w", padx=20, pady=18)

        btns = ctk.CTkFrame(self.f_step5, fg_color="transparent")
        btns.pack(fill="x", padx=20, pady=10)

        ctk.CTkButton(
            btns,
            text="🏠 Return to Home",
            height=48,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._finish_and_home,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="➕ New Check-In",
            height=48,
            corner_radius=12,
            fg_color=BG_CARD,
            hover_color=BG_CARD_HOVER,
            border_width=1,
            border_color=BORDER_SUBTLE,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.reset_wizard,
        ).pack(side="left", fill="x", expand=True, padx=(8, 0))

    def _finish_and_home(self):
        self.reset_wizard()
        self.on_home()

    def reset_wizard(self):
        self.otp_verified = False
        self.s2_name.delete(0, "end")
        self.s2_phone.delete(0, "end")
        self.s2_roll.delete(0, "end")
        self.s2_purpose.delete(0, "end")
        self.s3_otp_entry.delete(0, "end")
        self.s2_err.configure(text="")
        self.s4_err.configure(text="")
        self.s3_status.configure(
            text="Tap 'Send 6-Digit OTP' to receive your verification code.",
            text_color=WARNING,
        )
        self._show_step(1)

    def update_status(self, ok: bool, data: dict, clock_text: str):
        self.navbar.update_status(ok, data, clock_text)
