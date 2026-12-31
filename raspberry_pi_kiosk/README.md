# 🤖 AcademicFlow AI – Multi-Turn Smart Campus Kiosk

Touchscreen Kiosk application for **Raspberry Pi 4** (`1024×600`) and Windows/Linux desktop testing, connecting to the AcademicFlow-AI FastAPI backend.

## Assistant setup

The kiosk retrieves public guidance locally and shows the source alongside the answer. A follow-up such as “Which floor?” can refer to the last service discussed by voice or text. General chat has no tools for reading student records, requesting verification codes or creating appointments.

- Use Python 3.11 or 3.12 for the pinned kiosk dependencies. Existing installations should update the virtual environment with `python -m pip install -r requirements.txt`. The Gemini integration now imports `google.genai`.
- Set `GEMINI_API_KEY` only on the kiosk that needs Gemini. The default model is `gemini-3.5-flash-lite`. Existing `GEMINI_MODEL` overrides remain in effect. Without a key, the guide, live office lookup and private API workflows still work.
- Only `knowledge_base/department_faq.txt` is published by default. To add a reviewed public file, list its exact filename in `KIOSK_PUBLIC_FILES` with comma separators and restart the kiosk. Keep student files, rosters and credentials outside this directory.
- `KIOSK_VECTOR_SEARCH=true` enables optional local ChromaDB search. The first search may need to download the embedding model. Use `false` for local keyword matching without embedding downloads. Either mode can use Gemini for passage selection when configured.
- See the [Phase 6 guide](../PHASE_6.md) for privacy, response behavior, indexing and verification.

## Using the touchscreen

Tap an entry to open the built-in keyboard. **Done** applies the edit and **Cancel** discards it. The phone and verification fields use masked number pads. A physical keyboard also works. The display target is 1024×600 with a minimum of 800×480. Use **Up** and **Down** for longer conversations and result cards.

Ask about HOD availability, or tap **Visitor check-in** to start a meeting request. Only the review screen submits a visit. You can stop listening or playback, turn off **Read aloud**, or enable **Auto-listen** for follow-up questions. Online recognition sends public speech to a third party. Keep `AUTO_LISTEN_AFTER_SPEAK=false` for tap-to-talk by default.

After `KIOSK_IDLE_TIMEOUT` seconds of inactivity (90 by default) the kiosk clears the session. Tap the countdown to continue. Live status polling does not extend the session.

## Private entry and check-in

Use [the staff and office configuration guide](../PHASE_2.md) before connecting this kiosk. Only the backend receives SMS provider credentials. Set the kiosk's `API_BASE_URL` to the correct backend and use a protected connection for personal information.

For the [production deployment](../PHASE_8.md), use the full HTTPS origin such as `API_BASE_URL=https://office.example.org`. Omit `/api` and the development port. For a private campus CA, set `REQUESTS_CA_BUNDLE` to a trusted PEM bundle that includes the campus CA and any public roots needed by other Requests clients. Keep the server private key on the server. Verify `/health/ready` from the Pi before testing with visitors.

- In the assistant, choose **Private results**. Common requests for individual results open the same panel. Enter the roll number, registered mobile and code on screen. The panel calls the API directly with purpose `records`. Gemini receives no verification tools or academic payload. Private results are silent. Done, Home, Back and idle timeout clear the visitor's session.
- General voice recognition uses an external speech service, and public chat can use Gemini. Never speak or type identifiers or codes in general chat. Automatic handling of common patterns cannot identify every form of private text.
- Parent and Student check-in use purpose `checkin` on both OTP operations. Verification returns a single-use `verification_token` bound to the student, mobile and role. The wizard passes it with the visit details. It cannot be used to view marks.
- Successful check-in returns a ticket number and a temporary receipt. The confirmation screen sends the receipt in the body of `POST /api/bot/visit-status` every five seconds. Visitors see their own queue position, decision and appointment start in India Standard Time. The voice prompt reads only the ticket number.
- Home, a new check-in and the idle timeout clear the receipt. Polling does not count as visitor activity. After 120 seconds without a successful lookup or after an API restart, ask the office about the ticket. No text message or email follows departure. See the [HOD dashboard guide](../PHASE_3.md).
- A code lasts five minutes and permits five failed entries. Send code becomes available again after 30 seconds. The server allows three SMS requests per number in five minutes. A check-in grant lasts five minutes after verification. A service restart invalidates pending verifications. A missing SMS provider leaves verification unavailable.

## Run on Windows
```powershell
cd raspberry_pi_kiosk
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
python kiosk_ui.py
```

## Run on Raspberry Pi 4
```bash
sudo apt update
sudo apt install -y python3-tk python3-venv python3-dev portaudio19-dev espeak-ng flac
cd raspberry_pi_kiosk
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install PyAudio  # needed for microphone input inside this virtual environment
test -f .env || cp .env.example .env
# Set API_BASE_URL, GEMINI_API_KEY and KIOSK_FULLSCREEN=true in .env
python kiosk_ui.py
```

For microphone input on Windows, also install PyAudio inside the virtual environment. See the [Phase 5 report](../PHASE_5.md) for verification details and the physical Pi checklist.

## Run Automated Tests

From this directory in PowerShell, run the following with a working Tk display. Omit `KIOSK_TEST_DISPLAY` for the headless suite. The Gemini SDK test uses an in-memory response. The ChromaDB test uses deterministic test embeddings and skips when the package is absent.

```powershell
$env:KIOSK_TEST_DISPLAY = '1'
$env:KIOSK_FULLSCREEN = 'false'
$env:GEMINI_API_KEY = 'your_gemini_api_key_here'
$env:ANONYMIZED_TELEMETRY = 'False'
$env:KIOSK_VECTOR_SEARCH = 'false'
.\venv\Scripts\python.exe -B -m unittest discover -s tests -v
```
