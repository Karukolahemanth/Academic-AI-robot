# Phase 3 · HOD dashboard

The [Phase 4 guide](PHASE_4.md) covers the shared academic report renderer and optional theory external marks added after this phase.

## Office workflow

The HOD assigned in `KIOSK_HOD_ID` manages this installation's visitors. Each HOD still has a separate task list, availability record and department roster. The kiosk publishes the configured HOD's availability only. The office can handle every visit, but linked student identifiers, names and roll numbers are returned only for its own department.

1. Publish **Available** or **Unavailable** in Overview. The message is public. When unavailable, the HOD can add a return estimate in IST or clear it. Saving Available clears the estimate. An expired estimate disappears from the API without switching the office to Available.
2. Check the bell for new requests. Selecting one opens the ticket. Marking requests seen acknowledges the displayed IDs and keeps their queue positions. The queue is ordered by check-in time, then ticket number. Dashboard data refreshes every 10 seconds and on window focus.
3. Choose an action and confirm it. **Approve now** reserves the next 30 minutes. **Schedule** reserves a future 30-minute interval. **Reject** declines a pending request. **Cancel visit** withdraws an open request or booking. **Complete** records a finished interaction, including a walk-in handled directly. Private notes remain in the office dashboard.
4. Use **Appointments** for the list and calendar. Unscheduled entries appear at arrival time for context and reserve no slot. A past start time does not prove that a meeting was missed. The HOD closes visits explicitly. Search closed tickets under **Visit History**.
5. Add tasks with an optional date and a priority. Upcoming, due-today and overdue labels use the date in India. Marking a task done clears its reminder. Reminders are displayed inside the dashboard.

### Meeting rules

| Current state | Available next states |
| --- | --- |
| Pending | Approved, Scheduled, Rejected, Cancelled, Completed |
| Scheduled | Scheduled at another time, Approved now, Cancelled, Completed |
| Approved | Cancelled, Completed |
| Rejected, Cancelled, Completed | Final |

All appointments use India Standard Time (UTC+05:30). The server checks both immediate and future meetings against other open reservations. Slots may touch at an endpoint. Closing a meeting releases the slot. A MySQL transaction locks the configured office account before checking the visit and competing slots. A conflicting decision returns HTTP 409. The UI submits the last observed state and time so stale edits can be detected.

## Visitor privacy

After check-in, the screen displays the ticket number, queue position if waiting, and current decision. A scheduled visitor also sees the meeting time in IST. The kiosk refreshes every five seconds while waiting, approved or scheduled. It stops on a final decision, reset, exit or inactivity timeout. The default inactivity timeout is 90 seconds. Polls do not count as activity.

The random receipt is kept in memory. The API expires it after 120 seconds without a lookup. The lookup returns only `visit_id`, `state`, `queue_position` and `scheduled_time`. The ticket number alone cannot retrieve a visit. There are no new stored contact details, outbound notifications or public student records. Existing OTP requirements still apply to check-in and academic results separately.

## Academic reporting

**Student Records → Analytics** displays total roster size, mean CGPA and attendance, CGPA by year, a CGPA distribution and the student count behind each average. Each student contributes at most one value per metric.

- CGPA comes from the highest recorded semester, breaking ties by newest row ID. Subject marks are never substituted for CGPA.
- Attendance uses the highest semester, then newest creation timestamp and row ID. The month label is descriptive. Where imports arrive out of order, check the history in the report.
- Zero is a recorded value. Missing values and percentages outside 0–100 or GPAs outside 0–10 are excluded from the corresponding mean. The report displays a dash for missing academic values.

Use **Student Directory** to filter by year, section, name or roll number. Select a student to see the profile, SGPA and CGPA trend, semester credits, subject results, midterms, lab marks, attendance and activities. **Print / PDF** opens the browser print flow. The print layout omits personal and family contact details. Treat the resulting academic report as confidential. The existing subject table has no separate theory external mark, so the report includes recorded lab external marks and does not derive a theory mark.

## Deployment and compatibility

Follow [staff and office setup](PHASE_2.md). Update the API, frontend and kiosk together. This phase adds no tables, columns, packages or environment variables.

