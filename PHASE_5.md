# Phase 5 · Raspberry Pi visitor kiosk

The implementation and Windows widget tests are complete. A physical Raspberry Pi and live service checks are still pending. This phase keeps the CustomTkinter kiosk, FastAPI routes, MySQL tables, configured HOD office and separate check-in and records verification purposes. It adds no student web dashboard, staff access from the kiosk or schema migration.

## Visitor experience

- The home screen offers check-in, the assistant, HOD availability and the department guide. The HOD page and assistant can open check-in directly. Visitors can enter text on screen or use a physical keyboard. The keyboard supports Latin letters, digits and common punctuation.
- Parent and Student visits require a roll number and a code sent to the registered mobile. Faculty, Alumni and Guest proceed to review without requesting an academic code. The review shows the latest office availability, a shortened preview of long text and the last four phone digits. Back allows editing before submission. Changing verified details requires verification again.
- A meeting request opens the form. Only an explicit submission creates the visit. A connection failure after submission may leave the outcome unknown. The kiosk directs the visitor to ask the office before retrying. The server still determines the queue and meeting decisions.
- The kiosk clears the form after successful submission and keeps the active ticket and receipt in memory. Time displays use India Standard Time. The confirmation screen checks for decisions every five seconds. A new visit, Home or idle expiry ends the display. Polling never extends a visitor session.
- By default a visitor has 90 seconds of inactivity before the kiosk clears the session. The last 15 seconds show a countdown with a continue button. The configured timeout also applies while a keyboard or private result is visible. It can end the session before a five-minute code expires.

## Assistant and privacy

The assistant handles explicit office availability questions using the kiosk's latest ten-second status poll. If the office is offline it says so. Common requests for individual marks and attendance, roll numbers, phone numbers and codes open private entry. A slow public assistant turn releases the controls after 25 seconds and starts fresh conversation memory. Late completions cannot populate a new session.

**Private results** starts a separate on-screen flow. The visitor enters the roll, mobile and code. Only the backend verifies the code. The results card displays the existing academic fields and excludes private staff observations. The microphone, playback and general chat are disabled while viewing private details. The kiosk does not pass that panel's fields or results to Gemini or speech synthesis. End private session, Back, Home and inactivity clear the panel.

Public voice recognition uses an online service. Stop cancels capture at the next audio buffer and discards any late recognition response. It cannot recall audio already submitted to the service. Visitors should keep personal details out of public speech and chat. Pattern matching cannot identify every possible identifier.

The shared verification controls mask phone and code entry, display remaining code lifetime and wait 30 seconds before offering resend. The backend enforces expiry, attempt limits and SMS request limits. Only a check-in grant can be submitted with a registered visitor's request. See the [access guide](PHASE_2.md) and [HOD decision rules](PHASE_3.md).

## Files changed

| Files | Change |
| --- | --- |
| `raspberry_pi_kiosk/kiosk_ui.py` | Screen changes, keyboard lifetime, idle warning, clock and office polling |
| `raspberry_pi_kiosk/ui/home_screen.py`, `ui/dept_screen.py`, `ui/hod_screen.py`, `ui/theme.py` | Touch controls, department guidance, office time and status |
| `raspberry_pi_kiosk/ui/touch.py`, `ui/verification.py` | Shared touch editor, number pads, validation and code timers |
| `raspberry_pi_kiosk/ui/checkin_screen.py`, `ui/ai_screen.py` | Five visitor roles, review and confirmation, assistant controls and private results |
| `raspberry_pi_kiosk/voice_engine.py`, `rag_engine.py`, `session_manager.py` | Cancellable audio, local intent handling and session cleanup |
| `raspberry_pi_kiosk/api_client.py` | Consistent HTTP handling and visitor-safe failure messages |
| `backend/routers/bot.py` | Read verified academic collections separately to avoid multiplying rows in a five-way join. Use the staff view's attendance ordering and numeric bounds. A recorded zero remains zero. |
| `compose.test.yaml`, `backend/tests/test_access.py` | Mount the kiosk API client read-only for an isolated FastAPI and MySQL workflow test |
| `raspberry_pi_kiosk/tests/test_display.py`, `tests/test_kiosk_controls.py`, `tests/test_private_flow.py` | Tk layout, input, speech, timeout, privacy and validation tests |
| `README.md`, `raspberry_pi_kiosk/README.md`, `PHASE_5.md` | Setup, usage and verification |

## Verification

| Environment | Result |
| --- | --- |
| Windows, Python 3.14.2, project-pinned CustomTkinter 5.2.2 installed in a temporary directory | 33 tests passed |
| Windows, same suite with the local CustomTkinter 6.0.0 | 33 tests passed |
| Docker, Python 3.12, FastAPI and disposable MySQL 8 | 20 tests passed |

Five of the 33 kiosk tests require a Tk display. They exercise actual widgets with synthetic touch events and button commands. The harness disables Windows DPI enlargement, asserts 800×480 and 1024×600 window sizes, checks control bounds and exercises the keyboard, review, ticket, voice controls, private entry and idle cleanup. The two runs cover the same cases. See [kiosk setup and test commands](raspberry_pi_kiosk/README.md).

The backend suite used the [isolated test procedure](PHASE_2.md) with an existing backend image, current source and temporary storage. The kiosk API client used FastAPI TestClient as its transport. The new test retrieved a verified record, preserved 0% attendance from the latest semester, submitted a verified visit and read the office decision without staff notes. The run used synthetic fixtures and simulated SMS delivery. The test containers and their network were removed. No live records were changed.

The installed Gemini client reports a deprecation warning. Backend dependencies also report UTC deprecations. These checks do not establish live Gemini or ChromaDB quality, SMS delivery, LAN connectivity or hardware readiness.

## Physical acceptance checklist

1. Start the kiosk in fullscreen on a Raspberry Pi 4 using the [setup guide](raspberry_pi_kiosk/README.md). Check the display orientation, touch calibration, fonts, keyboard, scroll buttons and edge targets.
2. Connect to the intended test office over a protected connection. Confirm both the HOD availability screen and the review page reflect office changes, then disconnect and reconnect the network.
3. With an approved test number and test student, exercise both OTP purposes, an incorrect code, resend and expiry. Confirm a private result stays silent and disappears after exit and after inactivity.
4. Submit a test visit once, confirm its queue position on the HOD dashboard, and check immediate, scheduled and cancelled decisions on the active kiosk ticket.
5. Test a public voice question and follow-up in room noise. Stop recording, interrupt playback, unplug the microphone and confirm text entry still works. Check that the next visitor sees a clean screen.
