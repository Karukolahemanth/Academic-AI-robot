# Phase 7 · Integration and testing

The software checks cover the React dashboard, Nginx, FastAPI, MySQL 8 and the local Python kiosk client. The project owner chose to leave the physical Raspberry Pi network check pending. No production instance, live staff account, real student record or SMS provider was used.

## Deployment issue fixed

The dashboard previously called `http://localhost:5000` from the staff browser. On a different computer that address refers to the staff device. Staff requests now use `/api/` on the dashboard's own origin. In Docker, Nginx resolves the backend service through Docker DNS. Development and preview requests use the Vite proxy to port 5000 on the development host. The Raspberry Pi continues to use its separately configured `API_BASE_URL`.

Compose waits for the API to respond before starting Nginx. The frontend image now installs from the lockfile using `npm ci` and excludes local dependencies, environment files and prior builds. The login screen shows the actual queue polling interval and meeting length in place of unmeasured accuracy and speed claims.

## Reproduce the full-stack check

Use Docker Desktop or Docker Engine with a Compose plugin supporting `!override`, `!reset` and `up --wait`. The test host needs Python and Requests. The existing kiosk environment includes Requests. Run from the repository root.

```powershell
.\raspberry_pi_kiosk\venv\Scripts\python.exe -B -u integration/run.py
```

On Linux with the kiosk virtual environment activated, run `python -B -u integration/run.py`.

1. The runner generates a unique Compose project, temporary passwords, a signing key and role enrollment codes. It disables default Compose environment file loading and validates the merged configuration before startup.
2. The test overlay removes fixed container names, the backend source mount and the MySQL host port. Nginx and the API get dynamic loopback ports. Both SMS providers are disabled. The database uses a fresh project-specific volume.
3. The runner builds the application Dockerfiles, checks the served JavaScript and SPA routes, and sends staff HTTP calls through Nginx. The real kiosk client connects directly to the test API. The two test users and the student are created through the application. A guarded fixture inserts synthetic academic measurements and applies the optional Phase 4 migration inside this test database only.
4. The runner stops and starts the API and MySQL, checks recovery and verifies saved records. Its cleanup removes the generated project's services, local images, network and volume. Shared base images and the Docker build cache may remain.

For an interactive review set `AF_IT_REVIEW_PASSWORD` to a **disposable** password of at least 12 characters and append `--review`. The runner displays the local URL and pauses after adding a new guest. Sign in as `hod@example.org` or `proctor@example.org`. Sign out and press Enter in the test terminal to finish cleanup. Never reuse an actual employee password.

## Results

| Check | Observed outcome |
|---|---|
| Frontend | 8 tests passed. ESLint and the Vite production build passed. Vite development and preview proxy settings were checked. |
| FastAPI and MySQL | 20 tests passed using the separate [backend test procedure](PHASE_2.md), including staff scope, scheduling, concurrency, registered visitor verification and academic records. |
| Kiosk | 43 tests passed on Windows including the hidden Tk tests. The optional ChromaDB case was skipped locally. Its separate Docker result is in [Phase 6](PHASE_6.md). |
| Container deployment | Both Dockerfiles built. All three services started. Nginx served the SPA, its JavaScript bundle and the API on one origin. API responses retained their cache controls. |
| Staff workflow | Both roles enrolled and signed in. Role separation, assigned student creation, phone editing, attendance follow-up, HOD and Proctor reports, a Proctor-only note and task completion passed. Zero marks remained distinct from missing marks. |
| Kiosk over HTTP | The local client read office status, submitted visits, tracked queue position and received immediate approval, completion, scheduling, rejection and cancellation. An attempted 29-minute overlap returned HTTP 409. The scheduled time returned with the IST offset. |
| Restart | The kiosk detected the interruption. After restart the office status, student data, private note and visit history persisted. The old in-memory visitor receipt expired. |
| Browser review | HOD sign-in, immediate approval, department analytics, the student report, visit history and sign-out worked. The Proctor opened the flagged record, saved an observation and opened its report. The report omitted private notes. No browser console errors appeared during the review. |

The new stack test exercises the real HTTP services. With SMS disabled, a registered student without verification was denied and an SMS request returned service unavailable. The successful OTP path was exercised in the backend suite with simulated delivery. Neither run sends a real code. The browser review used the isolated accounts and synthetic records, and preceded the final sign-in copy change.

## Limitations and remaining checks

- The physical Pi's LAN path, its touchscreen and audio devices remain unverified. Use the [hardware checklist](PHASE_5.md) on the intended network. Live Gemini and SMS services were not contacted.
- The test deployment uses isolated names, loopback ports, a clean schema and the packaged backend. It does not exercise a production database restore, production TLS or a site's bind-mounted source.
- Vite reported an approximately 978 kB main JavaScript bundle and outdated browser compatibility data. Backend dependencies reported UTC deprecation warnings. These remain for the production-readiness phase.

## Files changed

| Files | Change |
|---|---|
| `docker-compose.yml` | API startup health check and frontend dependency |
| `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf`, `frontend/vite.config.js` | Reproducible build inputs and API forwarding |
| `frontend/src/components/AuthForm.jsx` | Same-origin sign-in and enrollment, verified sign-in copy |
| `frontend/src/components/HODAvailabilityEditor.jsx`, `HODProfile.jsx`, `HODSettings.jsx`, `HODStudents.jsx`, `HODToDoList.jsx`, `ProctorProfile.jsx`, `ProctorSettings.jsx` | Relative API paths for staff workflows |
| `frontend/src/useProctorData.js`, `frontend/src/visits.js` | Relative API paths for roster, report, task and visitor requests |
| `integration/compose.yaml`, `integration/run.py`, `integration/seed.py` | Isolated full-stack test, optional browser review, database fixture and cleanup |
| `README.md`, `PHASE_2.md`, `PHASE_7.md` | Updated routing, setup and test evidence |
