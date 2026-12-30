import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from database import get_db
from models.models import (
    HODAvailability,
    StudentCore,
    StudentPersonalInfo,
    VisitLog,
)

router = APIRouter(prefix="/api/bot", tags=["Kiosk Bot"])

OTP_TTL_SECONDS = 300  # 5 minutes
MAX_OTP_ATTEMPTS = 5
# In-memory OTP store keyed by (roll_number, normalized_10_digit_phone)
_otp_store: Dict[Tuple[str, str], dict] = {}


class VisitCreate(BaseModel):
    role: str
    name: str
    contact: str
    student_id: Optional[str] = None
    purpose: str


class OTPRequest(BaseModel):
    roll_number: str
    parent_phone: str
    visitor_role: str = "Parent"


class OTPVerify(BaseModel):
    roll_number: str
    parent_phone: str
    otp: str
    visitor_role: str = "Parent"


def _normalize_phone(phone: Optional[str]) -> str:
    """Extract digits and keep the last 10 digits for consistent matching."""
    if not phone:
        return ""
    digits = re.sub(r"\D", "", str(phone))
    return digits[-10:] if len(digits) >= 10 else digits


def _hash_otp(otp: str) -> str:
    return hashlib.sha256(otp.encode("utf-8")).hexdigest()


def _send_sms(phone_10: str, otp: str, student_name: str) -> Tuple[str, Optional[str]]:
    """
    Send OTP via Twilio or Fast2SMS if configured in environment variables.
    Falls back to simulation mode for local/offline testing.
    """
    message = (
        f"AcademicFlow-AI Kiosk: Your OTP to access {student_name}'s academic "
        f"details is {otp}. Valid for 5 minutes. Do not share."
    )

    twilio_sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
    twilio_token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    twilio_from = os.getenv("TWILIO_FROM_NUMBER", "").strip()
    country_code = os.getenv("DEFAULT_COUNTRY_CODE", "+91").strip()

    if twilio_sid and twilio_token and twilio_from:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{twilio_sid}/Messages.json"
        to_number = phone_10 if phone_10.startswith("+") else f"{country_code}{phone_10}"
        data = urllib.parse.urlencode(
            {"To": to_number, "From": twilio_from, "Body": message}
        ).encode("utf-8")
        auth_bytes = f"{twilio_sid}:{twilio_token}".encode("utf-8")
        headers = {
            "Authorization": f"Basic {base64.b64encode(auth_bytes).decode('ascii')}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 300:
                    return "twilio", None
        except urllib.error.URLError as exc:
            return "error", f"Twilio SMS failed: {exc}"

    fast2sms_key = os.getenv("FAST2SMS_API_KEY", "").strip()
    if fast2sms_key:
        url = "https://www.fast2sms.com/dev/bulkV2"
        payload = json.dumps(
            {
                "route": "q",
                "message": message,
                "language": "english",
                "flash": 0,
                "numbers": phone_10,
            }
        ).encode("utf-8")
        headers = {
            "authorization": fast2sms_key,
            "Content-Type": "application/json",
        }
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if 200 <= resp.status < 300:
                    return "fast2sms", None
        except urllib.error.URLError as exc:
            return "error", f"Fast2SMS failed: {exc}"

    print(f"[OTP SIMULATION] To: {phone_10} | Student: {student_name} | OTP: {otp}")
    return "simulation", None


# ── GET /api/bot/status — HOD availability for the kiosk ─────────────────────
@router.get("/status")
def get_kiosk_status(db: Session = Depends(get_db)):
    availability = db.query(HODAvailability).filter(HODAvailability.hod_id == 2).first()
    if not availability:
        return {
            "is_available": False,
            "status_message": "Status unavailable",
            "estimated_return_time": None,
        }
    return {
        "is_available": availability.is_available,
        "status_message": availability.status_message,
        "estimated_return_time": availability.estimated_return_time,
    }


# ── POST /api/bot/log-visit — Raspberry Pi kiosk submits visitor ──────────────
@router.post("/log-visit", status_code=201)
def log_visit(payload: VisitCreate, db: Session = Depends(get_db)):
    if not all([payload.role, payload.name, payload.contact, payload.purpose]):
        raise HTTPException(
            status_code=400, detail="Role, Name, Contact, and Purpose are required."
        )

    related_student_db_id = None
    normalized = payload.role.lower()
    if normalized in ("parent", "student"):
        if not payload.student_id:
            raise HTTPException(
                status_code=400,
                detail="Student Roll Number is required for Parents and Students.",
            )
        student_roll = str(payload.student_id).strip().upper()
        student = (
            db.query(StudentCore).filter(StudentCore.roll_number == student_roll).first()
        )
        if not student:
            raise HTTPException(
                status_code=404,
                detail=f"Student with roll number '{student_roll}' not found.",
            )
        related_student_db_id = student.student_id

    hod_status = db.query(HODAvailability).filter(HODAvailability.hod_id == 2).first()

    visit = VisitLog(
        visitor_name=payload.name,
        visitor_role=payload.role,
        related_student_id=related_student_db_id,
        purpose=payload.purpose,
        status="Queued",
        action_taken="Pending",
        alert_sent=False,
    )
    db.add(visit)
    db.commit()
    db.refresh(visit)

    return {
        "message": "Visit logged successfully",
        "hod_available": hod_status.is_available if hod_status else False,
        "status_message": (
            hod_status.status_message if hod_status else "Currently unavailable"
        ),
        "estimated_return_time": (
            hod_status.estimated_return_time if hod_status else None
        ),
        "visit_id": visit.visit_id,
    }


# ── POST /api/bot/request-otp — Send OTP to verified parent or student mobile ─
@router.post("/request-otp")
def request_parent_otp(payload: OTPRequest, db: Session = Depends(get_db)):
    roll = payload.roll_number.strip().upper()
    entered_phone = _normalize_phone(payload.parent_phone)
    role_key = payload.visitor_role.strip().lower()
    is_student = role_key == "student"

    if not roll or len(entered_phone) < 10:
        who = "Student" if is_student else "Parent"
        raise HTTPException(
            status_code=400,
            detail=f"Valid Student Roll Number and 10-digit {who} Mobile Number are required.",
        )

    student = db.query(StudentCore).filter(StudentCore.roll_number == roll).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{roll}' not found.")

    personal_rows = (
        db.query(StudentPersonalInfo)
        .filter(StudentPersonalInfo.student_id == student.student_id)
        .all()
    )
    if not personal_rows:
        raise HTTPException(
            status_code=404,
            detail="Contact details are not registered for this student.",
        )

    student_phones = {_normalize_phone(p.phone_number) for p in personal_rows if _normalize_phone(p.phone_number)}
    father_phones = {_normalize_phone(p.father_phone) for p in personal_rows if _normalize_phone(p.father_phone)}
    mother_phones = {_normalize_phone(p.mother_phone) for p in personal_rows if _normalize_phone(p.mother_phone)}

    if is_student:
        if entered_phone in student_phones:
            relation_label = "Student"
        else:
            raise HTTPException(
                status_code=403,
                detail="Mobile number does not match the registered Student mobile number.",
            )
    elif role_key == "auto":
        if entered_phone in student_phones:
            relation_label = "Student"
        elif entered_phone in father_phones:
            relation_label = "Father"
        elif entered_phone in mother_phones:
            relation_label = "Mother"
        else:
            raise HTTPException(
                status_code=403,
                detail="Mobile number does not match the registered Student or Parent number.",
            )
    else:
        if entered_phone in father_phones:
            relation_label = "Father"
        elif entered_phone in mother_phones:
            relation_label = "Mother"
        else:
            raise HTTPException(
                status_code=403,
                detail="Mobile number does not match the registered Father or Mother number.",
            )

    otp = f"{secrets.randbelow(900000) + 100000}"
    _otp_store[(roll, entered_phone, role_key)] = {
        "otp_hash": _hash_otp(otp),
        "expires_at": time.time() + OTP_TTL_SECONDS,
        "attempts": 0,
        "parent_relation": relation_label,
    }

    sms_mode, sms_err = _send_sms(entered_phone, otp, student.full_name)
    if sms_mode == "error":
        raise HTTPException(status_code=502, detail=sms_err)

    masked_phone = f"******{entered_phone[-4:]}"
    response = {
        "message": f"OTP sent to {relation_label}'s registered mobile ({masked_phone}).",
        "masked_phone": masked_phone,
        "parent_relation": relation_label,
        "expires_in_seconds": OTP_TTL_SECONDS,
        "sms_mode": sms_mode,
    }
    if sms_mode == "simulation" and os.getenv("OTP_DEV_MODE", "true").lower() == "true":
        response["dev_otp"] = otp
    return response


# ── POST /api/bot/verify-otp — Verify OTP and return student marks/attendance ─
@router.post("/verify-otp")
def verify_parent_otp(payload: OTPVerify, db: Session = Depends(get_db)):
    roll = payload.roll_number.strip().upper()
    entered_phone = _normalize_phone(payload.parent_phone)
    role_key = payload.visitor_role.strip().lower()
    otp = payload.otp.strip()

    key = (roll, entered_phone, role_key)
    record = _otp_store.get(key)
    if not record:
        raise HTTPException(
            status_code=400, detail="No active OTP found. Please request a new OTP."
        )

    if time.time() > record["expires_at"]:
        _otp_store.pop(key, None)
        raise HTTPException(
            status_code=400, detail="OTP has expired. Please request a new OTP."
        )

    if record["attempts"] >= MAX_OTP_ATTEMPTS:
        _otp_store.pop(key, None)
        raise HTTPException(
            status_code=429,
            detail="Too many failed OTP attempts. Please request a new OTP.",
        )

    if not hmac.compare_digest(record["otp_hash"], _hash_otp(otp)):
        record["attempts"] += 1
        remaining = MAX_OTP_ATTEMPTS - record["attempts"]
        raise HTTPException(
            status_code=401,
            detail=f"Invalid OTP. {remaining} attempt(s) remaining.",
        )

    # Single-use: remove OTP after successful verification
    _otp_store.pop(key, None)

    student = (
        db.query(StudentCore)
        .options(
            joinedload(StudentCore.academic_scores),
            joinedload(StudentCore.semester_summaries),
            joinedload(StudentCore.attendances),
            joinedload(StudentCore.midterm_scores),
            joinedload(StudentCore.lab_exams),
        )
        .filter(StudentCore.roll_number == roll)
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student record not found.")

    attendances = sorted(student.attendances, key=lambda a: a.id, reverse=True)
    latest_att = attendances[0].attendance_percentage if attendances else None

    summaries = sorted(student.semester_summaries, key=lambda sm: sm.semester)
    latest_summary = summaries[-1] if summaries else None

    scores = sorted(
        student.academic_scores, key=lambda sc: (sc.semester or 0, sc.subject_code or "")
    )
    if latest_summary:
        cgpa = float(latest_summary.cgpa) if latest_summary.cgpa is not None else None
        sgpa = float(latest_summary.sgpa) if latest_summary.sgpa is not None else None
    elif scores:
        pts = [float(sc.grade_points or 0) for sc in scores]
        cgpa = round(sum(pts) / len(pts), 2)
        sgpa = cgpa
    else:
        cgpa = None
        sgpa = None

    return {
        "verified": True,
        "parent_relation": record["parent_relation"],
        "student": {
            "roll_number": student.roll_number,
            "full_name": student.full_name,
            "department": student.department,
            "year_group": student.year_group,
            "section": student.section or "N/A",
        },
        "attendance": {
            "latest_percentage": latest_att,
            "records": [
                {
                    "semester": a.semester,
                    "month": a.month,
                    "attendance_percentage": a.attendance_percentage,
                }
                for a in attendances[:6]
            ],
        },
        "academics": {
            "latest_sgpa": sgpa,
            "latest_cgpa": cgpa,
            "semester_summaries": [
                {
                    "semester": sm.semester,
                    "sgpa": float(sm.sgpa) if sm.sgpa is not None else None,
                    "cgpa": float(sm.cgpa) if sm.cgpa is not None else None,
                }
                for sm in summaries
            ],
            "subject_scores": [
                {
                    "semester": sc.semester,
                    "subject_code": sc.subject_code,
                    "subject_name": sc.subject_name,
                    "internal_marks": sc.internal_marks,
                    "grade_points": (
                        float(sc.grade_points) if sc.grade_points is not None else None
                    ),
                }
                for sc in scores
            ],
        },
        "midterms": [
            {
                "semester": m.semester,
                "subject_name": m.subject_name,
                "midterm_number": m.midterm_number,
                "marks": m.marks,
            }
            for m in student.midterm_scores
        ],
        "labs": [
            {
                "semester": l.semester,
                "lab_name": l.lab_name,
                "internal_marks": l.internal_marks,
                "external_marks": l.external_marks,
            }
            for l in student.lab_exams
        ],
    }
