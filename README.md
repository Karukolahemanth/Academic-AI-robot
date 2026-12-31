# 🎓 AcademicFlow-AI

> An AI-powered Academic Management System for Heads of Departments (HODs) and Proctors — built to streamline student monitoring, visitor management, and academic analytics.

---

## 📌 Table of Contents

- [About the Project](#about-the-project)
- [System Architecture](#system-architecture)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Quick Start with Docker](#quick-start-with-docker)
- [Staff access and verification](#staff-access-and-verification)
- [Production deployment](#production-deployment)
- [API Endpoints](#api-endpoints)
- [Hardware Kiosk Integration](#hardware-kiosk-integration)
- [Project Structure](#project-structure)

---

## 📖 About the Project

**AcademicFlow-AI** is a full-stack academic dashboard built for the CSM Department at ANITS. It provides:

- **HODs** with a real-time overview of visitor appointments, student performance, and department-wide analytics.
- **Proctors** with individual student academic tracking — marks, attendance, SGPA/CGPA, and more.
- A **Hardware Kiosk API** that integrates with a Raspberry Pi device at the HOD office entrance to manage visitor queues digitally.

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      AcademicFlow-AI                        │
│                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │
│  │   Frontend   │    │   Backend    │    │   Database   │  │
│  │  React/Vite  │───▶│   FastAPI    │───▶│    MySQL     │  │
│  │  Port: 3000  │    │  Port: 5000  │    │  Port: 3307  │  │
│  │  Nginx (prod)│    │  JWT Auth    │    │  SQLAlchemy  │  │
│  └──────────────┘    └──────┬───────┘    └──────────────┘  │
│                             │                               │
│                    ┌────────▼────────┐                      │
│                    │  Kiosk Bot API  │                      │
│                    │ /api/bot/status │ ← No auth needed     │
│                    │ /api/bot/log-   │                      │
│                    │   visit         │                      │
│                    └────────▲────────┘                      │
└─────────────────────────────│───────────────────────────────┘
                              │ HTTP POST
                   ┌──────────┴──────────┐
                   │  Raspberry Pi Kiosk │
                   │  (Physical device   │
                   │   at HOD entrance)  │
                   └─────────────────────┘
```

---

## ✨ Features

### 👨‍💼 HOD Dashboard
- **Availability** — Publish an office message and optional return estimate in IST.
- **Visitor queue** — Review arrivals in order and acknowledge new tickets.
- **Appointments** — Approve a meeting now, schedule or reschedule a 30-minute slot, reject, cancel or complete a visit.
- **Visit history** — Search closed visits and review private notes.
- **Student records** — Review department CGPA and attendance, filter the roster and print student reports.
- **Tasks** — Track priorities, due dates, overdue reminders and completion.

See the [Phase 3 dashboard guide](PHASE_3.md) for decision rules, reporting definitions, deployment considerations and test results.

### 👨‍🏫 Proctor Dashboard
- **My Students** — Search and filter assigned students, edit contact details and manage tasks.
- **Academic records** — Review subject results, midterms, lab marks, credits, attendance and achievements.
- **Analytics** — Compare recorded semester SGPA and CGPA, with separate averages and coverage counts.
- **Follow-up** — Flag attendance below 75%, latest SGPA below 6 or CGPA below 6.
- **Reports** — Print an individual academic report for all semesters or one semester.
- **Optional MySQL extension** — Display imported theory external marks and record private Proctor observations.

See [Phase 4 setup and verification](PHASE_4.md) for the optional migration, assignment rules and reporting behavior.

### 🤖 Hardware Kiosk (Raspberry Pi)
- Visitors register at the physical kiosk
- System checks HOD availability in real time
- Visit logged to the HOD's queue automatically

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 19, Vite, Tailwind CSS, React Router, Axios |
| **Backend** | Python 3.12, FastAPI, Uvicorn, SQLAlchemy ORM, PyMySQL, Pydantic |
| **Database** | MySQL 8.0 |
| **Auth** | JWT (`python-jose`, HS256) + `bcrypt` |
| **Containerization** | Docker, Docker Compose |
| **Web Server** | Nginx (production frontend serving) |
| **Hardware** | Raspberry Pi (kiosk device) |

---

## ✅ Prerequisites

Make sure the following are installed on your machine:

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (v20+)
- [Git](https://git-scm.com/)

> No Python, Node.js, or MySQL installation required — Docker handles everything!

---

## 🚀 Quick Start with Docker

This quick start uses development ports, HTTP, a backend source mount and automatic reload. Use the [production guide](PHASE_8.md) for a network deployment and real records. The diagram above shows development ports.

### Step 1 — Clone the Repository

```bash
git clone https://github.com/Karukolahemanth/Academic-AI-robot.git
cd Academic-AI-robot
```

### Step 2 — Configure and start all services

Copy [`.env.example`](.env.example) to `.env` alongside `docker-compose.yml`. Set the database credentials and a new random JWT signing key. Set staff enrollment and office values as described in [Phase 2 setup](PHASE_2.md). Keep all local `.env` files private. Existing database volumes retain their original credentials.

```bash
docker compose up --build -d
```

This command will:
- 📦 Pull `mysql:8.0`, `python:3.12-slim`, `node:22-alpine`, and `nginx:stable-alpine` images
- 🔨 Build the FastAPI backend and React frontend Docker images
- 🚀 Start all 3 containers (`academic_mysql`, `academic_backend`, `academic_frontend`)
- 🗄️ Automatically create all database tables via SQLAlchemy (`Base.metadata.create_all`)

Check readiness with `docker compose ps`. The first build downloads images and dependencies.

### Step 3 — Optional restore from an authorized backup

If you have the SQL backup file (`academic_db_backup.sql`):

```powershell
# Windows PowerShell — Convert and restore
$src = "C:\path\to\academic_db_backup.sql"
$dst = "C:\path\to\academic_db_backup_utf8.sql"
$content = [System.IO.File]::ReadAllText($src, [System.Text.Encoding]::Unicode)
[System.IO.File]::WriteAllText($dst, $content, [System.Text.Encoding]::UTF8)

docker cp $dst academic_mysql:/tmp/backup_utf8.sql
docker exec -it academic_mysql mysql -u root -p academic_db -e "source /tmp/backup_utf8.sql"
```

```bash
# Linux / Mac
docker cp academic_db_backup.sql academic_mysql:/tmp/backup_utf8.sql
docker exec -it academic_mysql mysql -u root -p academic_db -e "source /tmp/backup_utf8.sql"
```

Restart the backend after restoring the database.

```bash
docker restart academic_backend
```

### Step 4 — Access the Application

| Service | URL |
|---|---|
| 🌐 **Web App** | http://localhost:3000 |
| ⚙️ **Backend API** | http://localhost:5000 |
| 📚 **Swagger API Docs** | http://localhost:5000/docs |
| 🗄️ **MySQL** | `localhost:3307` |

---

## Staff access and verification

There are no default login credentials. The department distributes distinct enrollment codes for HOD and Proctor staff. Read [Phase 2 setup and checks](PHASE_2.md) before enabling access. Assign the installed kiosk to one HOD staff ID. Visitors use the Pi only.

## Production deployment

The [Phase 8 deployment and operations guide](PHASE_8.md) covers HTTPS certificates, backups, rollout, rollback and release checks. The [production overlay](compose.production.yaml) publishes only Nginx on port 443. Staff and the kiosk share the HTTPS origin. The API and MySQL stay on the Compose network.

Use `GET /health/live` for API liveness and `GET /health/ready` for database readiness. The [log summary](ops/summarize.py) counts slow requests, access denials and server errors without printing request content. Run `python -B -u integration/run.py --production` with Docker, Requests and cryptography to test the release on a temporary loopback port using synthetic records.

---

## 🛑 Useful Docker Commands

```bash
# View logs from all services
docker compose logs -f

# View logs for a specific service
docker logs academic_backend -f
docker logs academic_frontend -f
docker logs academic_mysql -f

# Stop all containers (preserves data)
docker compose down

# Rebuild after code changes
docker compose up --build -d

# Check running containers
docker ps
```

---

## 📡 API Endpoints

### Authentication (Public)
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/signup` | Register approved staff with their role-specific enrollment code |
| `POST` | `/api/auth/login` | Login and receive JWT token |

### Kiosk visitor API
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/bot/status` | Get HOD availability status |
| `POST` | `/api/bot/log-visit` | Log a new visitor from the kiosk |
| `POST` | `/api/bot/visit-status` | Read the current ticket using the active receipt in the request body |

Parent and Student check-ins require a single-use verification token. Request and verify a code using `POST /api/bot/request-otp` and `POST /api/bot/verify-otp` with the same purpose. See [the kiosk guide](raspberry_pi_kiosk/README.md).

### HOD APIs (Requires JWT Token)
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/hod/students` | List all department students |
| `GET` | `/api/hod/students/{student_id}` | Read one department student's profile and academic report |
| `GET/PUT` | `/api/hod/availability` | Manage HOD availability |
| `GET/PUT` | `/api/visit_logs/...` | Configured office HOD only |
| `GET/POST/PUT/DELETE` | `/api/todo` | HOD task management |

### Proctor APIs (Requires JWT Token)
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/proctor/dashboard` | Proctor summary + student list |
| `GET` | `/api/proctor/students?summary_only=true` | Assigned roster and the current Proctor's tasks |
| `GET/PUT` | `/api/proctor/students/{student_id}` | Assigned profile, contact updates and optional private observations |
| `POST` | `/api/proctor/tasks` | Create a Proctor task |
| `PATCH` | `/api/proctor/tasks/{task_id}` | Update completion on a Proctor's own task |

---

## Integration checks

See [Phase 7 setup and results](PHASE_7.md) for the isolated Docker workflow. The staff dashboard sends requests to `/api/` on its own origin. Nginx forwards these to the Compose backend. Vite development and preview servers forward them to `http://127.0.0.1:5000`. Configure the kiosk's `API_BASE_URL` separately.

## 📟 Hardware Kiosk Integration

The Raspberry Pi kiosk at the HOD office entrance offers check-in, a department guide, office availability and a voice or text assistant. Read the [Phase 5 implementation and verification report](PHASE_5.md), [Phase 6 assistant guide](PHASE_6.md) and [kiosk setup instructions](raspberry_pi_kiosk/README.md).

1. Visitors select Parent, Student, Faculty, Alumni or Guest and enter their details using the touchscreen.
2. Parents and students verify a registered mobile number before submitting a visit. A separate private assistant panel verifies access to academic results.
3. The review screen shows office availability from `GET /api/bot/status`. The visitor submits the request through `POST /api/bot/log-visit`.
4. The confirmation screen shows the ticket, queue position and live decisions until the visitor exits or the screen times out.

The configured HOD's dashboard refreshes every ten seconds. The active kiosk ticket refreshes every five seconds. Decisions are shown on screen without collecting extra contact information.

---

## 📁 Project Structure

```
Academic-AI-robot/
├── backend/
│   ├── models/
│   │   ├── __init__.py
│   │   └── models.py             # SQLAlchemy ORM models & relationships
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── auth.py               # Login / Signup endpoints
│   │   ├── bot.py                # Kiosk API endpoints
│   │   ├── hod.py                # HOD availability & profile
│   │   ├── hod_students.py       # HOD department student queries
│   │   ├── proctor.py            # Proctor dashboard, students, tasks & profile
│   │   ├── todo.py               # To-Do task CRUD
│   │   └── visit_logs.py         # Visitor queue & FSM status transitions
│   ├── auth.py                   # JWT & bcrypt helpers + RBAC dependencies
│   ├── database.py               # SQLAlchemy engine & session dependency
│   ├── main.py                   # FastAPI app entry point & CORS
│   ├── requirements.txt          # Python dependencies
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── components/           # All React components
│   │   │   ├── AuthForm.jsx      # Login page
│   │   │   ├── DashboardLayout.jsx
│   │   │   ├── HODAppointments.jsx
│   │   │   ├── HODStudents.jsx
│   │   │   ├── ProctorDashboard.jsx
│   │   │   ├── ProctorStudents.jsx
│   │   │   └── ...
│   │   ├── App.jsx               # Routing & Auth context
│   │   └── main.jsx
│   ├── nginx.conf                # Nginx config for React SPA routing
│   ├── Dockerfile
│   └── package.json
│
├── scripts for marks/            # Python scripts for mark extraction
│   ├── extract_sem2.py
│   └── extract_sem4.py
│
├── docker-compose.yml            # Orchestrates all 3 services
└── README.md
```

---

## 👥 Team

| Name | Role | GitHub |
|---|---|---|
| Karukola Hemanth | Full Stack Developer | [@Karukolahemanth](https://github.com/Karukolahemanth) |
| Khasif | Full Stack Developer | [@khasif](https://github.com/khasif) |
| Uttaravilli Geetika | Full Stack Developer | [@GeetikaUttaravilli](https://github.com/GeetikaUttaravilli) |
| Moyya Hasini | Full Stack Developer | [@jaanuhasini](https://github.com/jaanuhasini) |

---

## 📄 License

This project is built for academic purposes at **ANITS (Anil Neerukonda Institute of Technology and Sciences)**, CSM Department.
