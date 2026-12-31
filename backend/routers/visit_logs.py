from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from auth import office_hod_id, require_office_hod
from database import get_db
from models.models import HODInfo, StudentCore, User, VisitLog
from routers.office import SLOT, as_utc, office_time, utc_now, visit_state

router = APIRouter(prefix="/api/visit_logs", tags=["Visit Logs"], dependencies=[Depends(require_office_hod)])

VALID_TRANSITIONS = {
    "Pending": {"Approved", "Scheduled", "Rejected", "Cancelled", "Completed"},
    "Scheduled": {"Scheduled", "Approved", "Completed", "Cancelled"},
    "Approved": {"Completed", "Cancelled"},
}
NEW_REQUEST = (VisitLog.action_taken == "Pending", VisitLog.status == "Queued")


def _fmt(v: VisitLog) -> dict:
    return {
        "visit_id": v.visit_id, "visitor_name": v.visitor_name,
        "visitor_role": v.visitor_role, "purpose": v.purpose,
        "status": v.status, "action_taken": v.action_taken, "state": visit_state(v),
        "check_in_time": office_time(v.check_in_time), "scheduled_time": office_time(v.scheduled_time),
        "hod_notes": v.hod_notes, "end_time": office_time(v.end_time),
        "related_student_id": v.student.student_id if v.student else None,
        "related_student_roll": v.student.roll_number if v.student else None,
        "student_name": v.student.full_name if v.student else None,
    }


def _office_visits(db: Session = Depends(get_db), office_id: int = Depends(office_hod_id)):
    # The office handles every visit. Only attach student identity in its department.
    department = (select(HODInfo.department)
                  .where(HODInfo.hod_id == office_id, HODInfo.department != "")
                  .scalar_subquery())
    student = VisitLog.student.and_(StudentCore.department == department)
    return db.query(VisitLog).options(joinedload(student))


def _visits(query, *conditions, order=VisitLog.check_in_time.desc()):
    return [_fmt(v) for v in query.filter(*conditions).order_by(order, VisitLog.visit_id).all()]


@router.get("/")
@router.get("", include_in_schema=False)
def get_all(scope: Literal["all", "active"] = "all", query=Depends(_office_visits)):
    if scope == "active":
        return _visits(query, VisitLog.action_taken.in_(["Pending", "Scheduled"]))
    return _visits(query)


@router.get("/queued")
def get_queued(query=Depends(_office_visits)):
    return _visits(query, *NEW_REQUEST, order=VisitLog.check_in_time)


class Acknowledgement(BaseModel):
    visit_ids: list[int] = Field(min_length=1, max_length=1000)


@router.put("/acknowledge-new")
def acknowledge_new(payload: Acknowledgement, db: Session = Depends(get_db)):
    count = db.query(VisitLog).filter(
        *NEW_REQUEST, VisitLog.visit_id.in_(payload.visit_ids)
    ).update({"status": "Pending"}, synchronize_session=False)
    db.commit()
    return {"message": f"{count} new requests acknowledged.", "count": count}


@router.get("/pending")
def get_pending(query=Depends(_office_visits)):
    return _visits(query, VisitLog.action_taken == "Pending", order=VisitLog.check_in_time)


@router.get("/scheduled")
def get_scheduled(query=Depends(_office_visits)):
    return _visits(query, VisitLog.action_taken == "Scheduled", order=VisitLog.scheduled_time)


@router.get("/history")
def get_history(query=Depends(_office_visits)):
    return _visits(query, VisitLog.action_taken.in_(["Completed", "Cancelled"]), order=VisitLog.end_time.desc())


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action_taken: Literal["Approved", "Scheduled", "Rejected", "Cancelled", "Completed"]
    scheduled_time: datetime | None = None
    hod_notes: str | None = Field(None, max_length=2000)
    expected_state: str | None = None
    expected_scheduled_time: datetime | None = None


@router.put("/{visit_id}/update-status")
def update_status(visit_id: int, payload: StatusUpdate, db: Session = Depends(get_db),
                  office: dict = Depends(require_office_hod), query=Depends(_office_visits)):
    # Serialize booking decisions for this office, even when the visits differ.
    db.query(User.user_id).filter_by(user_id=office["user_id"]).with_for_update().one()
    visit = db.query(VisitLog).filter_by(visit_id=visit_id).with_for_update().first()
    if not visit:
        raise HTTPException(404, "Appointment not found.")
    current, decision = visit_state(visit), payload.action_taken
    if payload.expected_state and current != payload.expected_state:
        raise HTTPException(409, "This request changed. Review the latest decision.")
    if "expected_scheduled_time" in payload.model_fields_set:
        expected = as_utc(payload.expected_scheduled_time) if payload.expected_scheduled_time else None
        if expected != visit.scheduled_time:
            raise HTTPException(409, "The appointment time changed. Refresh and try again.")
    if decision not in VALID_TRANSITIONS.get(current, set()):
        raise HTTPException(409, f"Cannot change {current} to {decision}.")
    now = utc_now()
    if decision in ("Approved", "Scheduled"):
        if decision == "Scheduled":
            if not payload.scheduled_time:
                raise HTTPException(422, "Choose a date and time.")
            start = as_utc(payload.scheduled_time)
            if start <= now:
                raise HTTPException(422, "Choose a future appointment time.")
        else:
            start = now
        conflict = db.query(VisitLog.visit_id).filter(
            VisitLog.visit_id != visit_id,
            VisitLog.action_taken == "Scheduled",
            VisitLog.scheduled_time > start - SLOT,
            VisitLog.scheduled_time < start + SLOT,
        ).with_for_update().first()
        if conflict:
            raise HTTPException(409, "This 30-minute meeting overlaps another appointment.")
        visit.action_taken = "Scheduled"
        visit.scheduled_time = start
    else:
        visit.action_taken = "Cancelled" if decision == "Rejected" else decision
        visit.end_time = now
    visit.status = decision
    if "hod_notes" in payload.model_fields_set:
        visit.hod_notes = payload.hod_notes or None
    db.commit()
    visit = query.filter(VisitLog.visit_id == visit_id).populate_existing().one()
    return {"message": "Appointment updated successfully", "visit": _fmt(visit)}
