import threading
from typing import Callable, Optional

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None


class VoiceEngine:
    """Handles Google Speech Recognition (STT) and non-overlapping offline TTS."""

    def __init__(self):
        self._tts_lock = threading.Lock()
        self._is_speaking = False
        self._engine = None
        if pyttsx3 is not None:
            try:
                self._engine = pyttsx3.init()
                self._engine.setProperty("rate", 165)
            except Exception:
                self._engine = None

    @property
    def is_speaking(self) -> bool:
        return self._is_speaking

    def stop_speaking(self) -> None:
        """Stop any ongoing TTS playback safely."""
        if self._engine is not None and self._is_speaking:
            try:
                self._engine.stop()
            except Exception:
                pass
        self._is_speaking = False

    def speak(
        self, text: str, on_done: Optional[Callable[[], None]] = None
    ) -> None:
        """
        Speak text asynchronously without overlapping previous speech.
        Invokes optional on_done() callback when playback finishes.
        """
        if not text or self._engine is None:
            if on_done:
                on_done()
            return

        # Prevent overlapping speech responses
        self.stop_speaking()

        def _run():
            with self._tts_lock:
                self._is_speaking = True
                try:
                    self._engine.say(text)
                    self._engine.runAndWait()
                except Exception:
                    pass
                finally:
                    self._is_speaking = False
            if on_done:
                on_done()

        threading.Thread(target=_run, daemon=True).start()

    def listen_once(
        self,
        on_result: Callable[[Optional[str], Optional[str]], None],
        timeout: int = 5,
        phrase_time_limit: int = 8,
    ) -> None:
        """Record from microphone and transcribe using Google Speech Recognition."""
        if sr is None:
            on_result(None, "SpeechRecognition package is not installed.")
            return

        # Stop TTS before opening microphone so assistant doesn't hear itself
        self.stop_speaking()

        def _worker():
            recognizer = sr.Recognizer()
            try:
                with sr.Microphone() as source:
                    recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    audio = recognizer.listen(
                        source, timeout=timeout, phrase_time_limit=phrase_time_limit
                    )
                text = recognizer.recognize_google(audio)
                on_result(text, None)
            except sr.WaitTimeoutError:
                on_result(None, "No speech detected. Please try again.")
            except sr.UnknownValueError:
                on_result(None, "Could not understand audio. Please speak clearly.")
            except sr.RequestError as exc:
                on_result(None, f"Speech recognition service unavailable: {exc}")
            except Exception as exc:
                on_result(None, f"Microphone error: {exc}")

        threading.Thread(target=_worker, daemon=True).start()
