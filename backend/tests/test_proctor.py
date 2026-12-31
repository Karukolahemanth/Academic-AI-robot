"""Phase 4. Apply optional DDL only in the disposable test database."""
from datetime import datetime
import os
from pathlib import Path
import secrets
import unittest
from unittest.mock import patch

if os.getenv("DB_HOST") != "testdb" or os.getenv("DB_NAME") != "academicflow_test":
    raise RuntimeError("Run with compose.test.yaml")

from fastapi.testclient import TestClient
from sqlalchemy import text
from database import SessionLocal, engine
from main import app
from models.models import (StudentAcademicScore, StudentAttendance, StudentCore,
                           StudentExtracurricular, StudentLabExam, StudentMidtermScore,
                           StudentSemesterSummary)
import limits


class ProctorWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        limits._windows.clear()
        code = secrets.token_urlsafe()
        env = patch.dict(os.environ, PROCTOR_ENROLLMENT_CODE=code,
                         HOD_ENROLLMENT_CODE=secrets.token_urlsafe(), HOD_DEPARTMENT="Test group")
        env.start()
        cls.addClassCleanup(env.stop)
        cls.owner_id, cls.owner = cls.enroll("assigned")
        cls.other_id, cls.other = cls.enroll("alternate")
        _, cls.hod = cls.enroll("office", "HOD")
        with SessionLocal() as db:
            def create(roll, owner):
                s = StudentCore(full_name="Test student", roll_number=roll,
                                assigned_proctor_id=owner, department="Test group")
                db.add(s)
                db.flush()
                return s.student_id
            a = cls.sid = create("P4-A", cls.owner_id)
            b = cls.boundary = create("P4-B", cls.owner_id)
            c = cls.missing = create("P4-C", cls.owner_id)
            cls.outside = create("P4-D", cls.other_id)
            create("P4-E", None)
            cls.path = f"/api/proctor/students/{a}"
            db.add_all([
                StudentSemesterSummary(student_id=a, semester=3, sgpa=0, cgpa=5.25),
                StudentSemesterSummary(student_id=a, semester=2, sgpa=9, cgpa=9),
                StudentAttendance(student_id=a, semester=3, month="March", createdAt=datetime(2025,3,1),
                                  attendance_percentage=0),
                StudentAttendance(student_id=a, semester=3, createdAt=datetime(2025,2,1),
                                  attendance_percentage=93),
                StudentAttendance(student_id=a, semester=1, attendance_percentage=99),
                StudentSemesterSummary(student_id=b, semester=2, sgpa=6, cgpa=6),
                StudentAttendance(student_id=b, semester=2, attendance_percentage=75),
                StudentAcademicScore(student_id=c, semester=1, internal_marks=45, grade_points=8),
                StudentAttendance(student_id=c, semester=1, attendance_percentage=107),
                StudentAcademicScore(student_id=a, semester=3, subject_name="Test subject",
                                     internal_marks=0, credits=3),
                StudentMidtermScore(student_id=a, semester=3, midterm_number=1, marks=0),
                StudentLabExam(student_id=a, semester=3, internal_marks=0, external_marks=34),
                StudentExtracurricular(student_id=a, activity_name="Test activity", achievement_level="Test"),
                StudentSemesterSummary(student_id=cls.outside, semester=1, sgpa=1, cgpa=1),
            ])
            db.commit()

    @classmethod
    def enroll(cls, name, role="Proctor"):
        login = {"email": f"phase4-{name}@example.org", "password": secrets.token_urlsafe()}
        res = cls.client.post("/api/auth/signup", json={
            **login, "name": name, "role": role, "enrollment_code": os.environ[role.upper()+"_ENROLLMENT_CODE"]
        })
        assert res.status_code == 201, res.status_code
        token = cls.client.post("/api/auth/login", json=login).json()["accessToken"]
        return res.json()["userId"], {"Authorization": "Bearer " + token}

    def test_assignment_and_metrics(self):
        data = self.client.get("/api/proctor/dashboard", headers=self.owner).json()
        self.assertEqual(data["totalStudents"], 3)
        self.assertEqual(data["coverage"], {"sgpa": 2, "cgpa": 2, "attendance": 2})
        self.assertEqual((data["avgSGPA"], data["avgCGPA"], data["avgAttendance"]), ("3.00", "5.63", "37.5"))
        self.assertEqual(data["followUpCount"], 1)
        self.assertEqual([s["follow_up"] for s in data["students"]], [["attendance", "sgpa", "cgpa"], [], []])
        self.assertIsNone(data["students"][2]["cgpa"])
        rows = self.client.get("/api/proctor/students?summary_only=true", headers=self.owner).json()["students"]
        self.assertEqual(rows, data["students"])
        self.assertEqual([r["student_id"] for r in rows], [self.sid, self.boundary, self.missing])
        self.assertTrue(all("phone" not in r and "observations" not in r for r in rows))
        full = self.client.get("/api/proctor/students", headers=self.owner).json()["students"]
        self.assertEqual(len(full[0]["student_attendances"]), 3)
        self.assertEqual(self.client.get(self.path, headers=self.other).status_code, 404)
        self.assertEqual(self.client.get(self.path, headers=self.hod).status_code, 403)

    def test_independent_follow_up_reasons(self):
        with SessionLocal() as db:
            for field in ("attendance", "sgpa", "cgpa"):
                student = StudentCore(full_name="Test threshold", roll_number="FLAG-" + field,
                                      assigned_proctor_id=self.other_id)
                db.add(student)
                db.flush()
                db.add(StudentSemesterSummary(student_id=student.student_id, semester=1,
                                              cgpa=5.99 if field == "cgpa" else 6,
                                              sgpa=5.99 if field == "sgpa" else 6))
                db.add(StudentAttendance(student_id=student.student_id, semester=1,
                                         attendance_percentage=74.9 if field == "attendance" else 75))
            db.commit()
        data = self.client.get("/api/proctor/dashboard", headers=self.other).json()
        rows = {s["roll_number"]: s["follow_up"] for s in data["students"]}
        for field in ("attendance", "sgpa", "cgpa"):
            self.assertEqual(rows["FLAG-" + field], [field])

    def test_academic_details(self):
        d = self.client.get(self.path, headers=self.owner).json()
        self.assertEqual([r["semester"] for r in d["student_semester_summaries"]], [2, 3])
        self.assertEqual(d["gpa"], 5.25)
        self.assertEqual(d["attendance_records"][0]["month"], "March")
        self.assertEqual(d["attendance_percentage"], 0)
        self.assertEqual(d["academic_scores"][0]["internal_marks"], 0)
        self.assertIsNone(d["academic_scores"][0]["grade_points"])
        self.assertEqual(d["midterms"][0]["marks"], 0)
        self.assertEqual(d["labs"][0]["external"], 34)
        self.assertEqual(d["extracurriculars"][0]["activity_name"], "Test activity")
        for field in ("assigned_proctor_id", "external_marks", "proctor_id"):
            self.assertEqual(self.client.put(self.path, headers=self.owner, json={field: 7}).status_code, 422)

    def test_task_scope(self):
        url = "/api/proctor/tasks"
        self.assertEqual(self.client.post(url, headers=self.owner, json={"title": "  "}).status_code, 422)
        task = self.client.post(url, headers=self.owner, json={"title": "Test reminder"}).json()
        path = f"{url}/{task['task_id']}"
        self.assertEqual(self.client.patch(path, headers=self.other, json={"is_completed": True}).status_code, 404)
        self.assertTrue(self.client.patch(path, headers=self.owner, json={"is_completed": True}).json()["is_completed"])
        self.assertEqual(self.client.get("/api/proctor/students", headers=self.other).json()["tasks"], [])

    def test_optional_migration_and_private_notes(self):
        observation = {"observation": "Private test entry"}
        original = self.client.get(self.path, headers=self.owner).json()
        self.assertFalse(original["observations_enabled"])
        self.assertIsNone(original["academic_scores"][0]["external_marks"])
        self.assertEqual(self.client.put(self.path, headers=self.owner, json=observation).status_code, 409)
        script = Path("migrations/004_proctor.sql").read_text(encoding="utf-8")
        with engine.begin() as connection:
            for _ in range(2):
                for statement in script.split(";"):
                    if statement.strip():
                        connection.exec_driver_sql(statement).close()
            connection.execute(text("UPDATE students_academic_scores SET external_marks=0 WHERE student_id=:sid"),
                               {"sid": self.sid})
        self.assertEqual(self.client.put(self.path, headers=self.other, json=observation).status_code, 404)
        self.assertEqual(self.client.put(self.path, headers=self.owner, json={"observation": " "}).status_code, 422)
        self.assertEqual(self.client.put(self.path, headers=self.owner, json=observation).status_code, 200)
        d = self.client.get(self.path, headers=self.owner).json()
        self.assertTrue(d["observations_enabled"])
        self.assertEqual(d["observations"][0]["observation"], observation["observation"])
        self.assertEqual(d["academic_scores"][0]["external_marks"], 0)
        hod = self.client.get(f"/api/hod/students/{self.sid}", headers=self.hod).json()
        self.assertNotIn("observations", hod)
        self.assertEqual(hod["academic_scores"][0]["external_marks"], 0)
        def assign(proctor):
            with SessionLocal() as db:
                db.get(StudentCore, self.sid).assigned_proctor_id = proctor
                db.commit()
        self.addCleanup(assign, self.owner_id)
        assign(self.other_id)
        self.assertEqual(self.client.get(self.path, headers=self.owner).status_code, 404)
        self.assertEqual(self.client.put(self.path, headers=self.owner, json=observation).status_code, 404)
        self.assertEqual(self.client.get(self.path, headers=self.other).json()["observations"], [])
        roster = self.client.get("/api/proctor/dashboard", headers=self.owner).json()
        self.assertEqual(roster["totalStudents"], 2)
