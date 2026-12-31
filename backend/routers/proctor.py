from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import asc, desc, inspect, text
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from typing import Literal, Optional
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from database import get_db
from models.models import User, StudentCore, StudentPersonalInfo, ToDoTask
from routers.academics import academic_history, recorded_number, roster_query
from routers.office import office_time, utc_now
from auth import require_proctor, hash_password

router = APIRouter(prefix="/api/proctor", tags=["Proctor"])

# List and dashboard use the same scoped query and one record per metric.
def _roster(db, proctor_id, *, history=False):
    query = roster_query(db, StudentCore.assigned_proctor_id == proctor_id)
    if history:
        query = query.options(selectinload(StudentCore.academic_scores),
                              selectinload(StudentCore.attendances))
    students = []
    for student, attendance, summary in query.order_by(StudentCore.roll_number):
        row = {
            "student_id": student.student_id,
            "full_name": student.full_name,
            "roll_number": student.roll_number,
            "year_group": student.year_group,
            "department": student.department,
            "assigned_proctor_id": student.assigned_proctor_id,
            "admission_type": student.admission_type,
            "section": student.section,
            "joining_year": student.joining_year,
            "completion_year": student.completion_year,
            "semester": summary.semester if summary else None,
            "sgpa": recorded_number(summary.sgpa, 10) if summary else None,
            "cgpa": recorded_number(summary.cgpa, 10) if summary else None,
            "attendance": recorded_number(attendance.attendance_percentage, 100) if attendance else None,
            "attendance_month": attendance.month if attendance else None,
            "attendance_semester": attendance.semester if attendance else None,
        }
        row["follow_up"] = [key for key, cutoff in FOLLOW_UP.items()
                            if row[key] is not None and row[key] < cutoff]
        if history:
            # Older clients expect these arrays. The directory requests summaries only.
            row["student_academic_scores"] = [
                {"id": sc.id, "semester": sc.semester, "subject_code": sc.subject_code,
                 "subject_name": sc.subject_name, "grade_points": recorded_number(sc.grade_points, 10),
                 "internal_marks": sc.internal_marks} for sc in student.academic_scores
            ]
            row["student_attendances"] = [
                {"id": a.id, "semester": a.semester, "month": a.month,
                 "attendance_percentage": recorded_number(a.attendance_percentage, 100),
                 "createdAt": a.createdAt} for a in student.attendances
            ]
        students.append(row)
    return students


FOLLOW_UP = {"attendance": 75, "sgpa": 6, "cgpa": 6}


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db), current_user: dict = Depends(require_proctor)):
    students = _roster(db, current_user["user_id"])
    result = {
        "totalStudents": len(students),
        "lowPerformance": sum("sgpa" in s["follow_up"] for s in students),
        "followUpCount": sum(bool(s["follow_up"]) for s in students),
        "thresholds": FOLLOW_UP,
        "coverage": {},
        "students": students,
    }
    for key, field, digits in (("attendance", "avgAttendance", 1), ("cgpa", "avgCGPA", 2),
                               ("sgpa", "avgSGPA", 2)):
        values = [s[key] for s in students if s[key] is not None]
        result["coverage"][key] = len(values)
        mean = sum(Decimal(str(v)) for v in values) / len(values) if values else None
        result[field] = str(mean.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)) if values else None
    return result


@router.get("/students")
def get_students(summary_only: bool = False, db: Session = Depends(get_db),
                 current_user: dict = Depends(require_proctor)):
    proctor_id = current_user["user_id"]
    students = _roster(db, proctor_id, history=not summary_only)
    tasks = db.query(ToDoTask).filter(ToDoTask.user_id == proctor_id).order_by(
        asc(ToDoTask.is_completed), desc(ToDoTask.task_id)).all()
    return {"students": students, "tasks": tasks, "thresholds": FOLLOW_UP}


class ProctorTaskCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=255)
    priority: Literal["low", "medium", "high"] = "medium"


class ProctorTaskToggle(BaseModel):
    is_completed: bool

