import os
import requests
from typing import Optional, Dict, Any


class KioskAPIClient:
    """HTTP client communicating with the AcademicFlow-AI FastAPI backend."""

    def __init__(self, base_url: Optional[str] = None, timeout: int = 8):
        self.base_url = (base_url or os.getenv("API_BASE_URL", "http://localhost:5000")).rstrip("/")
        self.timeout = timeout

    def get_hod_status(self) -> Dict[str, Any]:
        """Fetch live HOD availability from GET /api/bot/status."""
        try:
            resp = requests.get(f"{self.base_url}/api/bot/status", timeout=self.timeout)
            resp.raise_for_status()
            return {"ok": True, "data": resp.json()}
        except requests.RequestException as exc:
            return {
                "ok": False,
                "error": str(exc),
                "data": {
                    "is_available": False,
                    "status_message": "Unable to reach server",
                    "estimated_return_time": None,
                },
            }

    def log_visit(
        self,
        role: str,
        name: str,
        contact: str,
        purpose: str,
        student_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Submit visitor check-in to POST /api/bot/log-visit."""
        payload = {
            "role": role,
            "name": name,
            "contact": contact,
            "purpose": purpose,
            "student_id": student_id or None,
        }
        try:
            resp = requests.post(
                f"{self.base_url}/api/bot/log-visit",
                json=payload,
                timeout=self.timeout,
            )
            data = resp.json()
            if resp.status_code in (200, 201):
                return {"ok": True, "data": data}
            return {"ok": False, "error": data.get("detail", f"HTTP {resp.status_code}")}
        except requests.RequestException as exc:
            return {"ok": False, "error": f"Connection error: {exc}"}

    def request_parent_otp(
        self, roll_number: str, parent_phone: str, visitor_role: str = "Parent"
    ) -> Dict[str, Any]:
        """Request a 6-digit OTP to be sent to the registered parent or student phone."""
        try:
            resp = requests.post(
                f"{self.base_url}/api/bot/request-otp",
                json={
                    "roll_number": roll_number,
                    "parent_phone": parent_phone,
                    "visitor_role": visitor_role,
                },
                timeout=self.timeout,
            )
            data = resp.json()
            if resp.status_code == 200:
                return {"ok": True, "data": data}
            return {"ok": False, "error": data.get("detail", f"HTTP {resp.status_code}")}
        except requests.RequestException as exc:
            return {"ok": False, "error": f"Connection error: {exc}"}

    def verify_parent_otp(
        self,
        roll_number: str,
        parent_phone: str,
        otp: str,
        visitor_role: str = "Parent",
    ) -> Dict[str, Any]:
        """Verify parent/student OTP and retrieve student marks and attendance."""
        try:
            resp = requests.post(
                f"{self.base_url}/api/bot/verify-otp",
                json={
                    "roll_number": roll_number,
                    "parent_phone": parent_phone,
                    "otp": otp,
                    "visitor_role": visitor_role,
                },
                timeout=self.timeout,
            )
            data = resp.json()
            if resp.status_code == 200:
                return {"ok": True, "data": data}
            return {"ok": False, "error": data.get("detail", f"HTTP {resp.status_code}")}
        except requests.RequestException as exc:
            return {"ok": False, "error": f"Connection error: {exc}"}
