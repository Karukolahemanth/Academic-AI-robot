# Staff access and kiosk verification

AcademicFlow has two web roles. Visitors, including students, use the Raspberry Pi. No schema migration is required for these changes.

## Before rollout

For production, use the external environment file and HTTPS Compose commands in [Phase 8](PHASE_8.md). The root `.env`, `CLIENT_ORIGIN` and direct API port below apply to development. Production staff traffic uses the same origin as Nginx.

1. Copy [.env.example](.env.example) to a private `.env` beside `docker-compose.yml`. Compose reads this root file. Standalone Uvicorn uses environment variables or `backend/.env`. Do not put secrets in Vite or repository files.
2. Set `MYSQL_ROOT_PASSWORD`, `DB_USER` and `DB_PASSWORD` to match the MySQL installation. MySQL does not update passwords in an existing volume when Compose values change. Coordinate rotation of previously embedded values and retain verified backups. Do not reset a volume to change passwords.
3. Generate a new random `JWT_SECRET` with at least 32 bytes of entropy and store it securely. The application rejects values shorter than 32 encoded bytes. Set `CLIENT_ORIGIN` to the exact staff browser origin, or a comma-separated list. The default is http://localhost:3000. The dashboard uses the same-origin proxy added in [Phase 7](PHASE_7.md). For direct cross-origin development clients include their exact origins. Configure TLS before a network rollout.
4. Set distinct random `HOD_ENROLLMENT_CODE` and `PROCTOR_ENROLLMENT_CODE` values. Distribute only the relevant code privately to approved staff. Empty codes close enrollment for that role. Identical codes close both. These are shared enrollment codes, so rotate or disable them after provisioning. They are never included in client configuration.
5. Set `HOD_DEPARTMENT` to the department spelling in the student directory. New HODs receive department and availability rows in the same transaction. Existing HODs need valid `hod_info` and `hod_availability` rows. Review existing staff roles and assignments with the department before enabling real access. Previous registrations are not automatically approved or reconciled.
6. Set `KIOSK_HOD_ID` to the approved HOD's numeric `users.user_id`. A newly enrolled HOD sees this ID on signup. If provisioning a first account, staff enrollment can run before this setting is filled. An unset, invalid or non-HOD ID keeps the queue and live office status unavailable. Changing the ID transfers responsibility for **all** local visits, including historic rows. This installation serves one office.
7. Configure Twilio or Fast2SMS on the backend, then follow the [kiosk instructions](raspberry_pi_kiosk/README.md). Without a provider, verification is unavailable. There is no demo-code response. Keep records and verification input off public audio, logs and the department knowledge base.
8. Run `docker compose config --quiet` before starting or recreating services. Recreate the backend after environment changes. Existing tokens from before this release require a fresh login. Update the kiosk client and backend together.

## Access contract

| Scope | Required identity and behavior |
|---|---|
| Signup | Staff name, email, password, role and matching `enrollment_code`. New passwords require at least eight characters and at most 72 UTF-8 bytes. |
| Login | Existing staff email and password. The API returns an eight-hour bearer token. Account removal, password change or a different current role invalidates the prior token. Browser logout clears local state. |
| HOD | Own profile, availability and personal tasks. Student names, directories and details require the HOD's department. |
| Office HOD | Only the configured HOD can read visits, see completed history, acknowledge requests or change appointment state. |
| Proctor | Own profile and tasks. Dashboard, list, detail and edits use current assignments. New students are assigned to the caller. There is no cross-Proctor delegation path. |
| Contact changes | Assigned Proctors may edit the student's and parents' registered mobile numbers individually. Use ten digits, optionally preceded by +91. Only supplied fields are updated. Duplicate personal rows require reconciliation. Confirm contact changes against the authorized source. |
| Kiosk | Guest and Faculty check-in need no academic access. Parent and Student check-ins require a single-use confirmation. A separate records verification returns the academic card. |

The API uses 401 for missing or expired staff identity, 403 for a role mismatch and 404 for a student outside the caller's scope. Missing office configuration returns 503. Public routes have process-local throttling. Client addresses must be forwarded only by trusted infrastructure. Use one API worker for now. Restarting it clears outstanding codes, visit confirmations and rate counters. Multi-worker deployment needs shared, atomic expiry and throttling state.

## Repeatable checks

Use a separate test project. It starts an isolated MySQL 8 service with temporary storage and no host ports. The Python tests refuse to run against the application database. SMS is stubbed. In PowerShell at the repository root, run the following.

```powershell
$env:TEST_DB_PASSWORD = [guid]::NewGuid().ToString('N')
$env:TEST_JWT_SECRET = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$project = 'academicflow-test-' + [guid]::NewGuid().ToString('N').Substring(0,8)
try {
    docker compose -p $project -f compose.test.yaml up --build --exit-code-from tests --attach tests
    if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed' }
} finally {
    docker compose -p $project -f compose.test.yaml down
}
```

The default test image builds from the backend Dockerfile. To reuse a matching local backend image, set `TEST_BACKEND_IMAGE` and replace `--build` with `--no-build`. The suite mounts current source read-only. For the frontend run `npm ci`, `npm run lint` and `npm run build` inside `frontend`. Run the kiosk tests from its own environment.

Before use with real people, verify both dashboard flows in a browser, the selected HOD account, provider delivery, the kiosk screen and keyboard, audio privacy, timeouts and two consecutive visitors on the target Pi. Keep actual student details out of test output.

## Verification record

On 30 December 2026, all seven integration tests passed with the local backend image, Python 3.12, current source and a separate temporary MySQL 8 instance. The suite checked signup, both staff logins, expired and invalidated sessions, all 32 staff route registrations, both student scopes, contact updates, office selection and verified visit submission. Synthetic test records and a stub SMS transport were used only in the isolated tests.

All 13 kiosk tests passed in the existing Windows virtual environment. Private-entry widgets and provider interactions were simulated. The frontend passed ESLint and the Vite production build in an isolated copy of the lockfile and source. Vite warned about the bundle size and outdated browser data. Compose configuration was validated using temporary values. This does not verify the deployed account data, browser interactions, real SMS, Gemini, Chroma or physical kiosk.

## Changed files by responsibility

- `backend/auth.py`, `database.py`, `main.py`, `limits.py` and the seven files in `backend/routers` implement staff, scope, privacy, verification and request handling.
- `frontend/src/App.jsx`, `authContext.js` and the components `AuthForm`, `HODSettings`, `ProctorSettings` and `ProctorStudents` handle session and edit behavior. `DashboardLayout`, `ProctorLayout`, `ProfileDropdown`, `HODProfile`, `ProctorProfile`, `HODToDoList`, `HODAvailabilityEditor`, `Appointments`, `HODAppointments`, `HODStudents` and `ProctorDashboard` use shared auth, token-aware fetching or safer error messages. `tailwind.config.js` and `vite.config.js` now use ES modules.
- `raspberry_pi_kiosk/api_client.py`, `kiosk_ui.py`, `session_manager.py`, `rag_engine.py`, `ui/ai_screen.py` and `ui/checkin_screen.py` implement separate private entry, receipt submission and visitor cleanup.
- `docker-compose.yml`, `.env.example`, `backend/.dockerignore`, both relevant READMEs and this guide document configuration. `compose.test.yaml`, `backend/tests/test_access.py` and `raspberry_pi_kiosk/tests/test_private_flow.py` cover the isolated checks.
