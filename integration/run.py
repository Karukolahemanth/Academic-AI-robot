"""Exercise the built Docker stack through real HTTP with synthetic records only."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "raspberry_pi_kiosk"))
from api_client import KioskAPIClient


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class TestStack:
    def __init__(self, production, directory):
        self.production = production
        self.project = "academicflow-it-" + secrets.token_hex(6)
        self.env = dict(os.environ, COMPOSE_DISABLE_ENV_FILE="1", COMPOSE_PROGRESS="plain", DB_USER="it_staff",
                        MYSQL_ROOT_PASSWORD=secrets.token_hex(24), DB_PASSWORD=secrets.token_hex(24),
                        JWT_SECRET=secrets.token_hex(32), HOD_ENROLLMENT_CODE=secrets.token_hex(16),
                        PROCTOR_ENROLLMENT_CODE=secrets.token_hex(16))
        self.env.pop("COMPOSE_ENV_FILES", None)
        self.env.pop("AF_IT_REVIEW_PASSWORD", None)

        if production:
            from loopback_tls import issue
            chain, key = issue(directory)
            self.env.update(TLS_CERT_FILE=chain, TLS_KEY_FILE=key)
            os.environ["REQUESTS_CA_BUNDLE"] = chain

    def compose(self, *args, capture=False, stdin=None, deployment=False):
        command = ["docker", "compose", "-p", self.project, "-f", "docker-compose.yml"]
        if self.production:
            command.extend(["-f", "compose.production.yaml"])
        if deployment:
            require(args[0] == "config", "Only inspect the deployment configuration")
        else:
            command.extend(["-f", "integration/compose.yaml"])
            if self.production:
                command.extend(["-f", "integration/production.yaml"])
        return subprocess.run([*command, *args], cwd=ROOT, env=self.env, check=True, text=True, input=stdin,
                              stderr=subprocess.STDOUT if args[0] == "logs" else None,
                              stdout=subprocess.PIPE if capture else None).stdout

    def validate(self):
        if self.production:
            deployment = json.loads(self.compose("config", "--format", "json", capture=True, deployment=True))
            services = deployment["services"]
            backend = services["backend"]
            require(not backend.get("ports") and not services["mysqldb"].get("ports"), "Unexpected exposure")
            ports = services["frontend"]["ports"]
            require(len(ports) == 1 and str(ports[0]["published"]) == "443" and ports[0]["target"] == 8443,
                    "Production must expose only HTTPS")
            require(backend["environment"].get("APP_ENV") == "production" and backend["read_only"]
                    and not backend.get("volumes") and not backend.get("command"), "Expected release API image")
            require(all(s["logging"]["options"]["max-file"] == "3" for s in services.values()),
                    "Expected bounded logs")
        config = json.loads(self.compose("config", "--format", "json", capture=True))
        services = config["services"]
        require(config["name"] == self.project and set(services) == {"frontend", "backend", "mysqldb"},
                "Unexpected Compose project")
        for name, service in services.items():
            require(not service.get("container_name"), "A fixed container name would clash with the application")
            for port in service.get("ports", []):
                require(port.get("host_ip") == "127.0.0.1" and name != "mysqldb", "Unexpected published port")
        if self.production:
            require(not services["backend"].get("ports"), "Unexpected API publication")
            require(services["frontend"]["ports"][0]["target"] == 8443, "Expected the TLS listener")
        require(not services["backend"].get("volumes"), "Backend must run from its built image")
        require(services["backend"]["environment"]["DB_NAME"] == "academicflow_test", "Unexpected database")
        require(services["mysqldb"]["environment"]["MYSQL_DATABASE"] == "academicflow_test", "Unexpected schema")
        for key in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER", "FAST2SMS_API_KEY"):
            require(not services["backend"]["environment"].get(key), "SMS providers must be disabled")
        volume = config["volumes"]["mysql_data"]
        require(not volume.get("external") and volume["name"] == self.project + "_mysql_data",
                "Database volume must belong to this test project")
        mounts = services["mysqldb"]["volumes"]
        require(len(mounts) == 1 and mounts[0]["type"] == "volume" and mounts[0]["source"] == "mysql_data",
                "Unexpected database mount")

    def url(self, service, port):
        endpoint = self.compose("port", service, str(port), capture=True).strip()
        require(re.fullmatch(r"127\.0\.0\.1:\d+", endpoint), "Expected an ephemeral loopback port")
        return ("https://" if self.production else "http://") + endpoint


class Workflows:
    def __init__(self, stack, password):
        self.stack, self.password = stack, password
        self.client = requests.Session()
        self.client.trust_env = False
        if stack.production:
            self.client.verify = stack.env["TLS_CERT_FILE"]
        self.headers = {}
        self.connect()

    def connect(self):
        self.web = self.stack.url("frontend", 8443 if self.stack.production else 80)
        self.kiosk = KioskAPIClient(self.web if self.stack.production else self.stack.url("backend", 5000))

    def health(self, ready=True):
        for name in ("live", "ready"):
            probe = self.client.get(self.web + "/health/" + name, timeout=12)
            expected = 503 if name == "ready" and not ready else 200
            require(probe.status_code == expected, f"{name} probe returned {probe.status_code}")
            require(probe.headers.get("Cache-Control") == "no-store", "Cached health response")
            if expected == 200:
                require(probe.json() == {"status": name}, "Unexpected probe response")

    def api(self, method, path, role=None, body=None, expected=200):
        result = self.client.request(method, self.web + "/api/" + path, headers=self.headers.get(role),
                                     json=body, timeout=12, allow_redirects=False)
        require(result.status_code == expected,
                f"{method} {path} expected {expected}, received {result.status_code}")
        require("no-store" in result.headers.get("cache-control", ""), f"{path} lost cache controls")
        require(re.fullmatch("[0-9a-f]{32}", result.headers.get("X-Request-ID", "")), "Missing request ID")
        return result.json()

    def staff(self):
        for path in ["/", "/hod/dashboard", "/proctor/students", "/proctor/reports"]:
            page = self.client.get(self.web + path, timeout=8)
            require(page.status_code == 200 and 'id="root"' in page.text, f"SPA failed at {path}")
        bundle = re.search(r'src="(/assets/[^"]+\.js)"', page.text)
        require(bundle, "No JavaScript bundle found")
        js = self.client.get(self.web + bundle[1], timeout=10)
        require(js.ok and "localhost:5000" not in js.text and "/api/auth" in js.text, "Incorrect API base in bundle")
        require("no-cache" in page.headers.get("Cache-Control", ""), "Stale HTML risk")
        require("frame-ancestors 'none'" in page.headers.get("Content-Security-Policy", ""), "Missing CSP")
        if self.stack.production:
            require("Strict-Transport-Security" in page.headers, "Missing transport policy")
            self.stack.compose("exec", "-T", "backend", "python", "-c",
                               "import os; assert os.getuid() != 0; from main import app; assert not app.openapi_url")
        require(js.headers.get("Content-Encoding") == "gzip" and len(js.content) < 350_000,
                "Expected compressed, split login bundle")
        require("max-age=31536000" in js.headers.get("Cache-Control", ""), "Asset caching missing")
        require(self.client.get(self.web + "/assets/missing.js", timeout=8).status_code == 404, "Stale asset fallback")
        self.health()
        print(f"PASS  Web headers, caching, gzip, {len(js.content)}-byte login bundle and both health probes")
        self.api("GET", "missing-route", expected=404)
        for role in ("HOD", "Proctor"):
            login = {"email": role.lower() + "@example.org", "password": self.password}
            account = self.api("POST", "auth/signup", body={
                **login, "name": "Test " + role, "role": role,
                "enrollment_code": self.stack.env[role.upper() + "_ENROLLMENT_CODE"],
            }, expected=201)
            if role == "HOD":
                require(account["userId"] == 1, "HOD office mismatch")
            result = self.api("POST", "auth/login", body=login)
            require(result["user"]["role"] == role, "Login returned the wrong role")
            self.headers[role] = {"Authorization": "Bearer " + result["accessToken"]}
        self.api("GET", "proctor/dashboard", "HOD", expected=403)
        self.api("GET", "visit_logs/queued", "Proctor", expected=403)
        print("PASS  Built SPA, route refresh, API proxy, enrollment, login and staff role separation")

    def student(self):
        payload = {"roll_number": "IT-TEST-01", "full_name": "Integration Student", "year_group": "2",
                   "department": "Engineering", "admission_type": "Original",
                   "personal_info": {"phone_number": "0" * 10}}
        created = self.api("POST", "proctor/students", "Proctor", payload, 201)
        self.sid = created["student_id"]
        self.student_path = f"proctor/students/{self.sid}"
        original = self.api("GET", self.student_path, "Proctor")
        require(not original["observations_enabled"], "Expected a fresh schema")
        self.stack.compose("exec", "-T", "backend", "python", "-",
                           stdin=(ROOT / "integration/seed.py").read_text(encoding="utf-8"))
        self.api("PUT", self.student_path, "Proctor", {"personal_info": {"phone_number": "1" * 10},
                                                      "observation": "Review attendance"})
        self.check_student()
        task = self.api("POST", "proctor/tasks", "Proctor", {"title": "Review attendance"}, 201)
        self.api("PATCH", f"proctor/tasks/{task['task_id']}", "Proctor", {"is_completed": True})
        stats = self.api("GET", "proctor/dashboard", "Proctor")
        require(stats["followUpCount"] == 1 and stats["students"][0]["follow_up"] == ["attendance"],
                "Follow-up did not match the test student's attendance")
        require(self.api("GET", "proctor/students?summary_only=true", "Proctor")["tasks"][0]["is_completed"],
                "Proctor task update missing")
        task = self.api("POST", "todo", "HOD", {"title": "Review requests"}, 201)
        updated = self.api("PUT", f"todo/{task['task_id']}", "HOD", {"is_completed": True})
        require(updated["is_completed"], "HOD task update missing")
        print("PASS  Student creation, optional migration, contact edit, private note, both reports and tasks")

    def check_student(self):
        proctor = self.api("GET", self.student_path, "Proctor")
        require(proctor["phone"] == "1" * 10 and proctor["observations"][0]["observation"] == "Review attendance",
                "Proctor update missing")
        hod = self.api("GET", f"hod/students/{self.sid}", "HOD")
        require("observations" not in hod and "Review attendance" not in json.dumps(hod), "Private note in HOD view")
        for row in (proctor, hod):
            require(row["attendance_percentage"] == 73 and row["academic_scores"][0]["internal_marks"] == 0,
                    "Academic report mismatch")

    def visit(self, role):
        result = self.kiosk.log_visit(role, "Integration " + role, "0" * 10, "Department meeting")
        require(result["ok"], "Kiosk check-in failed")
        return result["data"]

    def decision(self, ticket, action, expected=200, **fields):
        return self.api("PUT", f"visit_logs/{ticket['visit_id']}/update-status", "HOD",
                        {"action_taken": action, **fields}, expected)

    def confirm(self, ticket, state):
        result = self.kiosk.visit_status(ticket["receipt"])
        require(result["ok"], "Kiosk did not receive its decision")
        data = result["data"]
        require(data["state"] == state and data["visit_id"] == ticket["visit_id"], "Ticket state mismatch")
        require(set(data) == {"visit_id", "state", "scheduled_time", "queue_position"}, "Unexpected ticket data")
        return data

    def visitors(self):
        ist = timezone(timedelta(hours=5, minutes=30))
        back = (datetime.now(ist) + timedelta(hours=1)).replace(second=0, microsecond=0)
        self.api("PUT", "hod/availability", "HOD", {"is_available": False,
                                                     "estimated_return_time": back.isoformat()})
        status = self.kiosk.get_hod_status()["data"]
        require(not status["is_available"] and status["estimated_return_time"] == back.isoformat(),
                "HOD return time did not reach the kiosk in IST")
        self.api("PUT", "hod/availability", "HOD", {"is_available": True, "status_message": "Office open"})
        status = self.kiosk.get_hod_status()["data"]
        require(status["is_available"] and status["estimated_return_time"] is None, "Stale kiosk status")
        require(self.api("GET", "bot/status")["is_available"], "HOD status not visible through proxy")
        blocked = self.kiosk.log_visit("Student", "Test", "1" * 10, "Meeting", "IT-TEST-01")
        require(blocked.get("status") == 403, "Student check-in must require a grant")
        no_sms = self.kiosk.request_parent_otp("IT-TEST-01", "1" * 10, "Student")
        require(no_sms.get("status") == 503, "SMS must fail closed with providers disabled")
        first, second = self.visit("Guest"), self.visit("Alumni")
        self.old_receipt = first["receipt"]
        require(self.confirm(second, "Pending")["queue_position"] == 2, "Incorrect initial queue")
        rows = self.api("GET", "visit_logs/queued", "HOD")
        require({r["visit_id"] for r in rows} == {first["visit_id"], second["visit_id"]}, "Staff queue mismatch")
        self.api("PUT", "visit_logs/acknowledge-new", "HOD", {"visit_ids": [first["visit_id"]]})
        self.decision(first, "Approved", hod_notes="Internal only")
        self.confirm(first, "Approved")
        require(self.confirm(second, "Pending")["queue_position"] == 1, "Queue did not advance")
        self.decision(first, "Completed")
        self.confirm(first, "Completed")
        third = self.visit("Faculty")
        slot = (datetime.now(ist) + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0)
        self.decision(second, "Scheduled", scheduled_time=slot.isoformat())
        require(self.confirm(second, "Scheduled")["scheduled_time"] == slot.isoformat(), "Wrong meeting time")
        self.decision(third, "Scheduled", 409, scheduled_time=(slot + timedelta(minutes=29)).isoformat())
        self.confirm(third, "Pending")
        self.decision(third, "Rejected")
        self.confirm(third, "Rejected")
        self.decision(second, "Cancelled")
        self.confirm(second, "Cancelled")
        print("PASS  Local kiosk HTTP, provider-disabled OTP, queue, approval, completion, IST scheduling, overlap, rejection and cancellation")

    def restart(self):
        self.stack.compose("stop", "mysqldb")
        self.health(ready=False)
        print("PASS  Live API with database stopped reported not ready")
        self.stack.compose("stop", "backend")
        require(not self.kiosk.get_hod_status()["ok"], "Kiosk missed the service interruption")
        self.stack.compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "150")
        self.connect()
        self.health()
        require(self.kiosk.get_hod_status()["data"]["is_available"], "Availability lost on restart")
        require(self.kiosk.visit_status(self.old_receipt).get("expired"), "Old receipt survived restart")
        self.check_student()
        history = self.api("GET", "visit_logs/history", "HOD")
        require({r["state"] for r in history} == {"Completed", "Rejected", "Cancelled"}, "History lost on restart")
        print("PASS  API interruption and recovery, MySQL persistence, receipt expiry and HOD history")

    def logs(self):
        output = self.stack.compose("logs", "--no-color", "--no-log-prefix", "backend", "frontend", capture=True)
        for value in (self.password, self.old_receipt, self.stack.env["HOD_ENROLLMENT_CODE"],
                      self.headers["Proctor"]["Authorization"].split()[1], "IT-TEST-01", "Integration Student",
                      "Review attendance", "hod@example.org", "summary_only=true", "Department meeting"):
            require(value not in output, "Sensitive test value in service logs")
        events = [json.loads(line) for line in output.splitlines() if line.startswith('{"event":')]
        require(any(e.get("failure") == "database" and e["status"] == 503 for e in events),
                "Missing database outage event")
        require(any(e.get("route") == "/api/proctor/students/{student_id}" for e in events),
                "Missing templated student route")
        report = subprocess.run([sys.executable, "-B", "ops/summarize.py"], cwd=ROOT, input=output,
                                text=True, stdout=subprocess.PIPE)
        counts = json.loads(report.stdout)
        require(report.returncode == 1 and counts["database_errors"] >= 1 and counts["denied"] >= 2
                and counts["gateway_5xx"] >= 1, "Monitor missed a known test event")
        print("PASS  Structured logs, monitor alerts, database errors and test data exclusions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true", help="Pause for an interactive browser check before cleanup")
    parser.add_argument("--production", action="store_true", help="Test the HTTPS deployment on loopback")
    args = parser.parse_args()
    password = os.getenv("AF_IT_REVIEW_PASSWORD") if args.review else secrets.token_urlsafe(20)
    require(password and len(password) >= 12, "Set a disposable AF_IT_REVIEW_PASSWORD of at least 12 characters")
    os.environ["NO_PROXY"] = "127.0.0.1,localhost"
    with TemporaryDirectory(prefix="academicflow-it-") as directory:
        run(TestStack(args.production, directory), password, args.review)


def run(stack, password, review):
    stack.validate()
    print("Starting isolated project", stack.project, flush=True)
    try:
        stack.compose("up", "--build", "-d", "--wait", "--wait-timeout", "150")
        flows = Workflows(stack, password)
        flows.staff()
        flows.student()
        flows.visitors()
        flows.restart()
        flows.logs()
        if review:
            flows.visit("Guest")
            print(f"Browser check at {flows.web} with hod@example.org or proctor@example.org", flush=True)
            input("Press Enter to finish the review and remove this test project. ")
    finally:
        stack.compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
