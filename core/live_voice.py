import io
import threading
import requests
import speech_recognition as sr
from PyQt6.QtCore import QThread, pyqtSignal
from config import Settings


class LiveVoiceLoop(QThread):
    """استماع مباشر فائق السرعة يشبه المحادثة مع شخص (مع Groq/OpenAI Whisper أو Google STT)."""

    transcript_ready = pyqtSignal(str)
    status_signal = pyqtSignal(str, str)
    stopped_signal = pyqtSignal()

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.stop_event = threading.Event()

    def stop(self) -> None:
        self.stop_event.set()

    def _transcribe_whisper(self, wav_bytes: bytes, endpoint: str, api_key: str, model: str) -> str:
        lang = self.settings.voice_lang.split("-")[0]
        headers = {"Authorization": f"Bearer {api_key}"}
        files = {"file": ("audio.wav", io.BytesIO(wav_bytes), "audio/wav")}
        data = {"model": model, "language": lang, "response_format": "json"}
        resp = requests.post(endpoint, headers=headers, files=files, data=data, timeout=12)
        resp.raise_for_status()
        return resp.json().get("text", "").strip()

    def _recognize(self, recognizer: sr.Recognizer, audio: sr.AudioData) -> str:
        stt = self.settings.stt_provider
        key = self.settings.stt_api_key.strip() or self.settings.api_key.strip()

        if stt == "groq" and key:
            return self._transcribe_whisper(
                audio.get_wav_data(),
                "https://api.groq.com/openai/v1/audio/transcriptions",
                key,
                "whisper-large-v3-turbo",
            )
        if stt == "openai" and key:
            return self._transcribe_whisper(
                audio.get_wav_data(),
                "https://api.openai.com/v1/audio/transcriptions",
                key,
                "whisper-1",
            )
        return recognizer.recognize_google(audio, language=self.settings.voice_lang).strip()

    def run(self) -> None:
        recognizer = sr.Recognizer()
        recognizer.pause_threshold = 0.65       # استجابة سريعة جداً بعد توقف الكلام
        recognizer.non_speaking_duration = 0.4
        recognizer.dynamic_energy_threshold = True

        try:
            with sr.Microphone() as source:
                self.status_signal.emit("جاري معايرة الميكروفون...", "busy")
                recognizer.adjust_for_ambient_noise(source, duration=0.45)

                while not self.stop_event.is_set():
                    self.status_signal.emit("أسمعك الآن... تحدث مباشرة", "busy")
                    try:
                        audio = recognizer.listen(source, timeout=1.5, phrase_time_limit=12)
                    except sr.WaitTimeoutError:
                        continue

                    if self.stop_event.is_set():
                        break

                    self.status_signal.emit("فهم سريع للصوت...", "busy")
                    try:
                        text = self._recognize(recognizer, audio)
                        if text:
                            self.transcript_ready.emit(text)
                    except sr.UnknownValueError:
                        continue
                    except Exception as exc:
                        self.status_signal.emit(f"خطأ صوت: {exc}", "err")
        except OSError:
            self.status_signal.emit("لا يوجد ميكروفون متاح أو PyAudio غير مثبت.", "err")
        finally:
            self.stopped_signal.emit()