# ── POST /api/proctor/tasks ───────────────────────────────────────────────────
@router.post("/tasks", status_code=201)
def create_proctor_task(payload: ProctorTaskCreate, db: Session = Depends(get_db), current_user: dict = Depends(require_proctor)):
    task = ToDoTask(
        user_id=current_user["user_id"],
        title=payload.title,
        priority=payload.priority or "medium",
        is_completed=False,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task

# ── PATCH /api/proctor/tasks/{task_id} ────────────────────────────────────────
@router.patch("/tasks/{task_id}")
def toggle_proctor_task(task_id: int, payload: ProctorTaskToggle, db: Session = Depends(get_db), current_user: dict = Depends(require_proctor)):
    task = db.query(ToDoTask).filter(ToDoTask.task_id == task_id, ToDoTask.user_id == current_user["user_id"]).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    task.is_completed = payload.is_completed
    db.commit()
    db.refresh(task)
    return task

def _observations_enabled(db):
    return inspect(db.connection()).has_table("student_proctor_observations")


@router.get("/students/{student_id}")
def get_student_details(student_id: int, db: Session = Depends(get_db), current_user: dict = Depends(require_proctor)):
    proctor_id = current_user["user_id"]
    s = _assigned_student(db, student_id, proctor_id)
    if not s:
        raise HTTPException(404, "Student not found")

    contacts = db.query(StudentPersonalInfo).filter_by(student_id=student_id).limit(2).all()
    p = contacts[0] if len(contacts) == 1 else None
    enabled = _observations_enabled(db)
    observations = []
    if enabled:
        notes = db.execute(text("""
            SELECT id, observation, created_at FROM student_proctor_observations
            WHERE student_id = :student AND proctor_id = :author
            ORDER BY created_at DESC, id DESC
        """), {"student": student_id, "author": proctor_id})
        observations = [{"id": n.id, "observation": n.observation,
                         "created_at": office_time(n.created_at)} for n in notes]

    history = academic_history(db, s)
    for activity in history["extracurriculars"]:
        activity.update(activity=activity["activity_name"], level=activity["achievement_level"])
    return {
        "student_id": s.student_id, "roll_number": s.roll_number, "full_name": s.full_name,
        "department": s.department, "year": s.year_group, "year_group": s.year_group,
        "section": s.section, "admission_type": s.admission_type,
        "joining_year": s.joining_year, "completion_year": s.completion_year,
        "proctor": s.proctor.name if s.proctor else None,
        "contact_conflict": len(contacts) > 1,
        "email": p.college_email if p else None,
        "personal_email": p.personal_email if p else None,
        "phone": p.phone_number if p else None,
        "gender": p.gender if p else None,
        "dob": p.date_of_birth if p else None,
        "father_name": p.father_name if p else None,
        "mother_name": p.mother_name if p else None,
        "father_phone": p.father_phone if p else None,
        "mother_phone": p.mother_phone if p else None,
        "address": p.address if p else None,
        "observations_enabled": enabled,
        "observations": observations,
        **history,
    }


# ── GET /api/proctor/profile ──────────────────────────────────────────────────
@router.get("/profile")
def get_profile(db: Session = Depends(get_db), current_user: dict = Depends(require_proctor)):
    proctor = db.query(User).filter(User.user_id == current_user["user_id"]).first()
    if not proctor:
        raise HTTPException(status_code=404, detail="Proctor not found")
    return {"user_id": proctor.user_id, "name": proctor.name, "email": proctor.email, "role": proctor.role}

class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = Field(None, max_length=100)
    password: Optional[str] = None

# ── PUT /api/proctor/profile & /api/proctor/settings/update ───────────────────
@router.put("/profile")
@router.put("/settings/update", include_in_schema=False)
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db), current_user: dict = Depends(require_proctor)):
    proctor = db.query(User).filter(User.user_id == current_user["user_id"]).first()
    if not proctor:
        raise HTTPException(status_code=404, detail="Proctor not found")
    if payload.name:  proctor.name = payload.name
    if payload.email: proctor.email = payload.email
    if payload.password and payload.password.strip():
        proctor.password_hash = hash_password(payload.password)
    db.commit()
    return {"message": "Updated"}

