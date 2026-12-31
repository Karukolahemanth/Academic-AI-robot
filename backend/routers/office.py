"""Shared clock and display rules for the single HOD office.

Existing MySQL DATETIME fields hold naive UTC. Serialize explicit IST offsets.
"""
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import and_, or_

from models.models import VisitLog

IST = timezone(timedelta(hours=5, minutes=30), "IST")
SLOT = timedelta(minutes=30)


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def as_utc(value: datetime):
    if value.tzinfo is None:
        raise HTTPException(422, "Include a time zone with the selected time.")
    return value.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)


def office_time(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc).astimezone(IST)


def availability_data(row):
    available = bool(row and row.is_available)
    estimate = row.estimated_return_time if row and not available else None
    if estimate and estimate <= utc_now():
        estimate = None
    return {
        "is_available": available,
        "status_message": row.status_message if row else "Status unavailable",
        "estimated_return_time": office_time(estimate),
    }


def visit_state(visit):
    # Keep the existing MySQL action enum and distinguish two outcomes via status.
    if visit.action_taken == "Scheduled" and visit.status == "Approved":
        return "Approved"
    if visit.action_taken == "Cancelled" and visit.status == "Rejected":
        return "Rejected"
    return visit.action_taken


def ticket_summary(db, visit):
    state = visit_state(visit)
    position = None
    if state == "Pending":
        ahead = db.query(VisitLog).filter(
            VisitLog.action_taken == "Pending",
            or_(VisitLog.check_in_time < visit.check_in_time,
                and_(VisitLog.check_in_time == visit.check_in_time,
                     VisitLog.visit_id < visit.visit_id)),
        ).count()
        position = ahead + 1
    return {
        "visit_id": visit.visit_id,
        "state": state,
        "queue_position": position,
        "scheduled_time": office_time(visit.scheduled_time) if state in ("Scheduled", "Approved") else None,
    }
