import os
import subprocess
import threading
import time
import webbrowser
from typing import Any, Callable, Dict, Optional, Tuple
import keyboard
import pyautogui
import pyperclip

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.03


class ActionExecutor:
    def __init__(
        self,
        stop_event: threading.Event,
        step_delay: float = 0.25,
        cursor_cb: Optional[Callable[[str, int, int, str], None]] = None,
    ):
        self.stop_event = stop_event
        self.step_delay = max(0.05, step_delay)
        self.cursor_cb = cursor_cb
        self._last_esc = 0.0
        self._hook = None

    def start_kill_switch(self) -> None:
        if self._hook is not None:
            return
        def _on_key(ev):
            if ev.name == "esc":
                now = time.monotonic()
                if now - self._last_esc <= 0.6:
                    self.stop_event.set()
                self._last_esc = now
        try:
            self._hook = keyboard.on_press(_on_key)
        except Exception:
            self._hook = None

    def stop_kill_switch(self) -> None:
        if self._hook is not None:
            try:
                keyboard.unhook(self._hook)
            except Exception:
                pass
            self._hook = None

    @staticmethod
    def _xy(nx: float, ny: float, sw: int, sh: int) -> Tuple[int, int]:
        return max(0, min(sw - 1, int(float(nx) / 1000.0 * sw))), max(0, min(sh - 1, int(float(ny) / 1000.0 * sh)))

    def _emit_cursor(self, mode: str, x: int, y: int, label: str) -> None:
        if self.cursor_cb:
            self.cursor_cb(mode, x, y, label)

    @staticmethod
    def _type_unicode(text: str) -> None:
        try:
            old = pyperclip.paste()
        except Exception:
            old = ""
        pyperclip.copy(text)
        time.sleep(0.04)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.06)
        try:
            pyperclip.copy(old)
        except Exception:
            pass

    @staticmethod
    def format_action(action: Dict[str, Any], sw: int, sh: int) -> str:
        t = action.get("type", "unknown")
        if t in ("move", "click", "double_click"):
            x, y = ActionExecutor._xy(action.get("x", 0), action.get("y", 0), sw, sh)
            return f"{t} @ ({x}, {y})"
        if t == "type":
            return f"type: {action.get('text', '')!r}"
        if t == "hotkey":
            return f"hotkey: {'+'.join(action.get('keys', []))}"
        if t == "open_app":
            return f"open_app: {action.get('target', '')}"
        return f"{t}: {action}"

    def execute(self, action: Dict[str, Any], sw: int, sh: int) -> str:
        if self.stop_event.is_set():
            raise InterruptedError("تم إيقاف التنفيذ.")

        t = action.get("type", "")
        if t == "move":
            x, y = self._xy(action["x"], action["y"], sw, sh)
            self._emit_cursor("move", x, y, "تحريك")
            pyautogui.moveTo(x, y, duration=0.14)
        elif t == "click":
            x, y = self._xy(action["x"], action["y"], sw, sh)
            self._emit_cursor("click", x, y, "نقر")
            pyautogui.click(x=x, y=y, button=action.get("button", "left"))
        elif t == "double_click":
            x, y = self._xy(action["x"], action["y"], sw, sh)
            self._emit_cursor("click", x, y, "نقر مزدوج")
            pyautogui.doubleClick(x=x, y=y)
        elif t == "drag":
            x1, y1 = self._xy(action["x1"], action["y1"], sw, sh)
            x2, y2 = self._xy(action["x2"], action["y2"], sw, sh)
            self._emit_cursor("move", x1, y1, "سحب")
            pyautogui.moveTo(x1, y1, duration=0.08)
            self._emit_cursor("move", x2, y2, "إفلات")
            pyautogui.dragTo(x2, y2, duration=float(action.get("duration", 0.35)), button="left")
        elif t == "scroll":
            if "x" in action and "y" in action:
                x, y = self._xy(action["x"], action["y"], sw, sh)
                self._emit_cursor("move", x, y, "تمرير")
                pyautogui.moveTo(x, y, duration=0.04)
            pyautogui.scroll(int(action.get("amount", -350)))
        elif t == "type":
            self._type_unicode(str(action.get("text", "")))
            if action.get("press_enter", False):
                time.sleep(0.06)
                pyautogui.press("enter")
        elif t == "hotkey":
            keys = [str(k).lower() for k in action.get("keys", [])]
            if keys:
                pyautogui.hotkey(*keys)
        elif t == "press":
            pyautogui.press(str(action.get("key", "enter")).lower())
        elif t == "open_app":
            target = str(action.get("target", "")).strip()
            if target.startswith(("http://", "https://")):
                webbrowser.open(target)
            else:
                try:
                    os.startfile(target)
                except Exception:
                    subprocess.Popen(target, shell=True)
        elif t == "wait":
            self.stop_event.wait(min(5.0, max(0.1, float(action.get("seconds", 0.4)))))
        elif t == "done":
            return action.get("message", "تم الانتهاء.")
        else:
            raise ValueError(f"أمر غير معروف: {t}")

        self.stop_event.wait(self.step_delay)
        return self.format_action(action, sw, sh)
