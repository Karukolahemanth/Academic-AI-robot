"""Academic views shared by staff routes. Callers supply the authorized scope or student."""
from datetime import datetime

from sqlalchemy import and_, column, inspect, select

from models.models import StudentCore, StudentAcademicScore, StudentAttendance, StudentSemesterSummary


def recorded_number(value, maximum):
    return float(value) if value is not None and 0 <= value <= maximum else None


def _latest(model, *order):
    return (select(model.id).where(model.student_id == StudentCore.student_id)
            .order_by(*order, model.id.desc()).limit(1).correlate(StudentCore).scalar_subquery())


def roster_query(db, scope):
    attendance = _latest(StudentAttendance, StudentAttendance.semester.desc(),
                         StudentAttendance.createdAt.desc())
    summary = _latest(StudentSemesterSummary, StudentSemesterSummary.semester.desc())
    return (db.query(StudentCore, StudentAttendance, StudentSemesterSummary)
             .outerjoin(StudentAttendance, and_(StudentAttendance.student_id == StudentCore.student_id,
                                                StudentAttendance.id == attendance))
             .outerjoin(StudentSemesterSummary, and_(StudentSemesterSummary.student_id == StudentCore.student_id,
                                                     StudentSemesterSummary.id == summary))
             .filter(scope))


def academic_history(db, s):
    scores = sorted(s.academic_scores, key=lambda row: (row.semester or 0, row.id))
    summaries = sorted(s.semester_summaries, key=lambda row: (row.semester, row.id))
    attendances = (db.query(StudentAttendance).filter_by(student_id=s.student_id)
                   .order_by(StudentAttendance.semester.desc(), StudentAttendance.createdAt.desc(),
                             StudentAttendance.id.desc()).all())
    # The external mark is optional on installations predating Phase 4.
    external = {}
    if any(col["name"] == "external_marks" for col in
           inspect(db.connection()).get_columns(StudentAcademicScore.__tablename__)):
        external = dict(db.query(StudentAcademicScore.id, column("external_marks"))
                        .filter(StudentAcademicScore.student_id == s.student_id).all())

    return {
        "gpa": recorded_number(summaries[-1].cgpa, 10) if summaries else None,
        "attendance_percentage": recorded_number(attendances[0].attendance_percentage, 100) if attendances else None,
        "attendance_records": [
            {"semester": a.semester, "month": a.month, "percentage": recorded_number(a.attendance_percentage, 100)}
            for a in attendances
        ],
        "midterms": [
            {"semester": m.semester, "subject": m.subject_name, "test": m.midterm_number, "marks": m.marks}
            for m in sorted(s.midterm_scores, key=lambda row: (row.semester or 0, row.id))
        ],
        "labs": [
            {"semester": lab.semester, "lab": lab.lab_name, "internal": lab.internal_marks,
             "external": lab.external_marks}
            for lab in sorted(s.lab_exams, key=lambda row: (row.semester or 0, row.id))
        ],
        "student_semester_summaries": [
            {"semester": sm.semester, "sgpa": recorded_number(sm.sgpa, 10), "cgpa": recorded_number(sm.cgpa, 10),
             "credits": sm.total_credits_earned}
            for sm in summaries
        ],
        "academic_scores": [
            {"id": sc.id, "semester": sc.semester, "subject_name": sc.subject_name,
             "external_marks": external.get(sc.id),
             "grade_points": recorded_number(sc.grade_points, 10), "subject_code": sc.subject_code,
             "credits": sc.credits, "internal_marks": sc.internal_marks, "academic_year": sc.academic_year}
            for sc in scores
        ],
        "extracurriculars": [
            {"id": e.id, "activity_name": e.activity_name, "description": e.description,
             "achievement_level": e.achievement_level, "date": e.date}
            for e in sorted(s.extracurriculars, key=lambda row: (row.date or datetime.min, row.id), reverse=True)
        ],
    }
