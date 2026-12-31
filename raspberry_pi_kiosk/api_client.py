import os
import requests
from typing import Optional, Dict, Any


class KioskAPIClient:
    """HTTP client communicating with the AcademicFlow-AI FastAPI backend."""

    def __init__(self, base_url: Optional[str] = None, timeout: int = 8):
        self.base_url = (base_url or os.getenv("API_BASE_URL", "http://localhost:5000")).rstrip("/")
        self.timeout = timeout

    def _request(self, route, payload=None):
        url = f"{self.base_url}/api/bot/{route}"
        status = None
        try:
            response = (requests.get(url, timeout=self.timeout) if payload is None
                        else requests.post(url, json=payload, timeout=self.timeout))
            status = response.status_code
            if status in (200, 201):
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError
                if route == "status":
                    if type(data.get("is_available")) is not bool:
                        raise ValueError
                    if any(data.get(k) is not None and not isinstance(data[k], str)
                           for k in ("status_message", "estimated_return_time")):
                        raise ValueError
                if route in ("log-visit", "visit-status"):
                    if type(data.get("visit_id")) is not int or not isinstance(data.get("state"), str):
                        raise ValueError
                if route == "verify-otp" and data.get("verified") is not True:
                    raise ValueError
                return {"ok": True, "data": data}
        except (requests.RequestException, ValueError):
            status = None

        # Never display server diagnostics, validation inputs or transport exceptions.
        message = {
            400: "Request a new verification code.",
            401: "Incorrect code. Check the message and try again.",
            403: "Check the registered number, role and roll number. Verify again.",
            503: ("SMS is unavailable. Please contact the office." if route == "request-otp"
                  else "Office service unavailable. Please try again."),
            422: "Check the information you entered and try again.",
            429: "Too many attempts. Wait before requesting a new code.",
        }.get(status, "Office service unavailable. Please try again.")
        if route == "log-visit" and (status is None or status >= 500):
            message = "Could not confirm check-in. Ask the office before retrying."
        return {"ok": False, "status": status, "error": message, "expired": status == 404}

    def get_hod_status(self) -> Dict[str, Any]:
        return self._request("status")

    def log_visit(
        self,
        role: str,
        name: str,
        contact: str,
        purpose: str,
        student_id: Optional[str] = None,
        verification_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Submit visitor check-in to POST /api/bot/log-visit."""
        payload = {
            "role": role,
            "name": name,
            "contact": contact,
            "purpose": purpose,
            "student_id": student_id or None,
            "verification_token": verification_token,
        }
        return self._request("log-visit", payload)

    def visit_status(self, receipt: str) -> Dict[str, Any]:
        return self._request("visit-status", {"receipt": receipt})

    def request_parent_otp(
        self, roll_number: str, parent_phone: str, visitor_role: str = "Parent",
        purpose: str = "records",
    ) -> Dict[str, Any]:
        """Request a 6-digit OTP to be sent to the registered parent or student phone."""
        return self._request("request-otp", {
            "roll_number": roll_number, "parent_phone": parent_phone,
            "visitor_role": visitor_role, "purpose": purpose,
        })

    def verify_parent_otp(
        self,
        roll_number: str,
        parent_phone: str,
        otp: str,
        visitor_role: str = "Parent",
        purpose: str = "records",
    ) -> Dict[str, Any]:
        """Exchange a code for records or a purpose-bound check-in grant."""
        return self._request("verify-otp", {
            "roll_number": roll_number, "parent_phone": parent_phone, "otp": otp,
            "visitor_role": visitor_role, "purpose": purpose,
        })
