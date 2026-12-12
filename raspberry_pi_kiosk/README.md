# 🤖 Raspberry Pi Kiosk AI (`raspberry_pi_kiosk`)

Touchscreen Kiosk application for **Raspberry Pi 4** (and Windows/Linux desktop testing) that connects to the AcademicFlow-AI FastAPI backend.

## Features
- **Live HOD Availability Banner:** Polls `GET /api/bot/status` every 10 seconds.
- **AI Voice & Chat Assistant:** Uses **Google Gemini API** + **ChromaDB (RAG)** over `knowledge_base/` to answer routine academic/office questions and route visitors.
- **Voice Interaction:** Uses **Google Speech Recognition** (`SpeechRecognition`) for microphone input and `pyttsx3` for spoken responses.
- **Touchscreen Visitor Check-In:** Submits visitor details (`Role`, `Name`, `Contact`, `Student Roll No.`, `Purpose`) to `POST /api/bot/log-visit`.

## Setup

### 1. Install Dependencies
On **Raspberry Pi OS (Debian/Bookworm)**:
```bash
sudo apt update
sudo apt install -y python3-tk python3-pyaudio portaudio19-dev espeak-ng flac
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

On **Windows (for local testing)**:
```powershell
cd raspberry_pi_kiosk
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
```
Edit `.env`:
- `API_BASE_URL=http://<SERVER_LAN_IP>:5000` (use `http://localhost:5000` when testing on the same PC)
- `GEMINI_API_KEY=<your-gemini-api-key>`
- `KIOSK_FULLSCREEN=true` (recommended on the Raspberry Pi touchscreen)

### 3. Run the Kiosk UI
```bash
python kiosk_ui.py
```
