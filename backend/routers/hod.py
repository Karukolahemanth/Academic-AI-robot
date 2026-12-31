from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from database import get_db
from models.models import HODAvailability, User, HODInfo
from auth import require_hod, hash_password
from routers.office import as_utc, availability_data, office_time, utc_now

router = APIRouter(prefix="/api/hod", tags=["HOD"])

# ── GET /api/hod/availability ─────────────────────────────────────────────────
@router.get("/availability")
def get_availability(db: Session = Depends(get_db), current_user: dict = Depends(require_hod)):
    record = db.query(HODAvailability).filter(HODAvailability.hod_id == current_user["user_id"]).first()
    if not record:
        raise HTTPException(status_code=404, detail="HOD not found")
    return {
        "hod_id": record.hod_id,
        **availability_data(record),
        "last_updated": office_time(record.last_updated),
    }

class AvailabilityUpdate(BaseModel):
    is_available: bool
    status_message: Optional[str] = Field(None, max_length=255)
    estimated_return_time: Optional[datetime] = None

# ── PUT /api/hod/availability ─────────────────────────────────────────────────
@router.put("/availability")
def update_availability(payload: AvailabilityUpdate, db: Session = Depends(get_db), current_user: dict = Depends(require_hod)):
    record = db.query(HODAvailability).filter(HODAvailability.hod_id == current_user["user_id"]).first()
    if not record:
        raise HTTPException(status_code=404, detail="HOD not found")
    record.is_available = payload.is_available
    if "status_message" in payload.model_fields_set:
        record.status_message = (payload.status_message or "").strip() or None
    if payload.is_available or "estimated_return_time" in payload.model_fields_set:
        estimate = None
        if not payload.is_available and payload.estimated_return_time:
            estimate = as_utc(payload.estimated_return_time)
            if estimate <= utc_now():
                raise HTTPException(422, "Choose a future return time or clear the field.")
        record.estimated_return_time = estimate
    record.last_updated = utc_now()
    db.commit()
    return {"message": "Availability updated successfully", **availability_data(record),
            "last_updated": office_time(record.last_updated)}

# ── GET /api/hod/profile ──────────────────────────────────────────────────────
@router.get("/profile")
def get_hod_profile(db: Session = Depends(get_db), current_user: dict = Depends(require_hod)):
    hod = db.query(User).filter(User.user_id == current_user["user_id"]).first()
    if not hod:
        raise HTTPException(status_code=404, detail="HOD not found")
    info = db.query(HODInfo).filter(HODInfo.hod_id == hod.user_id).first()
    return {
        "user_id": hod.user_id, "name": hod.name, "email": hod.email, "role": hod.role,
        "hod_info": {"department": info.department if info else None,
                     "office_room": info.office_room if info else None,
                     "contact_number": info.contact_number if info else None}
    }

class HODProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = Field(None, max_length=100)
    password: Optional[str] = None
    contact_number: Optional[str] = None
    office_room: Optional[str] = None

# ── PUT /api/hod/profile ──────────────────────────────────────────────────────
@router.put("/profile")
def update_hod_profile(payload: HODProfileUpdate, db: Session = Depends(get_db), current_user: dict = Depends(require_hod)):
    hod = db.query(User).filter(User.user_id == current_user["user_id"]).first()
    if not hod:
        raise HTTPException(status_code=404, detail="HOD not found")
    if payload.name:  hod.name = payload.name
    if payload.email: hod.email = payload.email
    if payload.password: hod.password_hash = hash_password(payload.password)
    info = db.query(HODInfo).filter(HODInfo.hod_id == hod.user_id).first()
    if info:
        if payload.contact_number: info.contact_number = payload.contact_number
        if payload.office_room:    info.office_room = payload.office_room
    db.commit()
    return {"message": "Profile updated successfully"}
