import threading
import customtkinter as ctk
from ui.touch import attach_keyboard, mobile_digits, valid_code
from ui.verification import CodeWindow
from ui.theme import (
    office_time,
    ACCENT_BLUE,
    ACCENT_BLUE_H,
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
        self._generation = 0
        self._receipt = self._receipt_timer = None
        self.verification_token = None
        self._submitting = False

        self.navbar = TopNavBar(
            self, title="Visitor check-in", on_home=on_home, on_back=self._handle_back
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
        target.pack(fill="both", expand=True, padx=16, pady=8)

    def _handle_back(self):
        if self._submitting:
            return
        self._invalidate_otp()
        if self.step == 5 or self.step == 1:
            self.on_home()
        elif self.step == 4:
            self._show_step(2)
        else:
            self._show_step(self.step - 1)

    def _build_step1(self):
        self.f_step1 = ctk.CTkFrame(self.body, fg_color="transparent")
        ctk.CTkLabel(self.f_step1, text="Who is visiting?",
                     font=ctk.CTkFont(size=21, weight="bold")).pack()
        ctk.CTkLabel(self.f_step1, text="Parents and students need a roll number and a registered mobile.",
                     text_color=TEXT_MUTED).pack()
        grid = ctk.CTkFrame(self.f_step1, fg_color="transparent")
        grid.pack(fill="both", expand=True)
        grid.grid_columnconfigure((0, 1), weight=1, uniform="roles")
        grid.grid_rowconfigure((0, 1, 2), weight=1, uniform="rows")
        self.roles = {}
        for i, role in enumerate(("Parent", "Student", "Faculty", "Alumni", "Guest")):
            btn = ctk.CTkButton(grid, text=role, height=54, corner_radius=14,
                                font=ctk.CTkFont(size=18, weight="bold"),
                                fg_color=ACCENT_BLUE if i < 2 else BG_CARD_HOVER,
                                command=lambda r=role: self._select_role(r))
            btn.grid(row=i // 2, column=i % 2, columnspan=2 if i == 4 else 1,
                     padx=6, pady=5, sticky="nsew")
            self.roles[role] = btn

    def _select_role(self, role):
        self._invalidate_otp()
        if role != self.selected_role:
            self.s2_roll.delete(0, "end")
            self.s2_phone.delete(0, "end")
        self.selected_role = role
        self.s2_title.configure(text=f"{role} details")
        self.s2_err.configure(text="")
        if role in ("Parent", "Student"):
            self.roll_field.grid()
        else:
            self.roll_field.grid_remove()
        self._show_step(2)

    def _build_step2(self):
        self.f_step2 = ctk.CTkFrame(self.body, fg_color="transparent")
        self.s2_title = ctk.CTkLabel(self.f_step2, text="", font=ctk.CTkFont(size=20, weight="bold"))
        self.s2_title.pack(anchor="w", padx=6)
        fields = ctk.CTkFrame(self.f_step2, fg_color="transparent")
        fields.pack(fill="x")
        fields.grid_columnconfigure((0, 1), weight=1, uniform="fields")

        def field(index, title, kind="text", limit=100):
            box = ctk.CTkFrame(fields, fg_color="transparent")
            box.grid(row=index // 2, column=index % 2, sticky="ew", padx=6, pady=3)
            ctk.CTkLabel(box, text=title, text_color=TEXT_MUTED).pack(anchor="w")
            entry = ctk.CTkEntry(box, height=48, font=ctk.CTkFont(size=16))
            entry.pack(fill="x")
            attach_keyboard(entry, title, kind=kind, limit=limit, sensitive=kind == "phone")
            return entry

        self.s2_name = field(0, "Full name")
        self.s2_phone = field(1, "Mobile number (10 digits)", "phone", 12)
        self.s2_purpose = field(2, "Purpose of visit", limit=1000)
        self.s2_roll = field(3, "Student roll number", "roll", 20)
        self.roll_field = self.s2_roll.master
        self.s2_err = ctk.CTkLabel(self.f_step2, text="", text_color=DANGER)
        self.s2_err.pack(pady=4)
        self.s2_continue = ctk.CTkButton(self.f_step2, text="Continue", height=50,
                                         fg_color=ACCENT_BLUE, command=self._validate_step2)
        self.s2_continue.pack(fill="x", padx=6)

    def _invalidate_otp(self):
        self._generation += 1
        self.verification_token = None
        self.s3_otp_entry.delete(0, "end")
        self.codes.reset()

    def _run_request(self, operation, callback):
        generation = self._generation

        def run():
            result = operation()
            self.after(0, lambda: callback(result) if generation == self._generation else None)

        threading.Thread(target=run, daemon=True).start()

    def _validate_step2(self):
        name = self.s2_name.get().strip()
        phone = mobile_digits(self.s2_phone.get())
        roll = self.s2_roll.get().strip()
        purpose = self.s2_purpose.get().strip()
        registered = self.selected_role in ("Parent", "Student")
        if not name or len(name) > 100 or not purpose or len(purpose) > 1000:
            self.s2_err.configure(text="Enter your name (up to 100 characters) and purpose (up to 1000).")
            return
        if not phone:
            self.s2_err.configure(text="Enter a 10-digit mobile number.")
            return
        if registered and not 1 <= len(roll) <= 20:
            self.s2_err.configure(text="Enter the student roll number (up to 20 characters).")
            return
        self.s2_err.configure(text="")
        if registered:
            self._invalidate_otp()
            self.s3_info.configure(text=f"{self.selected_role} mobile ending in {phone[-4:]}")
            self._show_step(3)
        else:
            self._prepare_step4()
            self._show_step(4)

    def _build_step3(self):
        self.f_step3 = ctk.CTkFrame(self.body, fg_color="transparent")
        ctk.CTkLabel(self.f_step3, text="Verify your mobile number",
                     font=ctk.CTkFont(size=21, weight="bold")).pack(pady=6)
        self.s3_info = ctk.CTkLabel(self.f_step3, text="", text_color=TEXT_CYAN)
        self.s3_info.pack()
        self.s3_status = ctk.CTkLabel(self.f_step3, text="")
        self.s3_status.pack(pady=8)
        self.s3_otp_entry = ctk.CTkEntry(self.f_step3, height=50, width=330, justify="center",
                                         font=ctk.CTkFont(size=20))
        self.s3_otp_entry.pack(pady=6)
        attach_keyboard(self.s3_otp_entry, "Six-digit verification code", kind="code", limit=6, sensitive=True)
        self.s3_otp_entry.bind("<Return>", lambda _: self._verify_otp())
        actions = ctk.CTkFrame(self.f_step3, fg_color="transparent")
        actions.pack(pady=10)
        self.s3_send_btn = ctk.CTkButton(actions, height=50, width=175, command=self._send_otp)
        self.s3_send_btn.pack(side="left", padx=5)
        self.s3_verify_btn = ctk.CTkButton(actions, text="Verify code", height=50, width=175, command=self._verify_otp)
        self.s3_verify_btn.pack(side="left", padx=5)
        self.codes = CodeWindow(self.s3_send_btn, self.s3_verify_btn, self.s3_status)

    def _send_otp(self):
        if not self.codes.begin(False):
            return
        self.s3_otp_entry.delete(0, "end")
        roll, phone, role = self.s2_roll.get().strip(), mobile_digits(self.s2_phone.get()), self.selected_role
        self._run_request(
            lambda: self.api.request_parent_otp(roll, phone, visitor_role=role, purpose="checkin"),
            self.codes.sent,
        )

    def _verify_otp(self):
        otp = self.s3_otp_entry.get().strip()
        if not valid_code(otp):
            self.s3_status.configure(text="Enter all six digits.", text_color=DANGER)
            return
        if not self.codes.begin(True):
            return
        self.s3_otp_entry.delete(0, "end")
        roll, phone, role = self.s2_roll.get().strip(), mobile_digits(self.s2_phone.get()), self.selected_role
        self._run_request(
            lambda: self.api.verify_parent_otp(roll, phone, otp, visitor_role=role, purpose="checkin"),
            self._on_otp_verified,
        )

    def _on_otp_verified(self, res):
        if res.get("ok") and res["data"].get("verification_token"):
            self.winfo_toplevel().keyboard.dismiss()
            self.codes.reset()
            self.verification_token = res["data"]["verification_token"]
            self._prepare_step4()
            self._show_step(4)
        else:
            self.codes.failed(res)

    def _build_step4(self):
        self.f_step4 = ctk.CTkFrame(self.body, fg_color="transparent")
        ctk.CTkLabel(self.f_step4, text="Review your visit",
                     font=ctk.CTkFont(size=21, weight="bold")).pack(pady=5)
        self.s4_office = ctk.CTkLabel(self.f_step4, text="", text_color=TEXT_CYAN)
        self.s4_office.pack()
        self.s4_summary = ctk.CTkLabel(self.f_step4, text="", justify="left", font=ctk.CTkFont(size=16))
        self.s4_summary.pack(pady=10)
        self.s4_err = ctk.CTkLabel(self.f_step4, text="", text_color=DANGER)
        self.s4_err.pack(pady=5)
        self.s4_submit_btn = ctk.CTkButton(self.f_step4, height=50, text="Submit check-in to HOD",
                                           command=self._submit_visit)
        self.s4_submit_btn.pack(fill="x", padx=20, pady=6)

    def _prepare_step4(self):
        def preview(entry, limit):
            value = " ".join(entry.get().split())
            return value if len(value) <= limit else value[:limit - 1] + "…"

        phone = mobile_digits(self.s2_phone.get())
        self.s4_summary.configure(text=(
            f"{self.selected_role}   ·   {preview(self.s2_name, 28)}\n"
            f"Mobile ending in {phone[-4:]}\n"
            f"Purpose    {preview(self.s2_purpose, 34)}\n\n"
            "Tap Back to change your details."
        ))
        self.s4_err.configure(text="")

    def _submit_visit(self):
        if self._submitting:
            return
        if self.selected_role in ("Parent", "Student") and not self.verification_token:
            self.s4_err.configure(text="OTP verification is required before submitting.")
            return

        self._submitting = True
        self.s4_submit_btn.configure(state="disabled", text="Submitting...")

        visit = dict(
            role=self.selected_role, name=self.s2_name.get().strip(),
            contact=mobile_digits(self.s2_phone.get()), purpose=self.s2_purpose.get().strip(),
            student_id=self.s2_roll.get().strip() if self.selected_role in ("Parent", "Student") else None,
            verification_token=self.verification_token,
        )
        self._run_request(lambda: self.api.log_visit(**visit), self._on_submitted)

    def _on_submitted(self, res: dict):
        self._submitting = False
        self.s4_submit_btn.configure(state="normal", text="Submit check-in to HOD")
        if not res.get("ok"):
            if res.get("status") == 403 and self.verification_token:
                self._invalidate_otp()
                self.s3_status.configure(text="Please verify again before submitting.", text_color=DANGER)
                self._show_step(3)
                return
            self.s4_err.configure(text=res.get("error") or "Failed to log visit.")
            return

        data = res["data"]
        self.verification_token = None
        self._clear_details()
        self._receipt = data.get("receipt")
        self._ticket = data["visit_id"]
        self._show_step(5)
        self._show_decision({"ok": True, "data": data})
        self.voice.speak(f"Your check-in ticket number is {self._ticket}.")

    def _refresh_ticket(self):
        self._receipt_timer = None
        receipt = self._receipt
        if receipt and self.step == 5:
            self._run_request(lambda: self.api.visit_status(receipt), self._show_decision)

    def _show_decision(self, result):
        # Polling must never reset the visitor's inactivity timer.
        if self.step != 5:
            return
        keep_polling = True
        if result.get("ok"):
            data = result["data"]
            state = data.get("state", "Pending")
            position = data.get("queue_position")
            text = {
                "Pending": "Waiting for the HOD" + (f" • Queue position {position}" if position else ""),
                "Approved": "Approved • Please meet the HOD now.",
                "Scheduled": "Appointment • " + office_time(data.get("scheduled_time")),
                "Rejected": "Your request was declined. Please contact the office.",
                "Cancelled": "Your visit has been cancelled.",
                "Completed": "Your visit is complete. Thank you.",
            }.get(state, "Please contact the office.")
            keep_polling = state in ("Pending", "Approved", "Scheduled")
        elif result.get("expired"):
            text = "Live updates ended. Please contact the office with your ticket number."
            keep_polling = False
        else:
            text = "Cannot reach the office. Retrying…"
        self.s5_details.configure(text=f"Visit ticket #{self._ticket}\n{text}")
        if keep_polling and self._receipt:
            self._receipt_timer = self.after(5000, self._refresh_ticket)
        else:
            self._receipt = None

    # ── STEP 5: Confirmation Screen ───────────────────────────────────────────
    def _build_step5(self):
        self.f_step5 = ctk.CTkFrame(self.body, fg_color="transparent")

        ctk.CTkLabel(
            self.f_step5,
            text="Check-in confirmed",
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
        self.s5_details.pack(anchor="w", padx=20, pady=(14, 6))
        ctk.CTkLabel(card, text="Updates are shown here until you leave or the screen times out.",
                     text_color=TEXT_MUTED).pack(anchor="w", padx=20, pady=(0, 10))

        btns = ctk.CTkFrame(self.f_step5, fg_color="transparent")
        btns.pack(fill="x", padx=20, pady=10)

        ctk.CTkButton(
            btns,
            text="Return home",
            height=48,
            corner_radius=12,
            fg_color=ACCENT_BLUE,
            hover_color=ACCENT_BLUE_H,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._finish_and_home,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="New check-in",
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
        self.on_home()

    def reset_wizard(self):
        self.voice.cancel()
        if self._receipt_timer is not None:
            self.after_cancel(self._receipt_timer)
        self._receipt = self._receipt_timer = self._ticket = None
        self._clear_details()
        self._submitting = False
        self.s4_submit_btn.configure(state="normal", text="Submit check-in to HOD")
        self.s5_details.configure(text="")
        self._show_step(1)

    def _clear_details(self):
        self._invalidate_otp()
        for label in (self.s2_err, self.s3_info, self.s4_summary, self.s4_err):
            label.configure(text="")
        for field in (self.s2_name, self.s2_phone, self.s2_roll, self.s2_purpose):
            field.delete(0, "end")

    def update_status(self, ok: bool, data: dict, clock_text: str):
        self.navbar.update_status(ok, data, clock_text)
        message = "Office status offline. Check your connection before submitting."
        if ok:
            message = "HOD available" if data.get("is_available") else "HOD unavailable"
            if not data.get("is_available") and data.get("estimated_return_time"):
                message += " · Expected back " + office_time(data["estimated_return_time"])
            message += " · The office will review your request."
        self.s4_office.configure(text=message)
