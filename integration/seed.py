"""Run inside the newly built test backend through docker compose exec."""
from datetime import datetime
from pathlib import Path

from database import engine, SessionLocal
from models.models import StudentCore, StudentAttendance, StudentAcademicScore, StudentSemesterSummary


if engine.url.host != "mysqldb" or engine.url.database != "academicflow_test" or engine.url.username != "it_staff":
    raise RuntimeError("Refusing to seed an application database")

with SessionLocal() as db:
    student = db.query(StudentCore).one()
    if student.roll_number != "IT-TEST-01":
        raise RuntimeError("Expected only the integration student")
    sid = student.student_id
    db.add_all([
        StudentAttendance(student_id=sid, semester=2, month="March", createdAt=datetime(2026, 3, 1),
                          attendance_percentage=73),
        StudentSemesterSummary(student_id=sid, semester=2, sgpa=7.5, cgpa=7),
        StudentAcademicScore(student_id=sid, semester=2, subject_name="Integration Lab", internal_marks=0),
    ])
    db.commit()

with engine.begin() as connection:
    for statement in Path("migrations/004_proctor.sql").read_text(encoding="utf-8").split(";"):
        if statement.strip():
            connection.exec_driver_sql(statement).close()
