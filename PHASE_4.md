# Phase 4 · Proctor dashboard

## Using the dashboard

- **Dashboard** shows the signed-in Proctor's assignments, average attendance, SGPA and CGPA. Each average shows how many students contributed. The grade chart counts students in four bands. Select a follow-up to open that student's record.
- **My Students** supports search by name, roll number or department. Combine year, section and follow-up filters, or show records with missing metrics. Sort by roll number, name or lowest result. Tasks are private to the signed-in Proctor.
- **Academic record** shows semester credits, SGPA and CGPA, subject codes, internal and external marks, grade points, midterms, lab examinations, attendance and activities. A dash means unavailable. The semester filter covers results and attendance. Activities span all semesters because the activity table has no semester field.
- **Contacts** displays the current profile. Editing sends only fields that changed. Clearing a field sends null. Student and parent mobile numbers affect OTP delivery, so confirm changes with the family. Ambiguous duplicate contact rows require reconciliation.
- **Observations** lets the assigned Proctor append private notes of up to 2,000 characters after the optional migration. Notes stay with the author and student. A new Proctor cannot read the previous Proctor's notes and a former Proctor cannot access a transferred student. HOD reports, the kiosk and print layouts omit notes.
- **Reports** opens a searchable roster. Select a student, choose the semester and use **Print / PDF**. The button refreshes the assigned record before opening the browser print dialog. Printed reports include academic results, identity, class and activities. They exclude family details, phone numbers, addresses and observations. Handle the resulting file as a confidential student record.

## Follow-up and data rules

| Metric | Follow-up threshold | Source |
| --- | --- | --- |
| Attendance | Below 75% | Highest semester, then newest creation timestamp and row ID |
| SGPA | Below 6 | Highest semester summary, breaking ties by highest row ID |
| CGPA | Below 6 | Same semester summary as SGPA |

A student meeting any rule appears once with all relevant reasons. Values exactly at the thresholds do not trigger follow-up. A recorded zero is valid. Missing or out-of-range GPAs and attendance are excluded independently. No marks are converted into GPA, and a low subject score does not establish a backlog.

Some older import scripts substitute zero when a PDF grade cannot be parsed. A stored zero has no provenance marker. Check questionable records against their source before making an academic decision. The dashboard reads existing records and does not rewrite imports.

## Optional MySQL extension

The dashboard works on the existing schema. Before the migration, the subject external column displays a dash and the Observations tab explains how to enable storage. The application never applies this migration automatically.

1. Back up the intended MySQL 8 database and test on a restored copy. Confirm the core tables already exist and the migration account can alter the subject table and create tables with foreign keys.
2. Select that database in a MySQL client and execute [004_proctor.sql](backend/migrations/004_proctor.sql) as one script in the same session. From a MySQL command-line session opened at the repository root, use the command below.

```sql
SOURCE backend/migrations/004_proctor.sql
```

3. Verify that `students_academic_scores.external_marks` exists as nullable `DECIMAL(8,2)` and that `student_proctor_observations` exists. The script checks for an existing column and uses `CREATE TABLE IF NOT EXISTS`. Review any pre-existing custom definitions for compatibility. MySQL DDL may commit changes separately.
4. Import only verified theory external marks through the institution's authorized data process, matching the correct student, subject, year and semester record. Existing rows start with null. Proctors can review marks. The profile update API does not accept grade changes.
5. Deploy the frontend and backend together. Refresh the profile to see the new fields. The optional structures are separate from SQLAlchemy startup table creation. No new package or environment variable is required.

To revert the application, restore the previous application version while retaining the added structures. Preserve any new marks and observations before contemplating a schema rollback. The migration was exercised only on disposable MySQL.

## Access and implementation

The existing API routes continue to use the server's Proctor identity. Roster queries filter by assignment in SQL. Individual reads and writes validate the selected student, and writes take a row lock. A student outside the caller's assignments returns HTTP 404. The update schema rejects ownership and grade fields. Task updates are scoped by owner.

The default student list retains the historical subject and attendance arrays. The new directory requests `summary_only=true` to skip loading them. Academic history comes from the existing individual student endpoint. The HOD endpoint uses shared academic formatting after its separate department check. HODs can review imported theory external marks within their department. Private observations are fetched only by the Proctor endpoint.

### Files changed

| Files | Purpose |
| --- | --- |
| `backend/routers/proctor.py`, `backend/routers/academics.py`, `backend/routers/hod_students.py` | Scoped roster, shared recorded results, follow-up rules, task validation, contacts and private notes |
| `backend/migrations/004_proctor.sql`, `compose.test.yaml`, `backend/tests/test_proctor.py` | Optional schema extension and isolated regression tests |
| `frontend/src/App.jsx`, `frontend/src/components/ProctorLayout.jsx` | Protected Reports route and compact navigation |
| `frontend/src/components/ProctorDashboard.jsx`, `ProctorStudents.jsx`, `ProctorRoster.jsx`, `ProctorStudent.jsx` | Summary, distribution, follow-up list, filters, tasks and individual views |
| `frontend/src/components/AcademicReport.jsx`, `HODStudents.jsx`, `frontend/src/index.css` | Shared academic tables and print layout. The Phase 3 renderer was renamed from `HODStudentReport.jsx`. |
| `frontend/src/proctor.js`, `frontend/src/useProctorData.js`, `frontend/package.json`, `frontend/tests/proctor.test.js` | Formatting, filtering, report selection, authenticated reads and tests |
| `README.md`, `PHASE_3.md`, `PHASE_4.md` | Workflow, migration and verification guidance |

## Verification

| Check | Result |
| --- | --- |
| FastAPI with disposable MySQL 8 | 19 passed, including independent threshold checks, equality at cutoffs, missing and zero values, staff boundaries, transfer, task ownership and running the optional migration twice |
| Frontend unit tests | 8 passed, including filters, sorting, grade bands, semester selection, report privacy and contact changes |
| Offline kiosk regression suite | 17 passed |
| ESLint, production Vite build and Docker Compose configuration | Passed |
| Browser checks in a separate test installation | Verified Proctor login, assigned counts, follow-up filtering, grades, external marks, attendance, a contact edit, observation persistence, task completion, Reports, empty data and mobile navigation |

The preview used synthetic records and isolated loopback ports. The print stylesheet was also previewed at A4 width by enabling its rules for that screen width in the temporary build only. The result showed one selected semester without private notes or contacts. No physical printout or PDF pagination was tested. The test database and containers were removed. No live schema or student data was modified.

To repeat the tests, use the [disposable backend test procedure](PHASE_2.md). In `frontend` run `npm ci`, `npm test`, `npm run lint` and `npm run build`. From the kiosk virtual environment run `python -m unittest discover -s tests -v` under `raspberry_pi_kiosk` with live provider keys disabled.

Vite reported a large JavaScript bundle and outdated browser data. The backend reported existing UTC deprecations. The Windows kiosk tests reported the existing legacy Gemini SDK warning and a font fallback. The offline suite does not verify physical hardware or live services.
