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
from threading import Lock
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from auth import office_hod_id
from limits import limit, public_limit
from sqlalchemy.orm import Session

from database import get_db
from routers.academics import recorded_number
from routers.office import availability_data, ticket_summary
from models.models import (
    HODAvailability,
    StudentCore,
    StudentAttendance,
    StudentPersonalInfo,
    VisitLog,
)

router = APIRouter(prefix="/api/bot", tags=["Kiosk Bot"], dependencies=[Depends(public_limit)])

OTP_TTL_SECONDS = 300
MAX_OTP_ATTEMPTS = 5
_lock = Lock()
_otp_store = {}
_visit_grants = {}
_receipts = {}
RECEIPT_IDLE_SECONDS = 120


class VisitCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    role: Literal["Parent", "Student", "Faculty", "Guest", "Alumni"]
    name: str = Field(min_length=1, max_length=100)
    contact: str = Field(min_length=1, max_length=50)
    student_id: str | None = Field(None, max_length=20)
    purpose: str = Field(min_length=1, max_length=1000)
    verification_token: str | None = Field(None, max_length=100)


class OTPRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    roll_number: str = Field(min_length=1, max_length=20)
    parent_phone: str = Field(min_length=1, max_length=50)
    visitor_role: Literal["Parent", "Student", "auto"] = "Parent"
    purpose: Literal["checkin", "records"] = "records"


class OTPVerify(OTPRequest):
    otp: str = Field(pattern=r"^[0-9]{6}$")


def _normalize_phone(phone: Optional[str]) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    return digits if len(digits) == 10 else ""


def _registered_student(db, roll, phone, role):
    student = db.query(StudentCore).filter_by(roll_number=roll).first()
    if student and phone:
        rows = db.query(StudentPersonalInfo).filter_by(student_id=student.student_id).limit(2).all()
        if len(rows) == 1:
            p = rows[0]
            if role in ("Student", "auto") and phone == _normalize_phone(p.phone_number):
                return student, "Student"
            if role in ("Parent", "auto"):
                for label, number in (("Father", p.father_phone), ("Mother", p.mother_phone)):
                    if phone == _normalize_phone(number):
                        return student, label
    raise HTTPException(403, "Unable to verify the supplied details.")


def _expire():
    now = time.monotonic()
    for store in (_otp_store, _visit_grants, _receipts):
        for key in [k for k, record in store.items() if record["expires_at"] <= now]:
            del store[key]


def _send_sms(phone_10: str, otp: str) -> bool:
    message = f"AcademicFlow verification code {otp}. Valid for 5 minutes. Do not share."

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
            with urllib.request.urlopen(req, timeout=6) as resp:
                if 200 <= resp.status < 300:
                    return True
        except urllib.error.URLError:
            return False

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
            with urllib.request.urlopen(req, timeout=6) as resp:
                if 200 <= resp.status < 300:
                    return True
        except urllib.error.URLError:
            return False

    return False


# ── GET /api/bot/status — HOD availability for the kiosk ─────────────────────
@router.get("/status")
def get_kiosk_status(db: Session = Depends(get_db), office_id: int = Depends(office_hod_id)):
    availability = db.query(HODAvailability).filter(HODAvailability.hod_id == office_id).first()
    return availability_data(availability)


# ── POST /api/bot/log-visit — Raspberry Pi kiosk submits visitor ──────────────
@router.post("/log-visit", status_code=201)
def log_visit(payload: VisitCreate, db: Session = Depends(get_db), office_id: int = Depends(office_hod_id)):
    related_student_db_id = None
    if payload.role in ("Parent", "Student"):
        if not payload.verification_token or not payload.student_id:
            raise HTTPException(403, "Verify the registered mobile before checking in.")
        phone = _normalize_phone(payload.contact)
        student, relation = _registered_student(db, payload.student_id.upper(), phone, payload.role)
        with _lock:
            _expire()
            grant = _visit_grants.get(payload.verification_token)
            if not grant or grant["identity"] != (student.student_id, phone, payload.role, relation):
                raise HTTPException(403, "Verify the registered mobile again.")
            del _visit_grants[payload.verification_token]
        related_student_db_id = student.student_id

    hod_status = db.query(HODAvailability).filter(HODAvailability.hod_id == office_id).first()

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

    receipt = secrets.token_urlsafe(32)
    with _lock:
        _expire()
        _receipts[receipt] = {"visit_id": visit.visit_id, "office": office_id,
                              "expires_at": time.monotonic() + RECEIPT_IDLE_SECONDS}
    status = availability_data(hod_status)
    return {
        "message": "Visit logged successfully",
        "hod_available": status["is_available"],
        "status_message": status["status_message"],
        "estimated_return_time": status["estimated_return_time"],
        "receipt": receipt,
        **ticket_summary(db, visit),
    }


class ReceiptRequest(BaseModel):
    receipt: str = Field(min_length=32, max_length=100)


