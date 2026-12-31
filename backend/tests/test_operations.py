"""Operational contract checks on a disposable MySQL schema."""
import json
import os
import unittest
from unittest.mock import patch

if os.getenv("DB_HOST") != "testdb" or os.getenv("DB_NAME") != "academicflow_test":
    raise RuntimeError("Use compose.test.yaml for these checks.")

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from auth import hash_password, verify_password
from main import app


class Operations(unittest.TestCase):
    client = TestClient(app)

    def test_health(self):
        with self.assertNoLogs("academicflow.http"):
            for path in ("live", "ready"):
                result = self.client.get("/health/" + path)
                self.assertEqual(result.json(), {"status": path})
                self.assertEqual(result.headers["cache-control"], "no-store")

    def test_failure_responses(self):
        for exc, status, category in (
            (OperationalError("private-query", None, ValueError("private-value")), 503, "database"),
            (ValueError("private-value"), 500, "application"),
        ):
            with patch("operations.engine.connect", side_effect=exc), self.assertLogs("academicflow.http") as log:
                result = self.client.get("/health/ready")
                self.assertEqual(self.client.get("/health/live").status_code, 200)
            self.assertEqual(result.status_code, status)
            self.assertNotIn("private-", result.text + str(log.output))
            event = json.loads(log.records[0].getMessage())
            self.assertEqual(event["failure"], category)
            self.assertEqual(event["request_id"], result.headers["x-request-id"])

    def test_event_fields(self):
        with self.assertLogs("academicflow.http") as log:
            result = self.client.get("/api/proctor/students/123456?private-query=1",
                                     headers={"X-Request-ID": "private-id"})
            self.client.post("/api/private-route", json={"name": "private-body"})
        self.assertEqual(result.status_code, 401)
        self.assertNotIn("private-", str(log.output))
        one, two = [json.loads(r.getMessage()) for r in log.records]
        self.assertEqual(set(one), {"event", "time", "route", "status", "duration_ms", "request_id", "method"})
        self.assertTrue(one["route"].startswith("/api/proctor/students/{"))
        self.assertEqual(two["route"], "unmatched")
        self.assertNotEqual(one["request_id"], two["request_id"])
        self.assertEqual(one["request_id"], result.headers["x-request-id"])

    def test_password_byte_limit(self):
        password = "é" * 36
        hashed = hash_password(password)
        self.assertTrue(verify_password(password, hashed))
        self.assertFalse(verify_password(password + "x", hashed))
