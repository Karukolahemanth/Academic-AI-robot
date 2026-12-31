"""Functional checks using only the isolated database in compose.test.yaml."""
import os
import secrets
import unittest
from unittest.mock import patch

if os.getenv("DB_HOST") != "testdb" or os.getenv("DB_NAME") != "academicflow_test":
    raise RuntimeError("Run with compose.test.yaml, never against an application database.")

from fastapi.testclient import TestClient

import auth
import limits
from database import SessionLocal
from main import app
from models.models import StudentAttendance, StudentCore, User
from routers import bot


class StaffAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.password = secrets.token_urlsafe(16)
        cls.codes = {role: secrets.token_urlsafe() for role in ("HOD", "Proctor")}
        os.environ.update(HOD_ENROLLMENT_CODE=cls.codes["HOD"],
                          PROCTOR_ENROLLMENT_CODE=cls.codes["Proctor"],
                          HOD_DEPARTMENT="Engineering", KIOSK_HOD_ID="")
        cls.hod = cls.register("office", "HOD")
        with SessionLocal() as db:
            os.environ["KIOSK_HOD_ID"] = str(db.query(User).filter_by(name="office").one().user_id)
        cls.owner = cls.register("mentor", "Proctor")
        cls.other = cls.register("other", "Proctor")
        cls.roll = "TEST-ASSIGNMENT"
        cls.phone = "0" * 10
        cls.family = "1" * 10
        result = cls.client.post("/api/proctor/students", headers=cls.owner, json={
            "roll_number": cls.roll, "full_name": "Test record", "department": "Engineering",
            "admission_type": "Original", "personal_info": {
                "phone_number": cls.phone, "father_phone": cls.family,
            }
        })
        assert result.status_code == 201, result.status_code
        cls.sid = result.json()["student_id"]
        with SessionLocal() as db:
            other = StudentCore(full_name="Other department", roll_number="TEST-OTHER", department="Arts")
            db.add(other)
            db.commit()
            cls.outside = other.student_id

    @classmethod
    def register(cls, label, role):
        login = {"email": f"{label}@example.org", "password": cls.password}
        registration = cls.client.post("/api/auth/signup", json={
            **login, "name": label, "role": role, "enrollment_code": cls.codes[role],
        })
        assert registration.status_code == 201, registration.status_code
        response = cls.client.post("/api/auth/login", json=login)
        assert response.status_code == 200, response.status_code
        assert response.json()["user"]["role"] == role
        return {"Authorization": "Bearer " + response.json()["accessToken"]}

    def setUp(self):
        limits._windows.clear()
        bot._otp_store.clear()
        bot._visit_grants.clear()

    def test_staff_enrollment(self):
        data = dict(email="unused@example.org", password=self.password, role="HOD",
                    name="Test", enrollment_code=self.codes["Proctor"])
        self.assertEqual(self.client.post("/api/auth/signup", json=data).status_code, 403)
        with patch.dict(os.environ, HOD_ENROLLMENT_CODE=""):
            self.assertEqual(self.client.post("/api/auth/signup", json=data).status_code, 403)
        invalid = self.client.post("/api/auth/signup", json={**data, "role": "Student"})
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn(self.password, invalid.text)
        self.assertNotIn(self.codes["Proctor"], invalid.text)
        self.assertEqual(self.client.get("/api/hod/profile", headers=self.hod).json()
                         ["hod_info"]["department"], "Engineering")
        self.assertEqual(self.client.get("/api/hod/availability", headers=self.hod).status_code, 200)

    def test_all_staff_routes_require_their_role(self):
        count = 0
        for route in app.routes:
            if not route.path.startswith(("/api/hod/", "/api/proctor/", "/api/visit_logs", "/api/todo")):
                continue
            path = route.path.format(student_id=self.sid, task_id=1, visit_id=1)
            wrong_role = self.hod if path.startswith("/api/proctor/") else self.owner
            for method in route.methods:
                with self.subTest(path=path, method=method):
                    self.assertEqual(self.client.request(method, path).status_code, 401)
                    self.assertEqual(self.client.request(method, path, headers=wrong_role).status_code, 403)
                    count += 1
        self.assertEqual(count, 32)

    def test_student_scope_and_contact_roundtrip(self):
        path = f"/api/proctor/students/{self.sid}"
        self.assertEqual(self.client.get(path, headers=self.other).status_code, 404)
        update = {"personal_info": {"address": "Test address"}}
        self.assertEqual(self.client.put(path, json=update, headers=self.other).status_code, 404)
        for url in ("/api/proctor/students", "/api/proctor/dashboard"):
            self.assertEqual(self.client.get(url, headers=self.other).json()["students"], [])
        self.assertEqual(self.client.put(path, json=update, headers=self.owner).status_code, 200)
        details = self.client.get(path, headers=self.owner).json()
        self.assertEqual(details["father_phone"], self.family)
        self.assertEqual(details["phone"], self.phone)
        with SessionLocal() as db:
            self.assertEqual(db.get(StudentCore, self.sid).admission_type, "Original")
        body = {"personal_info": {"mother_phone": "2" * 10}}
        self.assertEqual(self.client.put(path, json=body, headers=self.owner).status_code, 200)
        self.assertEqual(self.client.get(path, headers=self.owner).json()["mother_phone"], "2" * 10)
        self.assertEqual(self.client.put(path, headers=self.owner,
                         json={"personal_info": {"student_id": self.outside}}).status_code, 422)

    def test_department_and_visitor_scope(self):
        path = "/api/hod/students"
        self.assertEqual(len(self.client.get(path, headers=self.hod).json()), 1)
        self.assertEqual(self.client.get(path + "/names", headers=self.hod).json(), ["Test record"])
        self.assertEqual(self.client.get(f"{path}/{self.sid}", headers=self.hod).status_code, 200)
        self.assertEqual(self.client.get(f"{path}/{self.outside}", headers=self.hod).status_code, 404)
        self.assertEqual(self.client.get("/api/visit_logs/history", headers=self.hod).status_code, 200)
        with patch.dict(os.environ, KIOSK_HOD_ID=""):
            self.assertEqual(self.client.get("/api/visit_logs/history", headers=self.hod).status_code, 503)
            self.assertEqual(self.client.get("/api/bot/status").status_code, 503)
        with patch.dict(os.environ, HOD_DEPARTMENT="Arts"):
            other_hod = self.register("alternate", "HOD")
        self.assertEqual(self.client.get("/api/visit_logs/history", headers=other_hod).status_code, 403)
        self.assertEqual(self.client.put("/api/hod/availability", json={"is_available": True},
                         headers=self.hod).status_code, 200)
        self.assertTrue(self.client.get("/api/bot/status").json()["is_available"])
        self.assertEqual(self.client.get("/api/visit_logs/history", headers=self.hod).status_code, 200)

    def test_account_lifecycle(self):
        login = {"email": "mentor@example.org", "password": self.password}
        with patch.object(auth, "ACCESS_TOKEN_EXPIRE_HOURS", -1):
            expired = self.client.post("/api/auth/login", json=login).json()["accessToken"]
        path = "/api/proctor/profile"
        self.assertEqual(self.client.get(path, headers={"Authorization": "Bearer " + expired}).status_code, 401)
        old = self.register("temporary", "Proctor")
        self.assertEqual(self.client.put(path, headers=old,
                         json={"password": secrets.token_urlsafe(20)}).status_code, 200)
        self.assertEqual(self.client.get(path, headers=old).status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json={
            "email": "temporary@example.org", "password": self.password}).status_code, 401)

    def request_code(self, purpose):
        data = {"roll_number": self.roll, "parent_phone": self.family,
                "visitor_role": "Parent", "purpose": purpose}
        with patch.object(bot, "_send_sms", return_value=True) as provider:
            response = self.client.post("/api/bot/request-otp", json=data)
        self.assertEqual(response.status_code, 200)
        code = provider.call_args.args[1]
        self.assertNotIn(code, response.text)
        return {**data, "otp": code}

    def test_kiosk_client_and_office(self):
        # Use the kiosk's actual request/response mapping against the in-process ASGI app.
        with patch.dict("sys.modules", requests=self.client):
            from api_client import KioskAPIClient
        kiosk = KioskAPIClient("http://testserver")
        self.assertTrue(kiosk.get_hod_status()["ok"])
        with SessionLocal() as db:
            db.add_all([StudentAttendance(student_id=self.sid, semester=3, attendance_percentage=0),
                        StudentAttendance(student_id=self.sid, semester=1, attendance_percentage=90)])
            db.commit()
        with patch.object(bot, "_send_sms", return_value=True) as provider:
            self.assertTrue(kiosk.request_parent_otp(self.roll, self.phone, "auto")["ok"])
            otp = provider.call_args.args[1]
            results = kiosk.verify_parent_otp(self.roll, self.phone, otp, "auto")["data"]
            self.assertEqual(results["attendance"]["latest_percentage"], 0)
            self.assertNotIn("observations", results)
            self.assertNotIn("verification_token", results)
            self.assertTrue(kiosk.request_parent_otp(self.roll, self.phone, "Student", "checkin")["ok"])
            grant = kiosk.verify_parent_otp(self.roll, self.phone, provider.call_args.args[1], "Student", "checkin")
        self.assertNotIn("student", grant["data"])
        ticket = kiosk.log_visit("Student", "Test", self.phone, "Meeting", self.roll,
                                  grant["data"]["verification_token"])["data"]
        self.assertEqual(kiosk.visit_status(ticket["receipt"])["data"]["state"], "Pending")
        response = self.client.put(f"/api/visit_logs/{ticket['visit_id']}/update-status", headers=self.hod,
                                   json={"action_taken": "Rejected", "hod_notes": "Private"})
        self.assertEqual(response.status_code, 200)
        status = kiosk.visit_status(ticket["receipt"])["data"]
        self.assertEqual(status["state"], "Rejected")
        self.assertNotIn("hod_notes", status)

    def test_visit_grant_and_history(self):
        visit = {"role": "Parent", "student_id": self.roll, "name": "Test visitor",
                 "contact": self.family, "purpose": "Office hours"}
        url = "/api/bot/log-visit"
        self.assertEqual(self.client.post(url, json=visit).status_code, 403)
        verify = "/api/bot/verify-otp"
        code = self.request_code("checkin")
        receipt = self.client.post(verify, json=code)
        self.assertEqual(set(receipt.json()), {"verified", "verification_token"})
        self.assertEqual(self.client.post(verify, json=code).status_code, 400)
        visit["verification_token"] = receipt.json()["verification_token"]
        result = self.client.post(url, json=visit)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(self.client.post(url, json=visit).status_code, 403)
        queued = self.client.get("/api/visit_logs/queued", headers=self.hod)
        self.assertEqual(queued.json()[0]["visit_id"], result.json()["visit_id"])
        private = self.client.post(verify, json=self.request_code("records"))
        self.assertEqual(private.json()["student"]["roll_number"], self.roll)
        self.assertNotIn("verification_token", private.json())
        self.assertEqual(private.headers["Cache-Control"], "no-store")

    def test_expiry_attempts_and_provider_failure(self):
        url = "/api/bot/verify-otp"
        code = self.request_code("records")
        with patch.object(bot, "time") as clock:
            clock.monotonic.return_value = 10**15
            self.assertEqual(self.client.post(url, json=code).status_code, 400)
        code = self.request_code("records")
        invalid = {**code, "otp": "0" * 6}
        for _ in range(4):
            self.assertEqual(self.client.post(url, json=invalid).status_code, 401)
        self.assertEqual(self.client.post(url, json=invalid).status_code, 429)
        self.assertEqual(self.client.post(url, json=code).status_code, 400)
        code.pop("otp")
        with patch.object(bot, "_send_sms", return_value=False):
            result = self.client.post("/api/bot/request-otp", json=code)
        self.assertEqual(result.status_code, 503)
        self.assertEqual(self.client.post("/api/bot/request-otp", json=code).status_code, 429)