- Existing MySQL `DATETIME` values are read as UTC, consistent with the application's UTC defaults. Review older manually entered schedules and return estimates before rollout if their source used local wall time. No historical data was rewritten.
- Keep one API worker for the existing in-memory OTP and receipt storage. Restarting the worker ends live receipts. Visit records remain in MySQL. Existing office ownership is installation-wide.
- Existing clients should use the returned `state` to distinguish decisions. For compatibility with the existing MySQL enum, Approved uses `action_taken=Scheduled` and `status=Approved`, and Rejected uses `action_taken=Cancelled` and `status=Rejected`.
- `GET /api/visit_logs/?scope=active` lists open visits. The default response includes all visits. `PUT /api/visit_logs/acknowledge-new` requires a `visit_ids` array of 1–1000 IDs. The existing status update route accepts `action_taken`, optional notes, the meeting time for scheduling and optional `expected_state` and `expected_scheduled_time`. Supply explicit offsets on timestamps. Sending null notes clears them.
- `POST /api/bot/log-visit` returns a temporary receipt. Send it only in the JSON body of `POST /api/bot/visit-status` as `receipt`. Keep it out of URLs and logs. After expiry, contact the office with the ticket number.

## Verification

| Check | Result |
| --- | --- |
| Disposable MySQL 8 and FastAPI test suite | 14 passed, including two simultaneous requests for one slot, adjacent bookings, stale edits, department boundaries and receipt expiry |
| Offline kiosk suite | 17 passed, including retry, terminal decisions, receipt cleanup and IST formatting |
| Frontend unit tests | 4 passed for time conversion, queue order, reminders and academic calculations |
| ESLint, production Vite build and Compose configuration | Passed |
| Local browser preview | Verified test HOD login, approval, scheduling, calendar entries, availability, task completion, visit history, analytics, directory, report contents and narrow-screen navigation |

The preview used an isolated office and synthetic records with a temporary loopback API address. The preview containers and temporary database were removed. No production database or physical Pi was used. Browser printing, hardware touch controls and live SMS, audio and Gemini calls still need on-device checks. Build output warned about a large JavaScript bundle and outdated browser data. The backend reported UTC deprecation warnings. The Windows kiosk environment reported the legacy Gemini SDK and a font fallback.

To repeat the backend run, use the disposable Compose project in [Phase 2](PHASE_2.md). In `frontend`, run `npm ci`, `npm test`, `npm run lint` and `npm run build`. In the kiosk virtual environment, run `python -m unittest discover -s tests -v` from `raspberry_pi_kiosk`. Keep real service keys out of offline tests. For a hardware check, submit a test visit, change it from waiting to scheduled in the HOD dashboard, confirm the time on the active ticket, then exit and check that the next visitor sees an empty form.

## Changed files

| Area | Files and purpose |
| --- | --- |
| `backend/routers/` | `office.py` centralizes time, queue and state handling. `visit_logs.py` handles decisions, history and scoped student links. `bot.py` issues and looks up receipts. `hod.py` manages availability. `hod_students.py` supplies the roster and report. `todo.py` validates tasks. |
| `frontend/src/` | `office.js` handles dates and analytics. `visits.js` shares visit updates and decisions. `index.css` adds report print styles. |
| `frontend/src/components/` | `DashboardLayout.jsx`, `HODAppointments.jsx`, `Appointments.jsx` and `HODHistory.jsx` connect navigation, notifications, decisions, calendar and history. `HODAvailabilityEditor.jsx` and `HODToDoList.jsx` implement availability and reminders. `HODStudents.jsx` and `HODStudentReport.jsx` display records and render the report. |
| `raspberry_pi_kiosk/` | `api_client.py` and `ui/checkin_screen.py` implement ticket updates. `ui/theme.py`, `ui/hod_screen.py` and `ui/home_screen.py` display office times. |
| Tests and documentation | `backend/tests/test_hod.py`, `frontend/package.json`, `frontend/tests/office.test.js`, `raspberry_pi_kiosk/tests/test_receipt.py`, `README.md`, `raspberry_pi_kiosk/README.md` and this guide. |
