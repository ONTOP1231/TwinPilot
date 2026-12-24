import json
from PyQt6.QtCore import QObject, Qt, QThread, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

from config import Settings, resource_path, save_settings
from core.agent_worker import AgentWorker
from core.ai_cursor import VirtualAICursorOverlay
from core.ai_provider import fetch_available_models
from core.live_voice import LiveVoiceLoop


class FetchModelsThread(QThread):
    loaded = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(self, provider: str, base_url: str, api_key: str, parent=None):
        super().__init__(parent)
        self.provider = provider
        self.base_url = base_url
        self.api_key = api_key

    def run(self) -> None:
        try:
            self.loaded.emit(fetch_available_models(self.provider, self.base_url, self.api_key))
        except Exception as exc:
            self.failed.emit(str(exc))


class TwinPilotBridge(QObject):
    def __init__(self, bar: "HtmlFloatingBar"):
        super().__init__(bar)
        self.bar = bar

    @pyqtSlot(result=str)
    def get_settings_json(self) -> str:
        from dataclasses import asdict
        return json.dumps(asdict(self.bar.settings), ensure_ascii=False)

    @pyqtSlot(str)
    def save_settings_json(self, raw_json: str) -> None:
        data = json.loads(raw_json)
        for k, v in data.items():
            if hasattr(self.bar.settings, k):
                setattr(self.bar.settings, k, v)
        save_settings(self.bar.settings)

    @pyqtSlot(str)
    def run_command(self, goal: str) -> None:
        self.bar.start_agent(goal)

    @pyqtSlot()
    def cancel_command(self) -> None:
        self.bar.cancel_agent()

    @pyqtSlot(bool)
    def respond_preview(self, approved: bool) -> None:
        if self.bar.worker:
            self.bar.worker.approve_plan(approved)

    @pyqtSlot(bool)
    def toggle_live_voice(self, enabled: bool) -> None:
        self.bar.set_live_voice(enabled)

    @pyqtSlot(str, str, str)
    def fetch_models(self, provider: str, base_url: str, api_key: str) -> None:
        self.bar.start_fetch_models(provider, base_url, api_key)

    @pyqtSlot()
    def hide_window(self) -> None:
        self.bar.hide()

    @pyqtSlot(int, int)
    def move_window(self, dx: int, dy: int) -> None:
        self.bar.move(self.bar.x() + dx, self.bar.y() + dy)

    @pyqtSlot(int)
    def resize_window(self, height: int) -> None:
        self.bar.setFixedHeight(max(150, min(620, height + 8)))


class HtmlFloatingBar(QWidget):
    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.worker: AgentWorker | None = None
        self.voice_loop: LiveVoiceLoop | None = None
        self._fetch_thread: FetchModelsThread | None = None
        self.ai_cursor = VirtualAICursorOverlay()

        self.setWindowTitle("TwinPilot v2")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(790, 165)

        icon_file = resource_path("assets/twinpilot.png")
        if icon_file.exists():
            self.setWindowIcon(QIcon(str(icon_file)))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.web = QWebEngineView(self)
        self.web.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

        self.channel = QWebChannel(self.web.page())
        self.bridge = TwinPilotBridge(self)
        self.channel.registerObject("bridge", self.bridge)
        self.web.page().setWebChannel(self.channel)

        html_path = resource_path("ui/web/index.html")
        self.web.setUrl(QUrl.fromLocalFile(str(html_path)))
        layout.addWidget(self.web)

        self._center_top()

    def _js(self, code: str) -> None:
        self.web.page().runJavaScript(code)

    def _center_top(self) -> None:
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.center().x() - self.width() // 2, screen.top() + 28)

    def toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def _handle_cursor(self, mode: str, x: int, y: int, label: str) -> None:
        if not self.settings.virtual_cursor or mode == "hide":
            self.ai_cursor.hide_cursor()
            return
        if mode == "spawn":
            self.ai_cursor.spawn_with_animation(x, y, label)
        elif mode == "click":
            self.ai_cursor.pulse_click(x, y, label)
        else:
            self.ai_cursor.show_cursor(x, y, label)

    def start_agent(self, goal: str) -> None:
        if self.worker and self.worker.isRunning():
            return
        self._js("window.tpSetRunning(true);")
        self.worker = AgentWorker(self.settings, goal, self)
        self.worker.status_signal.connect(lambda m, s: self._js(f"window.tpUpdateStatus({json.dumps(m)}, {json.dumps(s)});"))
        self.worker.cursor_signal.connect(self._handle_cursor)
        self.worker.plan_ready_signal.connect(lambda txt: self._js(f"window.tpShowPreview({json.dumps(txt)});"))
        self.worker.finished_signal.connect(self._on_finished)
        self.worker.error_signal.connect(self._on_error)
        self.worker.start()

    def cancel_agent(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.cancel()

    def _on_finished(self, msg: str) -> None:
        self.ai_cursor.hide_cursor()
        self._js("window.tpSetRunning(false); window.tpHidePreview();")
        self._js(f"window.tpUpdateStatus({json.dumps(msg)}, 'ready');")

    def _on_error(self, err: str) -> None:
        self.ai_cursor.hide_cursor()
        self._js("window.tpSetRunning(false); window.tpHidePreview();")
        self._js(f"window.tpUpdateStatus({json.dumps('خطأ: ' + err)}, 'err');")

    def set_live_voice(self, enabled: bool) -> None:
        if enabled:
            if self.voice_loop and self.voice_loop.isRunning():
                return
            self.voice_loop = LiveVoiceLoop(self.settings, self)
            self.voice_loop.status_signal.connect(lambda m, s: self._js(f"window.tpUpdateStatus({json.dumps(m)}, {json.dumps(s)});"))
            self.voice_loop.transcript_ready.connect(self._on_voice_text)
            self.voice_loop.stopped_signal.connect(lambda: self._js("window.tpSetVoiceActive(false);"))
            self.voice_loop.start()
        else:
            if self.voice_loop:
                self.voice_loop.stop()

    def _on_voice_text(self, text: str) -> None:
        self._js(f"window.tpSetInput({json.dumps(text)});")
        if self.settings.auto_send_voice:
            self.start_agent(text)

    def start_fetch_models(self, provider: str, base_url: str, api_key: str) -> None:
        self._fetch_thread = FetchModelsThread(provider, base_url, api_key, self)
        self._fetch_thread.loaded.connect(lambda models: self._js(f"window.tpModelsLoaded({json.dumps(json.dumps(models))});"))
        self._fetch_thread.failed.connect(lambda err: self._js(f"window.tpUpdateStatus({json.dumps('تعذّر جلب النماذج: ' + err)}, 'err');"))
        self._fetch_thread.start()