def _assigned_student(db: Session, student_id: int, proctor_id: int, *, lock=False):
    query = db.query(StudentCore).filter(
        StudentCore.student_id == student_id,
        StudentCore.assigned_proctor_id == proctor_id,
    )
    return (query.with_for_update() if lock else query).first()


class PersonalInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    phone_number: str | None = Field(None, max_length=50)
    father_phone: str | None = Field(None, max_length=50)
    mother_phone: str | None = Field(None, max_length=50)
    college_email: EmailStr | None = Field(None, max_length=100)
    personal_email: EmailStr | None = Field(None, max_length=100)
    father_name: str | None = Field(None, max_length=100)
    mother_name: str | None = Field(None, max_length=100)
    gender: str | None = Field(None, max_length=10)
    date_of_birth: date | None = None
    address: str | None = Field(None, max_length=2000)

    @field_validator("phone_number", "father_phone", "mother_phone")
    @classmethod
    def valid_mobile(cls, value):
        if value is None:
            return value
        import re
        if not re.fullmatch(r"(?:\+?91[ -]?)?[0-9]{10}", value):
            raise ValueError("Enter a ten-digit mobile number, optionally prefixed with +91.")
        return value


class StudentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    roll_number: str = Field(min_length=1, max_length=20)
    full_name: str = Field(min_length=1, max_length=150)
    year_group: Optional[str] = Field(None, max_length=10)
    department: Optional[str] = Field(None, max_length=50)
    admission_type: Optional[str] = Field(None, max_length=50)
    personal_info: Optional[PersonalInfo] = None

# ── POST /api/proctor/students ────────────────────────────────────────────────
@router.post("/students", status_code=201)
def add_student(payload: StudentCreate, db: Session = Depends(get_db), current_user: dict = Depends(require_proctor)):
    student = StudentCore(
        roll_number=payload.roll_number, full_name=payload.full_name,
        year_group=payload.year_group, department=payload.department,
        admission_type=payload.admission_type,
        assigned_proctor_id=current_user["user_id"]
    )
    db.add(student)
    db.flush()
    if payload.personal_info:
        db.add(StudentPersonalInfo(student_id=student.student_id, **payload.personal_info.model_dump(exclude_unset=True)))
    db.commit()
    return {"message": "Student added successfully", "student_id": student.student_id}

class StudentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    observation: str | None = Field(None, min_length=1, max_length=2000)
    full_name: Optional[str] = Field(None, min_length=1, max_length=150)
    year_group: Optional[str] = Field(None, max_length=10)
    department: Optional[str] = Field(None, max_length=50)
    admission_type: Optional[str] = Field(None, max_length=50)
    personal_info: Optional[PersonalInfo] = None

# ── PUT /api/proctor/students/{id} ────────────────────────────────────────────
@router.put("/students/{student_id}")
def update_student(student_id: int, payload: StudentUpdate, db: Session = Depends(get_db), current_user=Depends(require_proctor)):
    s = _assigned_student(db, student_id, current_user["user_id"], lock=True)
    if not s:
        raise HTTPException(status_code=404, detail="Student not found")
    if payload.observation:
        if not _observations_enabled(db):
            raise HTTPException(409, "Private observations require the optional Phase 4 migration.")
        db.execute(text("""
            INSERT INTO student_proctor_observations (student_id, proctor_id, observation, created_at)
            VALUES (:student, :author, :observation, :created)
        """), {"student": student_id, "author": current_user["user_id"],
               "observation": payload.observation, "created": utc_now()})
    if payload.full_name:    s.full_name = payload.full_name
    if payload.year_group:   s.year_group = payload.year_group
    if payload.department:   s.department = payload.department
    if payload.admission_type: s.admission_type = payload.admission_type
    if payload.personal_info:
        fields = payload.personal_info.model_dump(exclude_unset=True)
        rows = db.query(StudentPersonalInfo).filter_by(student_id=student_id).limit(2).all()
        if len(rows) > 1:
            raise HTTPException(409, "Contact records need reconciliation before editing.")
        if rows:
            for key, value in fields.items():
                setattr(rows[0], key, value)
        elif fields:
            db.add(StudentPersonalInfo(student_id=student_id, **fields))
    db.commit()
    return {"message": "Student updated successfully"}
