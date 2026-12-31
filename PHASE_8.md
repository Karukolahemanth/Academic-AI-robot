# Phase 8 · Production readiness

**Release status** — The development and production configurations passed local Docker checks with synthetic records. The HTTPS run used a temporary loopback certificate. No campus deployment, real accounts, production database, live SMS or Gemini calls were involved. The physical Raspberry Pi check remains pending by request.

## Deployment model

Staff browsers and the visitor kiosk connect to one HTTPS origin. Nginx serves React and forwards `/api/`, `/health/live` and `/health/ready` to FastAPI. The production overlay publishes only TCP 443. It leaves MySQL and the API on the project network. The default Compose file alone is for development and still publishes HTTP ports, mounts source and enables reload.

Use one backend process and one replica. Pending OTPs, check-in grants, ticket receipts and throttles live in memory. A restart clears them. Visits, decisions, appointments, staff records and tasks persist in MySQL. Coordinate restarts with the office and ask visitors to check with staff before repeating an interrupted submission.

## Release checklist

1. Use an approved host, a dedicated DNS name, and a matching certificate chain and private key in PEM format. Restrict TCP 443 to the intended network. This setup terminates TLS at Nginx, has no HTTP listener on the host and sends a one-year HSTS policy. Plan renewal before enabling it.
2. Use Docker Compose with `up --wait`, `!override` and `!reset` support. The [Compose merge rules](https://docs.docker.com/reference/compose-file/merge/) explain how the overlay replaces development ports and clears mounts. Keep the project network private. Uvicorn accepts proxy headers from this network and Nginx replaces the client IP and scheme headers. Revisit this trust boundary before adding services or another proxy.
3. Record the approved revision, image IDs, configuration version, current Compose project name and volume. Keep the prior images and deployment files available. A different project name selects a different volume. The example below is for a **new** site. For an existing installation, verify the intended volume and migration plan before starting.
4. Back up the approved database using the site's MySQL backup procedure. Protect exports like live student records. Restore the backup to an isolated MySQL 8 instance, reconcile table counts, staff assignments and visit history, and check the application against that copy. Record the recovery point and restore duration. Never test a restore against the live volume.
5. Copy [the example](.env.example) to a private file **outside the checkout** such as `/etc/academicflow/site.env`. Use a clean operator shell so exported variables do not override the file. Supply separate root and application database credentials, a freshly generated JWT key with at least 32 random bytes, and absolute `TLS_CERT_FILE` and `TLS_KEY_FILE` paths. Limit access to the file, key, backups and Docker daemon. Compose mounts the TLS files as secrets. Database, enrollment, signing and SMS settings remain service environment variables. Avoid printing expanded Compose configuration.
6. Follow [staff setup](PHASE_2.md). Rotate any previously embedded credentials at their source. Changing the env file alone will not update passwords on an existing volume. Confirm HOD department, Proctor assignments, approved role codes and the single office's `KIOSK_HOD_ID`. During first enrollment keep access restricted. Close unnecessary enrollment and recreate the backend after setting the approved office ID. Configure one SMS provider before enabling student or parent verification.
7. Verify the core schema. Startup creates missing tables but does not upgrade existing columns. The [optional Phase 4 migration](PHASE_4.md) enables theory external marks and private observations. Phase 8 adds no database migration.
8. Run the isolated checks below before the change window. Keep previous images available for rollback. The Dockerfiles use moving base tags, so preserve the exact tested release images or record and pin your approved image digests for promotion.

### Launch on the intended host

The following Bash commands assume the repository root and a new site. Substitute the real hostname and site file. Keep using the same Compose options for every production command.

```bash
af=(docker compose --env-file /etc/academicflow/site.env -p academicflow-prod -f docker-compose.yml -f compose.production.yaml)
"${af[@]}" config --quiet
"${af[@]}" up -d --build --wait --wait-timeout 180
"${af[@]}" ps
"${af[@]}" images
curl --fail --silent --show-error --max-time 10 https://office.example.org/health/live
curl --fail --silent --show-error --max-time 10 https://office.example.org/health/ready
```

Check that only the frontend publishes a host port. Verify the certificate chain from a staff workstation. With approved test accounts confirm HOD scope, Proctor assignments, the current office, and sign-out. For a private CA use the site's trust bundle. Do not skip certificate verification.

Set the [kiosk](raspberry_pi_kiosk/README.md) to `API_BASE_URL=https://office.example.org` without an API suffix. Verify the Pi's network path, clock, touch, microphone and speakers on site. Use an approved test number to check SMS and use only public prompts for any live assistant check. The loopback runner does not validate these dependencies.

After replacing certificate files, recreate the frontend with `"${af[@]}" up -d --no-build --force-recreate --wait frontend` and verify the new chain and expiry externally. Keep the key outside the images and off the Pi.

### Rollback

If readiness, access scope or persistence checks fail, pause check-ins and keep the site restricted. Capture the failing request ID, time and service status. Reapply the saved Compose and environment configuration and restore the approved previous image tags from the recorded image IDs. Run the same project with `"${af[@]}" up -d --no-build --wait`. Check readiness, sign-in and visit history again. Do not remove volumes. If a schema change is incompatible, have the database owner reconcile writes since the backup and recover to a separate volume before switching traffic. A container restart alone cannot reverse schema changes.

## Defensive review

| Area | Implemented and verified | Operational consideration |
|---|---|---|
| Staff access | Existing role and assignment tests cover HOD, Proctor and office boundaries. Password verification now enforces the same 72-byte UTF-8 limit as password creation. | Staff JWTs remain in browser local storage for up to eight hours. Use managed devices, sign out and keep enrollment codes closed between provisioning windows. Review older accounts with the department. |
| Kiosk | The local Python client used the same verified HTTPS origin as staff. A missing verification grant was denied and an unconfigured SMS provider returned 503. The backend suite simulates successful delivery. | Real delivery, campus trust and device checks remain outstanding. Registered phone edits affect OTP destinations. Only assigned Proctors can edit those records. |
| API | Production uses a non-root, read-only backend with a temporary directory, dropped capabilities, no reload, one worker and no generated API documentation or cross-origin middleware. Database pool and socket waits are bounded. | MySQL credentials and application settings need restricted host access. Readiness checks a database query, not office setup, provider health or schema completeness. |
| Web | TLS, a same-origin content policy, framing restrictions, a no-referrer policy and restricted device permissions are set at Nginx. Login uses local graphics. Header placement follows [Nginx inheritance rules](https://nginx.org/en/docs/http/ngx_http_headers_module.html). | Inline styles remain enabled for React layout and charts. Test the site's own certificate renewal and any upstream proxy separately. |
| Logs | The application uses fixed fields and route templates. Automated checks cover sample secret, record and query exclusions. The design follows [OWASP data exclusion guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude). | Limit access to system and provider diagnostics. The request stream is operational telemetry and cannot identify who changed a phone number. |

This review covers deployment settings, application controls and their functional tests. No penetration test, dependency assurance certification, live traffic load test or real backup restore was performed.

## Operations and monitoring

- Probe both paths over HTTPS from the intended client network. Liveness returns 200 with `live`. Readiness returns 200 with `ready` after a MySQL query, or 503 for database failure. An unavailable API can cause an Nginx 502 or 504. Docker also checks the local static index and MySQL process. A health failure by itself does not restart a running container.
- API responses carry `Cache-Control: no-store` and a server-generated `X-Request-ID`. Request events include UTC time, ID, method, route template, status and time to response headers in milliseconds. Unexpected failures add only a category. Successful health checks are omitted. Raw access logs are disabled. Nginx emits a separate status and duration event on 5xx responses.
- Each production service uses [Docker log rotation](https://docs.docker.com/engine/logging/drivers/json-file/) with a 10 MB threshold and three files. Check disk capacity, certificate expiry, backup freshness and service health with the site's monitoring system. No external monitoring account or alert channel was configured.

Run this summary from the same Bash session. Use a bounded window and check for Compose errors as well as the summary exit code.

```bash
set -o pipefail
"${af[@]}" logs --no-color --no-log-prefix --since 10m backend frontend | python3 -B ops/summarize.py
```

The summary counts API requests, 4xx, denials, throttling, 5xx, database errors, requests taking at least one second and gateway 5xx. Denied and throttled requests are included in 4xx. A gateway 5xx can also appear in API counts. Exit code 1 indicates a server or gateway error in the window. Exit code 2 means no usable requests, which can be normal while idle. Exit code 0 means there was traffic without 5xx responses. Pair this report with the health probes.

If liveness passes and readiness fails, check MySQL availability, pool pressure, disk and configuration. If both fail, check TLS, the frontend and backend service states. For a healthy stack with 503 responses check office assignment and SMS setup. Repeated 429 responses warrant a review of request frequency and proxy routing. Use the request ID and timestamp for support. Do not copy credentials, phone numbers or academic records into support tickets.

## Reproduce the checks

Run from the repository root with Docker and a Python environment containing Requests and cryptography. The kiosk environment used on Windows includes both. The runner disables default Compose env loading, supplies temporary credentials and checks project isolation. It creates a fresh schema and removes its own containers, images, network and volume in cleanup. The HTTPS run adds a temporary IP certificate trusted only by the test process. It publishes a random loopback port and reads the intended site's port configuration without starting it.

```powershell
$python = '.\raspberry_pi_kiosk\venv\Scripts\python.exe'
& $python -B -m unittest discover -s ops -v
& $python -B -u integration/run.py
& $python -B -u integration/run.py --production
```

Use the [backend test procedure](PHASE_2.md), the [kiosk checks](PHASE_5.md) and the [browser review procedure](PHASE_7.md) for the remaining suites. In `frontend` run `npm ci`, `npm test`, `npm run lint` and `npm run build`.

| Local check | Observed result |
|---|---|
| Frontend | 8 tests passed. Lint and production build passed. Vite's login JavaScript estimate fell from 978.16 to 281.21 kB before compression and 299.11 to 92.79 kB gzipped, about 69% less compressed entry JavaScript. This measures the initial bundle only. Calendar and chart code load on demand. |
| FastAPI / MySQL | 24 tests passed against the isolated MySQL database. They include health behavior, redacted errors, route templates and password length. |
| Monitoring | 2 summary tests passed. Both Docker runs detected known database failures, 5xx and denied requests without printing synthetic private fields. |
| Kiosk | 43 tests passed locally. The optional ChromaDB test was skipped. See [Phase 6](PHASE_6.md) for the earlier separate vector check. |
| Browser | With the development HTTP stack, both roles signed in and out. HOD appointments, refreshed department charts and the directory loaded. The Proctor dashboard and individual academic report loaded. No console errors were observed. |
| HTTP and HTTPS deployments | Both stacks passed route refresh, gzip, cache controls, role checks, assigned student updates, optional migration, tasks, kiosk check-in, status, decision and scheduling tests. With MySQL stopped, liveness returned 200 and readiness 503. After service restart the saved records persisted and the old receipt expired. Both projects were removed. |

Browser compatibility metadata produced age warnings during the build. The pinned JWT library also emitted a Python datetime deprecation warning. Application model defaults now use an explicit UTC clock and retain the existing MySQL DATETIME representation.

## Phase 8 file map

| Files | Purpose |
|---|---|
| `docker-compose.yml`, `compose.production.yaml`, `.env.example`, `.gitignore` | Development defaults, health checks, HTTPS overlay, private configuration and key exclusions |
| `backend/Dockerfile`, `backend/.dockerignore`, `frontend/Dockerfile`, `frontend/.dockerignore` | Runtime user, image inputs, release startup and Nginx selection |
| `frontend/nginx.conf`, `frontend/nginx.production.conf`, `frontend/nginx.health.conf`, `frontend/nginx.site.inc` | HTTP and HTTPS listeners, proxy rules, headers, assets, health and gateway logs |
| `backend/main.py`, `backend/operations.py`, `backend/database.py`, `backend/auth.py`, `backend/models/models.py` | Production behavior, probes, event logging, connection limits, password handling and UTC defaults |
| `frontend/index.html`, `frontend/src/App.jsx`, `frontend/src/components/AuthForm.jsx`, `frontend/src/components/HODHome.jsx` | Staff title, route loading, retry behavior, local sign-in graphics and deferred HOD overview |
| `compose.test.yaml`, `backend/tests/test_operations.py`, `ops/summarize.py`, `ops/test_summarize.py` | Test mounts, regression coverage and log reporting |
| `integration/run.py`, `integration/loopback_tls.py`, `integration/production.yaml` | Disposable deployment verification, certificate generation, outage and log checks |
| `README.md`, `PHASE_2.md`, `PHASE_8.md`, `raspberry_pi_kiosk/.env.example`, `raspberry_pi_kiosk/README.md` | Entry points, operations, staff setup, deployment evidence and kiosk trust settings |
