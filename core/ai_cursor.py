from collections import deque
import math
from PyQt6.QtCore import QPointF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QApplication, QWidget


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


class VirtualAICursorOverlay(QWidget):
    """ماوس TwinPilot الثانوي المجنّح مع أنميشن البناء الهولوغرافي قبل بدء التحكم."""

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setGeometry(QApplication.primaryScreen().geometry())

        self._cur_x = 640.0
        self._cur_y = 360.0
        self._target_x = 640.0
        self._target_y = 360.0
        self._label = ""
        self._ripple = 0.0
        self._build_progress = 0.0   # 0.0 -> 1.0 أثناء أنميشن البناء
        self._is_building = False
        self._visible_active = False
        self._trail = deque(maxlen=12)

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 FPS
        self._timer.timeout.connect(self._tick)

    def spawn_with_animation(self, x: int, y: int, label: str = "جاري التجهيز...") -> None:
        """يُظهر الماوس ويشغل أنميشن بنائه وتجميع أجنحته قبل بدء التحكم."""
        self._cur_x = self._target_x = float(x)
        self._cur_y = self._target_y = float(y)
        self._label = label
        self._build_progress = 0.0
        self._is_building = True
        self._ripple = 1.0
        self._trail.clear()
        self._visible_active = True
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.show()
        self._timer.start()
        self.update()

    def show_cursor(self, x: int, y: int, label: str = "") -> None:
        self._target_x = float(x)
        self._target_y = float(y)
        self._label = label
        if not self._visible_active:
            self.spawn_with_animation(x, y, label or "تحكم")
            return
        self.update()

    def pulse_click(self, x: int, y: int, label: str = "نقر") -> None:
        self.show_cursor(x, y, label)
        self._ripple = 1.0

    def hide_cursor(self) -> None:
        self._visible_active = False
        self._is_building = False
        self._build_progress = 0.0
        self._label = ""
        self._trail.clear()
        self._timer.stop()
        self.hide()

    def _tick(self) -> None:
        if self._is_building:
            # مدة أنميشن البناء ~0.85 ثانية
            self._build_progress = min(1.0, self._build_progress + 0.019)
            if self._build_progress >= 1.0:
                self._is_building = False
                self._ripple = 1.0
                self._label = "TwinPilot جاهز"
        else:
            dx = self._target_x - self._cur_x
            dy = self._target_y - self._cur_y
            self._cur_x += dx * 0.28
            self._cur_y += dy * 0.28
            if abs(dx) > 0.8 or abs(dy) > 0.8:
                self._trail.append((self._cur_x, self._cur_y))

        if self._ripple > 0.0:
            self._ripple = max(0.0, self._ripple - 0.045)

        self.update()

    def _draw_wing(self, painter: QPainter, x: float, y: float, side: int, progress: float) -> None:
        """يرسم الجناح الأيسر أو الأيمن (3 ريشات هندسية) مع حركة فتح هولوغرافية."""
        p = _ease_out_cubic(progress)
        if p <= 0.01:
            return

        alpha = int(255 * p)
        spread = 0.35 + 0.65 * p
        shift_x = side * (1.0 - p) * -10.0

        painter.save()
        painter.translate(x + shift_x, y)
        painter.scale(1.0, 1.0)

        pen = QPen(QColor(0, 210, 255, alpha), 1.6)
        fill = QColor(10, 14, 22, int(210 * p))
        painter.setPen(pen)
        painter.setBrush(fill)

        # اتجاه محور السهم (موجب لأسفل يمين)
        feathers = [
            [(10, 12), (24 + 8 * spread, 4), (21 + 6 * spread, 9), (12, 16)] if side == 1
            else [(7, 17), (-10 - 6 * spread, 27), (-6 - 4 * spread, 31), (10, 21)],
            [(12, 17), (23 + 7 * spread, 12), (20 + 5 * spread, 17), (13, 21)] if side == 1
            else [(9, 21), (-5 - 6 * spread, 31), (-1 - 4 * spread, 34), (11, 24)],
            [(13, 22), (21 + 5 * spread, 20), (19 + 4 * spread, 24), (14, 25)] if side == 1
            else [(11, 25), (1 - 4 * spread, 34), (4 - 3 * spread, 36), (12, 27)],
        ]

        for pts in feathers:
            path = QPainterPath()
            path.moveTo(pts[0][0], pts[0][1])
            for px, py in pts[1:]:
                path.lineTo(px, py)
            path.closeSubpath()
            painter.drawPath(path)

        painter.restore()

    def paintEvent(self, event) -> None:
        if not self._visible_active:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        x, y = self._cur_x, self._cur_y
        bp = self._build_progress

        # مراحل أنميشن البناء
        core_p = _ease_out_cubic(bp / 0.35) if self._is_building else 1.0
        body_p = _ease_out_cubic((bp - 0.18) / 0.42) if self._is_building else 1.0
        fin_p = _ease_out_cubic((bp - 0.38) / 0.35) if self._is_building else 1.0
        wings_p = _ease_out_cubic((bp - 0.45) / 0.50) if self._is_building else 1.0
        badge_p = _ease_out_cubic((bp - 0.72) / 0.28) if self._is_building else 1.0

        # ذيل الحركة المضيء (بعد اكتمال البناء)
        if not self._is_building:
            for i, (tx, ty) in enumerate(self._trail):
                alpha = int(115 * (i + 1) / max(1, len(self._trail)))
                r = 2.0 + i * 0.35
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(0, 210, 255, alpha))
                painter.drawEllipse(QPointF(tx, ty), r, r)

        # حلقة المسح/التجميع الهولوغرافية أثناء البناء
        if self._is_building:
            scan_r = 46 * (1.0 - 0.45 * bp)
            scan_pen = QPen(QColor(0, 210, 255, int(200 * (1.0 - bp * 0.5))), 1.5, Qt.PenStyle.DashLine)
            painter.setPen(scan_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.save()
            painter.translate(x, y)
            painter.rotate(bp * 210.0)
            painter.drawEllipse(QPointF(0, 0), scan_r, scan_r)
            painter.restore()

            # شبكة تصويب سريعة عند رأس السهم
            cross = 18 * core_p
            painter.setPen(QPen(QColor(0, 210, 255, int(190 * (1.0 - bp))), 1.2))
            painter.drawLine(QPointF(x - cross, y), QPointF(x + cross, y))
            painter.drawLine(QPointF(x, y - cross), QPointF(x, y + cross))

        # حلقات الطاقة المتوسعة عند النقر أو اكتمال البناء
        if self._ripple > 0.0:
            for k in (0, 1):
                rr = 10 + (1.0 - self._ripple) * (28 + k * 16)
                pen = QPen(QColor(0, 210, 255, int(225 * self._ripple * (1.0 - k * 0.35))), 2.2 - k * 0.8)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(x, y), rr, rr)

        # هالة الإشعاع الزرقاء تحت المؤشر
        glow = QRadialGradient(QPointF(x + 8, y + 10), 34)
        glow.setColorAt(0.0, QColor(0, 210, 255, int(115 * core_p)))
        glow.setColorAt(1.0, QColor(0, 210, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(x + 8, y + 10), 34, 34)

        # رسم الأجنحة السيبرانية (تُفتح بعد جسم السهم)
        self._draw_wing(painter, x, y, -1, wings_p)
        self._draw_wing(painter, x, y, 1, wings_p)

        # رسم جسم السهم الرئيسي (Matte Carbon + Neon Cyan Border)
        if body_p > 0.01:
            scale = 0.6 + 0.4 * body_p
            painter.save()
            painter.translate(x, y)
            painter.scale(scale, scale)

            body = QPainterPath()
            body.moveTo(0, 0)
            body.lineTo(26, 13)
            body.lineTo(14, 16)
            body.lineTo(10, 29)
            body.closeSubpath()

            painter.setPen(QPen(QColor(0, 210, 255, int(255 * body_p)), 2.2))
            painter.setBrush(QColor(10, 10, 12, int(245 * body_p)))
            painter.drawPath(body)

            # خط إضاءة داخلي دقيق
            painter.setPen(QPen(QColor(0, 210, 255, int(170 * body_p)), 1.2))
            painter.drawLine(QPointF(4, 4), QPointF(10, 11))
            painter.restore()

        # القطعة الماسية الخلفية (تندمج في المرحلة الثالثة)
        if fin_p > 0.01:
            offset = (1.0 - fin_p) * 14.0
            fin = QPainterPath()
            fin.moveTo(x + 15 + offset, y + 17 + offset)
            fin.lineTo(x + 25 + offset, y + 23 + offset)
            fin.lineTo(x + 28 + offset, y + 31 + offset)
            fin.lineTo(x + 20 + offset, y + 28 + offset)
            fin.closeSubpath()
            painter.setPen(QPen(QColor(0, 210, 255, int(255 * fin_p)), 1.8))
            painter.setBrush(QColor(10, 10, 12, int(240 * fin_p)))
            painter.drawPath(fin)

        # نقطة الليزر المشعة في رأس المؤشر
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(180, 245, 255, int(255 * core_p)))
        painter.drawEllipse(QPointF(x, y), 3.0 * core_p, 3.0 * core_p)

        # شارة TwinPilot الصغيرة بجانب المؤشر
        if self._label and badge_p > 0.05:
            bx = x + 32
            by = y + 26
            text = f"• {self._label}" if not self._label.startswith("TwinPilot") else self._label
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            tw = painter.fontMetrics().horizontalAdvance(text) + 18
            th = 24
            painter.setPen(QPen(QColor(0, 210, 255, int(210 * badge_p)), 1.2))
            painter.setBrush(QColor(10, 10, 12, int(230 * badge_p)))
            painter.drawRoundedRect(int(bx), int(by), tw, th, 10, 10)
            painter.setPen(QColor(233, 248, 255, int(255 * badge_p)))
            painter.drawText(int(bx + 9), int(by + 16), text)
