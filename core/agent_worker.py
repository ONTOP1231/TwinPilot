import threading
import time
from typing import List
import pyautogui
from PyQt6.QtCore import QThread, pyqtSignal
from config import Settings
from core.action_executor import ActionExecutor
from core.ai_provider import UniversalAIProvider
from core.screen_capture import capture_screen


class AgentWorker(QThread):
    status_signal = pyqtSignal(str, str)          # text, state
    cursor_signal = pyqtSignal(str, int, int, str) # mode (spawn|move|click|hide), x, y, label
    plan_ready_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(self, settings: Settings, user_goal: str, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.user_goal = user_goal
        self.stop_event = threading.Event()
        self._approval_event = threading.Event()
        self._approved = False
        self.executor = ActionExecutor(
            self.stop_event,
            settings.step_delay,
            cursor_cb=lambda m, x, y, lbl: self.cursor_signal.emit(m, x, y, lbl),
        )

    def cancel(self) -> None:
        self.stop_event.set()
        self._approved = False
        self._approval_event.set()

    def approve_plan(self, approved: bool) -> None:
        self._approved = approved
        self._approval_event.set()

    def run(self) -> None:
        provider = UniversalAIProvider(self.settings)
        history: List[str] = []
        cursor_spawned = False
        self.executor.start_kill_switch()

        try:
            for step in range(1, self.settings.max_steps + 1):
                if self.stop_event.is_set():
                    self.finished_signal.emit("تم إلغاء التنفيذ.")
                    return

                self.status_signal.emit(f"[{step}] التقاط الشاشة...", "busy")
                shot = capture_screen(self.settings.image_format, self.settings.image_quality, self.settings.max_width)

                self.status_signal.emit(f"[{step}] تحليل عبر {self.settings.model}...", "busy")
                plan = provider.plan_actions(self.user_goal, shot, history, step)
                thought = plan.get("thought", "")
                actions = plan.get("actions", [])
                is_done = bool(plan.get("done", False))

                if not actions:
                    self.finished_signal.emit(thought or "تم التنفيذ.")
                    return

                if self.settings.dry_run:
                    lines = [f"التحليل: {thought}"] if thought else []
                    for i, a in enumerate(actions, 1):
                        lines.append(f"{i}. {ActionExecutor.format_action(a, shot.screen_width, shot.screen_height)}")
                    self._approval_event.clear()
                    self._approved = False
                    self.plan_ready_signal.emit("\n".join(lines))
                    self._approval_event.wait()
                    if self.stop_event.is_set() or not self._approved:
                        self.finished_signal.emit("تم إلغاء الخطة.")
                        return

                # تشغيل أنميشن بناء الماوس مرة واحدة قبل أول أمر تحكم
                if self.settings.virtual_cursor and not cursor_spawned:
                    cx, cy = pyautogui.position()
                    self.status_signal.emit("جاري بناء ماوس TwinPilot...", "busy")
                    self.cursor_signal.emit("spawn", int(cx), int(cy), "بناء المؤشر...")
                    self.stop_event.wait(0.95)
                    cursor_spawned = True

                for action in actions:
                    if self.stop_event.is_set():
                        self.finished_signal.emit("تم الإيقاف عبر Kill Switch.")
                        return
                    if action.get("type") == "done":
                        self.finished_signal.emit(action.get("message", "تم بنجاح."))
                        return
                    summary = self.executor.execute(action, shot.screen_width, shot.screen_height)
                    history.append(summary)
                    self.status_signal.emit(f"نفّذ: {summary}", "busy")

                if is_done:
                    self.finished_signal.emit(thought or "تم تنفيذ المطلوب بنجاح.")
                    return
                time.sleep(0.15)

            self.finished_signal.emit("تم الوصول للحد الأقصى من الخطوات.")
        except pyautogui.FailSafeException:
            self.finished_signal.emit("تم إيقاف الطوارئ (زاوية الشاشة).")
        except InterruptedError:
            self.finished_signal.emit("تم الإيقاف الفوري.")
        except Exception as exc:
            self.error_signal.emit(str(exc))
        finally:
            self.executor.stop_kill_switch()
            self.cursor_signal.emit("hide", 0, 0, "")
