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


class _CaptureCancelled(Exception):
    pass


class _CancellableStream:
    """Stop capture at the next audio buffer, including during noise calibration."""
    def __init__(self, stream, cancelled):
        self.stream, self.cancelled = stream, cancelled

    def read(self, *args, **kwargs):
        if self.cancelled.is_set():
            raise _CaptureCancelled()
        return self.stream.read(*args, **kwargs)


class VoiceEngine:
    """One microphone capture at a time. No callback can restart a cancelled turn."""

    def __init__(self):
        self._tts_lock = threading.Lock()
        self._mic_lock = threading.Lock()
        self._capture = None
        self._utterance = None
        self._engine = None
        if pyttsx3 is not None:
            try:
                self._engine = pyttsx3.init()
                self._engine.setProperty("rate", 165)
            except Exception:
                self._engine = None

    @property
    def is_speaking(self) -> bool:
        return self._utterance is not None

    @property
    def can_speak(self):
        return self._engine is not None

    def stop_speaking(self):
        active, self._utterance = self._utterance, None
        if active is not None and self._engine is not None:
            try:
                self._engine.stop()
            except Exception:
                pass

    def cancel(self):
        if self._capture is not None:
            self._capture.set()
        self.stop_speaking()

    def speak(self, text: str, on_done: Optional[Callable[[], None]] = None):
        self.cancel()
        if not text or not self.can_speak:
            if on_done:
                on_done()
            return
        turn = self._utterance = object()

        def run():
            with self._tts_lock:
                if turn is not self._utterance:
                    return
                try:
                    self._engine.say(text)
                    self._engine.runAndWait()
                except Exception:
                    self._engine = None
                if turn is not self._utterance:
                    return
                self._utterance = None
            if on_done:
                on_done()

        threading.Thread(target=run, daemon=True).start()

    def listen_once(self, on_result: Callable[[Optional[str], Optional[str]], None],
                    timeout: int = 5, phrase_time_limit: int = 8):
        self.cancel()
        if sr is None:
            on_result(None, "Voice input is unavailable. Please use the keyboard.")
            return
        if not self._mic_lock.acquire(blocking=False):
            on_result(None, "The microphone is closing. Tap Speak again in a moment.")
            return
        cancelled = self._capture = threading.Event()

        def worker():
            text, error = None, None
            try:
                recognizer = sr.Recognizer()
                recognizer.operation_timeout = 8
                with sr.Microphone() as source:
                    stream = source.stream
                    source.stream = _CancellableStream(stream, cancelled)
                    try:
                        recognizer.adjust_for_ambient_noise(source, duration=0.5)
                        audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
                    finally:
                        source.stream = stream
                if not cancelled.is_set():
                    text = recognizer.recognize_google(audio)
            except _CaptureCancelled:
                return
            except sr.WaitTimeoutError:
                error = "No speech detected. Tap Speak to try again."
            except sr.UnknownValueError:
                error = "I couldn't hear that clearly. Try again or type your question."
            except sr.RequestError:
                error = "Voice recognition is unavailable. Please type your question."
            except Exception:
                error = "Microphone unavailable. Please use the keyboard."
            finally:
                self._mic_lock.release()
            if not cancelled.is_set():
                on_result(text, error)

        threading.Thread(target=worker, daemon=True).start()
