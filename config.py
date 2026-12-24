import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

CONFIG_PATH = Path.home() / ".twinpilot" / "settings.json"


def resource_path(relative_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative_path


PROVIDER_PRESETS = {
    "Gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "gemini-3.8-flash",
    },
    "OpenAI": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "OpenRouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "google/gemini-2.5-flash",
    },
    "DeepSeek": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "Groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.2-90b-vision-preview",
    },
    "Ollama (Local)": {
        "base_url": "http://localhost:11434/v1",
        "model": "llava",
    },
    "LM Studio (Local)": {
        "base_url": "http://localhost:1234/v1",
        "model": "local-model",
    },
    "Custom OpenAI-Compatible": {
        "base_url": "http://localhost:8000/v1",
        "model": "default",
    },
}


@dataclass
class Settings:
    provider: str = "Gemini"
    api_key: str = ""
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    model: str = "gemini-3.8-flash"
    image_format: str = "WEBP"
    image_quality: int = 72
    max_width: int = 1280
    dry_run: bool = False
    max_steps: int = 12
    step_delay: float = 0.25
    hotkey: str = "ctrl+shift+space"
    voice_lang: str = "ar-SA"
    stt_provider: str = "google"  # google | groq | openai
    stt_api_key: str = ""
    auto_send_voice: bool = True
    virtual_cursor: bool = True
    temperature: float = 0.1


def load_settings() -> Settings:
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            valid = {k: v for k, v in data.items() if k in Settings.__dataclass_fields__}
            return Settings(**valid)
        except Exception:
            pass
    return Settings()


def save_settings(settings: Settings) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
