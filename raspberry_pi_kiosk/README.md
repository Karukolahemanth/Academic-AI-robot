# 🤖 AcademicFlow AI – Multi-Turn Smart Campus Kiosk

Touchscreen Kiosk application for **Raspberry Pi 4** (`1024×600`) and Windows/Linux desktop testing, connecting to the AcademicFlow-AI FastAPI backend.

## Key Features
- **Multi-Turn Conversation Memory (`session_manager.py`):** Isolated visitor sessions with bounded sliding-window history, pronoun resolution, and `New Conversation` / `Clear Chat` / idle-timeout isolation.
- **Incremental RAG Engine (`rag_engine.py`):** Context-aware ChromaDB retrieval over `knowledge_base/` with SHA-256 manifest change detection (re-indexes only when files change) + Google Gemini function calling.
- **Voice & Text Interaction (`voice_engine.py`):** Google Speech Recognition (STT) + non-overlapping `pyttsx3` TTS, shared session history, and optional `Auto-Listen` mode.
- **Role-Aware OTP Verification:** Parent & Student check-ins and AI student record queries verify OTP against registered mobile numbers (`POST /api/bot/request-otp`, `POST /api/bot/verify-otp`).

## Run on Windows
```powershell
cd raspberry_pi_kiosk
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python kiosk_ui.py
```

## Run on Raspberry Pi 4
```bash
sudo apt update
sudo apt install -y python3-tk python3-pyaudio portaudio19-dev espeak-ng flac
cd raspberry_pi_kiosk
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env: set API_BASE_URL=http://<BACKEND_LAN_IP>:5000, GEMINI_API_KEY, KIOSK_FULLSCREEN=true
python kiosk_ui.py
```

## Run Automated Tests
```powershell
.\venv\Scripts\python.exe -m unittest tests\test_kiosk_ai.py -v
```
