"""Shared kiosk countdowns. Only the server can accept a verification code."""
import math
import time
from ui.theme import DANGER, TEXT_CYAN, TEXT_MUTED


class CodeWindow:
    def __init__(self, send, verify, label):
        self.send, self.verify, self.label = send, verify, label
        self.action = verify.cget('text')
        self.timer = None
        self.reset()

    def reset(self):
        if self.timer is not None:
            self.label.after_cancel(self.timer)
        self.timer = None
        self.deadline = self.resend_at = 0
        self.busy = False
        self.send.configure(state="normal", text="Send code")
        self.verify.configure(state="disabled", text=self.action)
        self.label.configure(text="Use the registered mobile number.", text_color=TEXT_MUTED)

    def begin(self, verifying):
        now = time.monotonic()
        if self.busy or (verifying and now >= self.deadline) or (not verifying and now < self.resend_at):
            return False
        if self.timer is not None:
            self.label.after_cancel(self.timer)
            self.timer = None
        self.busy = True
        self.send.configure(state="disabled")
        self.verify.configure(state="disabled")
        self.label.configure(text="Checking code…" if verifying else "Sending code…", text_color=TEXT_CYAN)
        return True

    def sent(self, result):
        self.reset()
        if not result.get("ok"):
            self.label.configure(text=result.get("error") or "Unable to send a code.", text_color=DANGER)
            return
        now = time.monotonic()
        ttl = result.get("data", {}).get("expires_in_seconds", 300)
        self.deadline = now + (ttl if type(ttl) is int and 0 < ttl <= 300 else 300)
        self.resend_at = min(self.deadline, now + 30)
        self.label.configure(text="Code sent. Enter the six digits from the message.", text_color=TEXT_CYAN)
        self._tick()

    def failed(self, result):
        self.busy = False
        if result.get("status") in (400, 403, 429):
            self.reset()
        else:
            self._tick()
        self.label.configure(text=result.get("error") or "Check the code and try again.", text_color=DANGER)

    def _tick(self):
        self.timer = None
        now = time.monotonic()
        remaining = math.ceil(self.deadline - now)
        if remaining <= 0:
            self.reset()
            self.label.configure(text="This code expired. Request a new code.", text_color=DANGER)
            return
        wait = math.ceil(self.resend_at - now)
        self.verify.configure(state="normal", text=f"{self.action} · {remaining // 60}:{remaining % 60:02d}")
        self.send.configure(state="disabled" if wait > 0 else "normal",
                            text=f"Resend in {wait}s" if wait > 0 else "Resend code")
        self.timer = self.label.after(1000, self._tick)
