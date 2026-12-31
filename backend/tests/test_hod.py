"""Phase 3 contracts. Run only in the isolated MySQL Compose test project."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import secrets
import unittest
from unittest.mock import patch

if os.getenv("DB_HOST") != "testdb" or os.getenv("DB_NAME") != "academicflow_test":
    raise RuntimeError("Run with compose.test.yaml")

from fastapi.testclient import TestClient
from database import SessionLocal
from main import app
from models.models import (
    StudentAttendance, StudentCore, StudentSemesterSummary, StudentAcademicScore,
    StudentMidtermScore, StudentLabExam, VisitLog,
)
from routers import bot
from routers.office import IST
import limits


class HODWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = TestClient(app)
        code = secrets.token_urlsafe()
        env = patch.dict(os.environ, HOD_ENROLLMENT_CODE=code, HOD_DEPARTMENT="Reporting")
        env.start()
        cls.addClassCleanup(env.stop)
        limits._windows.clear()
        login = {"email": "hod-workflow@example.org", "password": secrets.token_urlsafe()}
        result = cls.api.post("/api/auth/signup", json={
            **login, "name": "Test office", "role": "HOD", "enrollment_code": code
        })
        os.environ["KIOSK_HOD_ID"] = str(result.json()["userId"])
        token = cls.api.post("/api/auth/login", json=login).json()["accessToken"]
        cls.headers = {"Authorization": "Bearer " + token}

    def setUp(self):
        limits._windows.clear()
        with SessionLocal() as db:
            db.query(VisitLog).delete()
            db.commit()
        self.slot = (datetime.now(IST) + timedelta(days=2)).replace(hour=11, minute=0, second=0, microsecond=0)

    def checkin(self):
        result = self.api.post("/api/bot/log-visit", json={
            "name": "Test guest", "role": "Guest", "contact": "0" * 10, "purpose": "Test request"
        })
        self.assertEqual(result.status_code, 201)
        return result.json()

    def decide(self, ticket, action, **fields):
        return self.api.put(f"/api/visit_logs/{ticket['visit_id']}/update-status",
                            headers=self.headers, json={"action_taken": action, **fields})

    def lookup(self, ticket):
        return self.api.post("/api/bot/visit-status", json={"receipt": ticket["receipt"]})

    def test_acknowledge_only_seen_and_live_decision(self):
        first, second = self.checkin(), self.checkin()
        self.assertEqual(self.lookup(second).json()["queue_position"], 2)
        ack = self.api.put("/api/visit_logs/acknowledge-new", headers=self.headers,
                           json={"visit_ids": [first["visit_id"]]})
        self.assertEqual(ack.json()["count"], 1)
        queued = self.api.get("/api/visit_logs/queued", headers=self.headers).json()
        self.assertEqual([row["visit_id"] for row in queued], [second["visit_id"]])
        self.assertEqual(self.decide(first, "Approved").status_code, 200)
        self.assertEqual(self.decide(second, "Approved").status_code, 409)
        self.assertEqual(self.lookup(second).json()["queue_position"], 1)
        self.assertEqual(self.lookup(first).json()["state"], "Approved")
        self.assertEqual(self.decide(first, "Completed", hod_notes="Internal only").status_code, 200)
        self.assertEqual(self.decide(second, "Rejected").status_code, 200)
        self.assertEqual(self.decide(second, "Approved").status_code, 409)
        receipt = self.lookup(first).json()
        self.assertEqual(set(receipt), {"visit_id", "queue_position", "state", "scheduled_time"})
        self.assertEqual(receipt["state"], "Completed")
        self.assertEqual(self.lookup(second).json()["state"], "Rejected")
        history = self.api.get("/api/visit_logs/history", headers=self.headers).json()
        self.assertEqual({row["state"] for row in history}, {"Rejected", "Completed"})
        self.assertEqual(self.api.get("/api/visit_logs/?scope=active", headers=self.headers).json(), [])
        with patch.object(bot, "time") as timer:
            timer.monotonic.return_value = 10**15
            self.assertEqual(self.lookup(first).status_code, 404)

    def test_schedule_validation_and_cancel(self):
        a, b = self.checkin(), self.checkin()
        self.assertEqual(self.decide(a, "Scheduled").status_code, 422)
        for bad in (datetime.now(timezone.utc) - timedelta(hours=1), self.slot.replace(tzinfo=None)):
            self.assertEqual(self.decide(a, "Scheduled", scheduled_time=bad.isoformat()).status_code, 422)
        self.assertEqual(self.decide(a, "Scheduled", scheduled_time=self.slot.isoformat()).status_code, 200)
        self.assertEqual(self.lookup(a).json()["scheduled_time"], self.slot.isoformat())
        for minutes in (-29, 0, 29, 30):
            when = (self.slot + timedelta(minutes=minutes)).isoformat()
            status = self.decide(b, "Scheduled", scheduled_time=when).status_code
            self.assertEqual(status, 200 if minutes == 30 else 409)
        self.assertEqual(self.decide(b, "Cancelled", expected_state="Pending").status_code, 409)
        self.assertEqual(self.decide(b, "Cancelled").status_code, 200)
        self.assertEqual(self.lookup(b).json()["state"], "Cancelled")
        self.assertEqual(self.decide(a, "Scheduled", scheduled_time=when).status_code, 200)
        self.assertEqual(self.decide(a, "Completed",
                         expected_scheduled_time=self.slot.isoformat()).status_code, 409)
        self.assertEqual(self.api.get("/api/visit_logs/queued", headers=self.headers).json(), [])

    def test_office_only_links_students_in_its_department(self):
        tickets = [self.checkin(), self.checkin()]
        def clear_students():
            with SessionLocal() as db:
                db.query(VisitLog).filter(VisitLog.visit_id.in_([t["visit_id"] for t in tickets])).delete()
                db.query(StudentCore).filter(StudentCore.roll_number.in_(["VISIT-Reporting", "VISIT-Other"])).delete()
                db.commit()
        self.addCleanup(clear_students)
        with SessionLocal() as db:
            for ticket, department in zip(tickets, ("Reporting", "Other")):
                student = StudentCore(full_name="Test record", roll_number=f"VISIT-{department}",
                                      department=department)
                db.get(VisitLog, ticket["visit_id"]).student = student
            db.commit()
        rows = self.api.get("/api/visit_logs/queued", headers=self.headers).json()
        self.assertEqual(rows[0]["related_student_roll"], "VISIT-Reporting")
        decision = self.decide(tickets[1], "Approved", hod_notes="Test note").json()["visit"]
        for response in (rows[1], decision):
            for field in ("student_name", "related_student_roll", "related_student_id"):
                self.assertIsNone(response[field])
        finish = self.decide(tickets[1], "Completed", hod_notes=None)
        self.assertIsNone(finish.json()["visit"]["hod_notes"])

    def test_concurrent_booking(self):
        tickets = [self.checkin(), self.checkin()]
        def schedule(ticket):
            return self.decide(ticket, "Scheduled", scheduled_time=self.slot.isoformat()).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(schedule, tickets)), [200, 409])

    def test_public_availability_clearing(self):
        url = "/api/hod/availability"
        for available, estimate in ((False, self.slot.isoformat()), (False, None),
                                    (False, self.slot.isoformat()), (True, self.slot.isoformat())):
            response = self.api.put(url, headers=self.headers, json={
                "is_available": available, "status_message": "Office", "estimated_return_time": estimate
            })
            self.assertEqual(response.status_code, 200)
            status = self.api.get("/api/bot/status").json()
            self.assertEqual(status["estimated_return_time"], None if available else estimate)
            self.assertEqual(status["is_available"], available)
        invalid = self.api.put(url, headers=self.headers, json={"is_available": False,
                               "estimated_return_time": "2001-01-01T00:00:00Z"})
        self.assertEqual(invalid.status_code, 422)
        self.assertTrue(self.api.get(url, headers=self.headers).json()["is_available"])

    def test_roster_and_report(self):
        with SessionLocal() as db:
            s = StudentCore(roll_number="REPORT-A", full_name="Test A", department="Reporting")
            other = StudentCore(roll_number="REPORT-B", full_name="Test B", department="Reporting")
            db.add_all([s, other])
            db.flush()
            sid = s.student_id
            db.add_all([
                StudentAttendance(student_id=sid, semester=3, attendance_percentage=0),
                StudentAttendance(student_id=sid, semester=1, attendance_percentage=88),
                StudentSemesterSummary(student_id=sid, semester=3, cgpa=0, sgpa=0),
                StudentSemesterSummary(student_id=sid, semester=1, cgpa=8),
                StudentAcademicScore(student_id=other.student_id, grade_points=7),
                StudentAcademicScore(student_id=sid, internal_marks=0, grade_points=None),
                StudentMidtermScore(student_id=sid, marks=0),
                StudentLabExam(student_id=sid, external_marks=25),
            ])
            db.commit()
        url = "/api/hod/students"
        rows = self.api.get(url, headers=self.headers).json()
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]["attendance"], rows[0]["gpa"]), (0, 0))
        self.assertEqual((rows[1]["attendance"], rows[1]["gpa"]), (None, None))
        row = self.api.get(f"{url}/{sid}", headers=self.headers).json()
        self.assertEqual((row["attendance_percentage"], row["gpa"]), (0, 0))
        self.assertEqual(row["academic_scores"][0]["internal_marks"], 0)
        self.assertIsNone(row["academic_scores"][0]["grade_points"])
        self.assertEqual(row["midterms"][0]["marks"], 0)
        self.assertEqual(row["labs"][0]["external"], 25)

    def test_task_completion(self):
        result = self.api.post("/api/todo", headers=self.headers,
                               json={"title": "Review", "due_date": "2030-01-10"})
        task = result.json()
        url = f"/api/todo/{task['task_id']}"
        changed = self.api.put(url, headers=self.headers, json={"is_completed": True})
        self.assertTrue(changed.json()["is_completed"])
        self.assertEqual(changed.json()["due_date"], "2030-01-10")
        self.assertEqual(self.api.put(url, headers=self.headers, json={"title": "  "}).status_code, 422)
