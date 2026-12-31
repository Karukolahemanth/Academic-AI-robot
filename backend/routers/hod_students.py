from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from typing import Optional
from database import get_db
from models.models import HODInfo, StudentCore
from routers.academics import academic_history, recorded_number, roster_query
from auth import require_hod

router = APIRouter(prefix="/api/hod/students", tags=["HOD Students"])


# ── GET /api/hod/students ─────────────────────────────────────────────────────
@router.get("/")
@router.get("", include_in_schema=False)
def get_hod_students(
    year: Optional[str] = Query(None),
    section: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_hod)
):
    hod_id = current_user["user_id"]
    hod_info = db.query(HODInfo).filter(HODInfo.hod_id == hod_id).first()
    if not hod_info or not hod_info.department.strip():
        raise HTTPException(status_code=404, detail="No HODInfo found for given ID")

    query = roster_query(db, StudentCore.department == hod_info.department).options(joinedload(StudentCore.proctor))
    if year:
        query = query.filter(StudentCore.year_group == year)
    if section:
        query = query.filter(StudentCore.section == section)
    return [
        {
            "id": student.student_id,
            "rollNumber": student.roll_number,
            "name": student.full_name,
            "year": student.year_group,
            "section": student.section or "N/A",
            "attendance": recorded_number(att.attendance_percentage, 100) if att else None,
            "gpa": recorded_number(latest.cgpa, 10) if latest else None,
            "proctor": student.proctor.name if student.proctor else None,
        }
        for student, att, latest in query.order_by(StudentCore.roll_number).all()
    ]

# ── GET /api/hod/students/names ───────────────────────────────────────────────
@router.get("/names")
def get_student_names(db: Session = Depends(get_db), current_user: dict = Depends(require_hod)):
    hod_info = db.query(HODInfo).filter(HODInfo.hod_id == current_user["user_id"]).first()
    if not hod_info or not hod_info.department.strip():
        raise HTTPException(404, "No department assigned")
    query = db.query(StudentCore.full_name).filter(StudentCore.department == hod_info.department)
    return [row.full_name for row in query.all()]

# ── GET /api/hod/students/{id} ────────────────────────────────────────────────
@router.get("/{student_id}")
def get_hod_student_details(student_id: int, db: Session = Depends(get_db), current_user: dict = Depends(require_hod)):
    info = db.get(HODInfo, current_user["user_id"])
    if not info or not info.department.strip():
        raise HTTPException(404, "No department assigned")
    s = db.query(StudentCore).filter(
        StudentCore.student_id == student_id, StudentCore.department == info.department
    ).first()
    if not s:
        raise HTTPException(status_code=404, detail="Student not found")

    p = s.personal_info

    return {
        "roll_number": s.roll_number,
        "full_name": s.full_name,
        "department": s.department,
        "year_group": s.year_group,
        "section": s.section or "N/A",
        "dob": str(p.date_of_birth) if p and p.date_of_birth else "N/A",
        "gender": p.gender if p else "N/A",
        "phone": p.phone_number if p else "N/A",
        "email": p.college_email if p else "N/A",
        "personal_email": p.personal_email if p else "N/A",
        "father_name": p.father_name if p else "N/A",
        "mother_name": p.mother_name if p else "N/A",
        "father_phone": p.father_phone if p else "N/A",
        "mother_phone": p.mother_phone if p else "N/A",
        "proctor": s.proctor.name if s.proctor else "N/A",
        **academic_history(db, s),
    }
