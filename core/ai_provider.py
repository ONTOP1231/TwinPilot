import json
import re
from typing import Any, Dict, List
import requests
from config import Settings
from core.screen_capture import ScreenShotData

SYSTEM_PROMPT = """أنت TwinPilot، وكيل تحكم ذكي فائق السرعة لنظام Windows 10/11.
تستقبل لقطة شاشة وأمر المستخدم، وتُرجع JSON فقط بدون أي نص إضافي.
الإحداثيات مطبعة من 0 إلى 1000 (x=0 يسار، x=1000 يمين، y=0 أعلى، y=1000 أسفل).

الأوامر داخل "actions":
- {"type": "move", "x": 500, "y": 500}
- {"type": "click", "x": 500, "y": 500, "button": "left"}
- {"type": "double_click", "x": 500, "y": 500}
- {"type": "drag", "x1": 100, "y1": 100, "x2": 400, "y2": 400, "duration": 0.35}
- {"type": "scroll", "amount": -500, "x": 500, "y": 500}
- {"type": "type", "text": "نص عربي أو إنجليزي", "press_enter": false}
- {"type": "hotkey", "keys": ["ctrl", "c"]}
- {"type": "press", "key": "enter"}
- {"type": "open_app", "target": "notepad"}
- {"type": "wait", "seconds": 0.4}
- {"type": "done", "message": "تم"}

صيغة الرد الإلزامية:
{"thought": "تحليل مختصر", "actions": [...], "done": false}
"""


def _extract_json(raw_text: str) -> Dict[str, Any]:
    text = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fenced:
        text = fenced.group(1)
    else:
        s, e = text.find("{"), text.rfind("}")
        if s != -1 and e > s:
            text = text[s : e + 1]
    data = json.loads(text)
    data.setdefault("thought", "")
    data.setdefault("actions", [])
    data.setdefault("done", False)
    return data


def fetch_available_models(provider: str, base_url: str, api_key: str) -> List[str]:
    base = base_url.rstrip("/")
    if provider == "Gemini":
        if not api_key.strip():
            raise ValueError("أدخل API Key أولاً لجلب نماذج Gemini.")
        resp = requests.get(f"{base}/models?key={api_key.strip()}", timeout=15)
        resp.raise_for_status()
        models = []
        for item in resp.json().get("models", []):
            if "generateContent" in item.get("supportedGenerationMethods", []):
                models.append(item.get("name", "").replace("models/", ""))
        return sorted(set(filter(None, models)))

    url = base[:-len("/chat/completions")] if base.endswith("/chat/completions") else base
    headers = {"Authorization": f"Bearer {api_key.strip()}"} if api_key.strip() else {}
    resp = requests.get(f"{url}/models", headers=headers, timeout=15)
    resp.raise_for_status()
    return sorted({m["id"] for m in resp.json().get("data", []) if isinstance(m, dict) and m.get("id")})


class UniversalAIProvider:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.session = requests.Session()

    def plan_actions(self, user_goal: str, shot: ScreenShotData, history: List[str], step: int) -> Dict[str, Any]:
        hist = "\n".join(history[-6:]) if history else "لا توجد خطوات سابقة."
        prompt = (
            f"الطلب: {user_goal}\n"
            f"الخطوة: {step} | الشاشة: {shot.screen_width}x{shot.screen_height}\n"
            f"السجل:\n{hist}\nأعد JSON فقط."
        )
        raw = self._call_gemini(prompt, shot) if self.settings.provider == "Gemini" else self._call_openai(prompt, shot)
        return _extract_json(raw)

    def _call_gemini(self, prompt: str, shot: ScreenShotData) -> str:
        if not self.settings.api_key.strip():
            raise ValueError("يرجى إدخال Gemini API Key في الإعدادات.")
        url = f"{self.settings.base_url.rstrip('/')}/models/{self.settings.model.strip()}:generateContent?key={self.settings.api_key.strip()}"
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}, {"inline_data": {"mime_type": shot.mime_type, "data": shot.b64}}]}],
            "generationConfig": {"temperature": self.settings.temperature, "responseMimeType": "application/json"},
        }
        resp = self.session.post(url, json=payload, timeout=40)
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

    def _call_openai(self, prompt: str, shot: ScreenShotData) -> str:
        base = self.settings.base_url.rstrip("/")
        url = base if base.endswith("/chat/completions") else f"{base}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.settings.api_key.strip():
            headers["Authorization"] = f"Bearer {self.settings.api_key.strip()}"
        payload = {
            "model": self.settings.model.strip(),
            "temperature": self.settings.temperature,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{shot.mime_type};base64,{shot.b64}"}},
                ]},
            ],
        }
        resp = self.session.post(url, headers=headers, json=payload, timeout=55)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