@router.post("/visit-status")
def visit_status(payload: ReceiptRequest, db: Session = Depends(get_db),
                 office_id: int = Depends(office_hod_id)):
    # Keep the short-lived receipt in the body and return no private visit fields.
    with _lock:
        _expire()
        receipt = _receipts.get(payload.receipt)
        if not receipt or receipt["office"] != office_id:
            raise HTTPException(404, "Receipt unavailable.")
        receipt["expires_at"] = time.monotonic() + RECEIPT_IDLE_SECONDS
        visit_id = receipt["visit_id"]
    visit = db.get(VisitLog, visit_id)
    if not visit:
        raise HTTPException(404, "Receipt unavailable.")
    return ticket_summary(db, visit)


@router.post("/request-otp")
def request_parent_otp(payload: OTPRequest, db: Session = Depends(get_db)):
    roll = payload.roll_number.upper()
    phone = _normalize_phone(payload.parent_phone)
    student, relation = _registered_student(db, roll, phone, payload.visitor_role)
    limit(("sms", phone), 3, 300)
    key = (roll, phone, payload.visitor_role, payload.purpose)
    otp = f"{secrets.randbelow(900000) + 100000}"
    with _lock:
        _expire()
        _otp_store.pop(key, None)
    try:
        delivered = _send_sms(phone, otp)
    except (OSError, ValueError):
        delivered = False
    if not delivered:
        raise HTTPException(503, "SMS is unavailable. Please contact the office.")
    with _lock:
        _otp_store[key] = {
            "otp_hash": hashlib.sha256(otp.encode()).digest(),
            "expires_at": time.monotonic() + OTP_TTL_SECONDS, "attempts": 0,
            "student_id": student.student_id, "relation": relation,
        }
    return {"message": "A code was sent to the registered mobile.",
            "masked_phone": f"******{phone[-4:]}", "expires_in_seconds": OTP_TTL_SECONDS}


@router.post("/verify-otp")
def verify_parent_otp(payload: OTPVerify, db: Session = Depends(get_db)):
    roll = payload.roll_number.upper()
    phone = _normalize_phone(payload.parent_phone)
    key = (roll, phone, payload.visitor_role, payload.purpose)
    with _lock:
        _expire()
        record = _otp_store.get(key)
        if not record:
            raise HTTPException(400, "Request a new verification code.")
        if not hmac.compare_digest(record["otp_hash"], hashlib.sha256(payload.otp.encode()).digest()):
            record["attempts"] += 1
            if record["attempts"] >= MAX_OTP_ATTEMPTS:
                del _otp_store[key]
                raise HTTPException(429, "Request a new verification code.")
            raise HTTPException(401, "Invalid verification code.")
        del _otp_store[key]
    student, relation = _registered_student(db, roll, phone, payload.visitor_role)
    if student.student_id != record["student_id"] or relation != record["relation"]:
        raise HTTPException(403, "Contact information changed. Verify again.")
    if payload.purpose == "checkin":
        token = secrets.token_urlsafe(32)
        with _lock:
            _visit_grants[token] = {
                "identity": (student.student_id, phone, payload.visitor_role, relation),
                "expires_at": time.monotonic() + OTP_TTL_SECONDS,
            }
        return {"verified": True, "verification_token": token}

    # Use the verified student. Loading each collection separately avoids multiplying
    # all subject, attendance, semester, midterm and lab rows in one join.
    attendances = (db.query(StudentAttendance).filter_by(student_id=student.student_id)
                   .order_by(StudentAttendance.semester.desc(), StudentAttendance.createdAt.desc(),
                             StudentAttendance.id.desc()).limit(6).all())
    latest_att = recorded_number(attendances[0].attendance_percentage, 100) if attendances else None
    summaries = sorted(student.semester_summaries, key=lambda sm: (sm.semester or 0, sm.id))
    scores = sorted(student.academic_scores, key=lambda sc: (sc.semester or 0, sc.subject_code or ""))
    sgpa = recorded_number(summaries[-1].sgpa, 10) if summaries else None
    cgpa = recorded_number(summaries[-1].cgpa, 10) if summaries else None

    return {
        "verified": True,
        "parent_relation": relation,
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
                    "attendance_percentage": recorded_number(a.attendance_percentage, 100),
                }
                for a in attendances
            ],
        },
        "academics": {
            "latest_sgpa": sgpa,
            "latest_cgpa": cgpa,
            "semester_summaries": [
                {
                    "semester": sm.semester,
                    "sgpa": recorded_number(sm.sgpa, 10),
                    "cgpa": recorded_number(sm.cgpa, 10),
                }
                for sm in summaries
            ],
            "subject_scores": [
                {
                    "semester": sc.semester,
                    "subject_code": sc.subject_code,
                    "subject_name": sc.subject_name,
                    "internal_marks": sc.internal_marks,
                    "grade_points": recorded_number(sc.grade_points, 10),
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
